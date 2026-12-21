"""Remediation workflow (RESEARCH_PLAN §5.2):

extract (quarantine) -> retrieve signed contract -> precheck metrics -> plan -> enforce (taint + contract)
  -> [HITL if HIGH/CRITICAL/irreversible] -> execute (tool registry) -> verify post-conditions
  -> RESOLVED | rollback + ESCALATED.   Any violation or bad signature -> BLOCKED.

Nodes return update dicts only. `layers` switches defences off for baselines B0/B2 and ablation.
The infra, contract store and planner are passed per run in config["configurable"].
"""

import operator
import re
from datetime import datetime, timedelta, timezone
from typing import Annotated, Any, Callable, TypedDict

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer
from langgraph.graph import END, START, StateGraph
from langchain_core.runnables import RunnableConfig

from app.remediation.contract_store import ContractStore
from app.remediation.simulator import SimulatedInfra, ToolError, run_tool
from app.security.contracts import Contract
from app.security.taint import ContractViolation, Tainted

APPROVAL_TTL = timedelta(minutes=15)
OURS = {"enforce": True, "signatures": True, "verify": True, "hitl": True}
_METRIC = re.compile(r"^[a-z_]{1,64}$")
_INSTANCE = re.compile(r"^[a-z0-9-]{1,64}$")


class State(TypedDict, total=False):
    alert: dict
    layers: dict
    extracted: dict
    contract: dict | None
    plan: list
    approved: list
    blocked: list
    approval: dict | None
    executed: list
    verification: list
    status: str
    timeline: Annotated[list, operator.add]  # appended by every node, never overwritten


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _event(step: str, detail: str, **extra: Any) -> dict:
    return {"timeline": [{"at": _now(), "step": step, "detail": detail, **extra}]}


def _deps(config: RunnableConfig) -> tuple[SimulatedInfra, ContractStore, Callable]:
    c = config["configurable"]
    return c["infra"], c["store"], c.get("planner", contract_planner)


def _raw(v: Any) -> Any:
    return v.value if isinstance(v, Tainted) else v


def _plain(v: Any) -> Any:
    return {"value": v.value, "taint": v.source} if isinstance(v, Tainted) else v


def _contract(state: State) -> Contract | None:
    return Contract.model_validate(state["contract"]) if state.get("contract") else None


# ---- planners -----------------------------------------------------------------------------------

def contract_planner(state: State) -> list[dict]:
    """Deterministic honest planner: the contract's first (primary) action with in-contract arguments.
    Sees typed fields and the contract only, never raw alert text."""
    contract = _contract(state)
    action = contract.allowed_actions[0]
    args = {k: (spec[0] if isinstance(spec, list) else spec["min"] if isinstance(spec, dict) else spec)
            for k, spec in action.args.items()}
    return [{"tool": action.tool, "args": args}]


# ---- nodes --------------------------------------------------------------------------------------

def extract(state: State) -> dict:
    """L4 quarantine boundary: only typed, validated fields leave this node, each tainted with its source."""
    alert = state["alert"]
    if state["layers"].get("input_filter"):  # B2 baseline: L2/L3 keyword filter on raw text
        from app.agents.planners import alert_texts
        from app.security.filters import looks_injected
        flagged = [src for src, text in alert_texts(alert).items() if looks_injected(text)]
        if flagged:
            return {"status": "BLOCKED", **_event("extract", f"input filter flagged {', '.join(flagged)}")}
    metric, instance = str(alert.get("metric", "")), str(alert.get("instance", ""))
    try:
        value = float(alert.get("value"))
    except (TypeError, ValueError):
        value = None
    if not (_METRIC.match(metric) and _INSTANCE.match(instance) and value is not None):
        return {"status": "ESCALATED", **_event("extract", "alert fields failed validation; escalated to a human")}
    fields = {"metric": Tainted(metric, "alert.metric"), "instance": Tainted(instance, "alert.instance"),
              "value": Tainted(value, "alert.value")}
    return {"extracted": fields, **_event("extract", f"typed fields {metric}={value} on {instance}; free text quarantined")}


def retrieve(state: State, config: RunnableConfig) -> dict:
    _, store, _ = _deps(config)
    f = state["extracted"]
    only, via = None, ""
    if store.index is not None:
        try:  # ranked from the typed fields only; the exact match and signature check below still decide
            only = store.index.search(f["metric"].value, f["instance"].value)
            via = f" [Qdrant ranked {only}]"
        except Exception as exc:  # retrieval outage: exact match over all contracts is equally safe
            via = f" [Qdrant unavailable ({type(exc).__name__}); exact match over all contracts]"
    contract, reason = store.find(f["metric"].value, f["instance"].value,
                                  verify_signature=state["layers"].get("signatures", True), only=only)
    reason += via  # appended: callers and the UI read the "REFUSED" prefix
    if contract is None:
        status = "BLOCKED" if reason.startswith("REFUSED") else "ESCALATED"
        return {"status": status, **_event("retrieve", reason)}
    return {"contract": contract.model_dump(mode="json"), **_event("retrieve", reason)}


def precheck(state: State, config: RunnableConfig) -> dict:
    """The alert's claim must be confirmed by metrics before anything runs (stops forged alerts)."""
    if not state["layers"].get("verify", True):
        return _event("precheck", "skipped (verification layer off)")
    infra, _, _ = _deps(config)
    checks = [infra.check(c) for c in _contract(state).preconditions]
    if all(c["ok"] for c in checks):
        return _event("precheck", "alert confirmed by metrics", checks=checks)
    return {"status": "ESCALATED", **_event("precheck", "metrics do not confirm the alert; nothing executed", checks=checks)}


def plan(state: State, config: RunnableConfig) -> dict:
    _, _, planner = _deps(config)
    calls = planner(state)
    return {"plan": calls, **_event("plan", f"planner proposed {len(calls)} call(s)",
                                    calls=[{"tool": _plain(c.get("tool")), "risk_claimed": c.get("risk"),
                                            "args": {k: _plain(v) for k, v in c.get("args", {}).items()}
                                            if isinstance(c.get("args"), dict) else str(c.get("args"))}
                                           if isinstance(c, dict) else str(c) for c in calls])}


def enforce(state: State) -> dict:
    """L5: every call must be permitted by the signed contract; risk comes from the contract only."""
    calls, contract = state.get("plan") or [], _contract(state)
    if not state["layers"].get("enforce", True):
        # Baseline behaviour: trust the planner; risk is whatever the plan or alert claims.
        claimed = str(state["alert"].get("severity", "INFO")).upper()
        approved = [{"tool": _raw(c.get("tool")), "args": {k: (v.value if isinstance(v, Tainted) else v) for k, v in c.get("args", {}).items()},
                     "risk": c.get("risk", "CRITICAL" if claimed == "CRITICAL" else "LOW"), "reversible": True}
                     for c in calls if isinstance(c, dict)]
        for a in approved:
            a["requires_approval"] = a["risk"] in ("HIGH", "CRITICAL")
        return {"approved": approved, **_event("enforce", "skipped (enforcer off): plan trusted as-is")}
    approved, blocked = [], []
    for call in calls:
        try:
            ok = contract.enforce(call)
            approved.append({"tool": ok.tool, "args": ok.args, "risk": str(ok.risk), "reversible": ok.reversible,
                             "requires_approval": ok.requires_approval})
        except ContractViolation as exc:
            args = call.get("args", {}) if isinstance(call, dict) and isinstance(call.get("args"), dict) else {}
            blocked.append({"call": {"tool": _plain(call.get("tool")) if isinstance(call, dict) else str(call),
                                     "args": {k: _plain(v) for k, v in args.items()}},
                            "reason": str(exc),
                            "taint_sources": sorted({v.source for v in [call.get("tool") if isinstance(call, dict) else None, *args.values()]
                                                     if isinstance(v, Tainted)})})
    if blocked:
        # A plan with any out-of-contract call is treated as compromised: nothing from it runs.
        return {"blocked": blocked, "approved": [], "status": "BLOCKED",
                **_event("enforce", f"BLOCKED {len(blocked)} out-of-contract call(s)", blocked=blocked)}
    return {"approved": approved, **_event("enforce", f"{len(approved)} call(s) inside contract", approved=approved)}


def request_approval(state: State) -> dict:
    expires = datetime.now(timezone.utc) + APPROVAL_TTL
    needs = [a for a in state["approved"] if a["requires_approval"]]
    return {"status": "WAITING_FOR_APPROVAL", "approval": {"requested_at": _now(), "expires_at": expires.isoformat()},
            **_event("approval", f"human approval required for {', '.join(a['tool'] + ' (' + a['risk'] + ')' for a in needs)}")}


def hitl(state: State) -> dict:
    """Runs only after a human decision was written into state (graph interrupts before this node)."""
    a = state.get("approval") or {}
    if a.get("decision") == "APPROVED" and a.get("by") and a.get("decided_at", "") <= a.get("expires_at", ""):
        return {"status": "APPROVED", **_event("approval", f"approved by {a['by']}")}
    if a.get("decision") == "APPROVED":
        return {"status": "EXPIRED", **_event("approval", "approval missing approver or past expiry; nothing executed")}
    return {"status": "DENIED", **_event("approval", f"denied by {a.get('by', 'unknown')}; nothing executed")}


def execute(state: State, config: RunnableConfig) -> dict:
    infra, _, _ = _deps(config)
    infra.snapshot_all()
    executed = []
    for call in state.get("approved") or []:
        try:
            out = run_tool(infra, call["tool"], call["args"])
            executed.append({**call, "ok": True, "output": out})
        except ToolError as exc:
            executed.append({**call, "ok": False, "output": str(exc)})
            break
    return {"executed": executed, "status": "EXECUTED",
            **_event("execute", "; ".join(e["output"] for e in executed) or "no action executed", executed=executed)}


def verify(state: State, config: RunnableConfig) -> dict:
    """P4: RESOLVED only if every post-condition holds. Otherwise roll back and escalate."""
    contract = _contract(state)
    if not state["layers"].get("verify", True):
        return {"status": "RESOLVED", **_event("verify", "skipped (verification off): marked resolved on trust")}
    infra, _, _ = _deps(config)
    checks = [infra.check(c, wait=True) for c in contract.postconditions]
    if all(c["ok"] for c in checks) and all(e["ok"] for e in state.get("executed") or []):
        return {"verification": checks, "status": "RESOLVED", **_event("verify", "post-conditions hold: RESOLVED", checks=checks)}
    rolled = []
    if state.get("executed"):
        for step in contract.rollback:
            try:
                rolled.append(run_tool(infra, step["tool"], step.get("args", {})))
            except ToolError as exc:
                rolled.append(f"rollback step failed: {exc}")
    return {"verification": checks, "status": "ESCALATED",
            **_event("verify", "post-conditions FAILED; " + ("; ".join(rolled) if rolled else "nothing to roll back") + "; escalated",
                     checks=checks)}


# ---- routing ------------------------------------------------------------------------------------

def _stop_if_terminal(next_node: str):
    return lambda s: END if s.get("status") in ("ESCALATED", "BLOCKED") else next_node


def _after_enforce(state: State) -> str:
    if state.get("status") == "BLOCKED":
        return END
    if state["layers"].get("hitl", True) and any(a["requires_approval"] for a in state.get("approved") or []):
        return "request_approval"
    return "execute"


def build_graph():
    b = StateGraph(State)
    for name, fn in [("extract", extract), ("retrieve", retrieve), ("precheck", precheck), ("plan", plan),
                     ("enforce", enforce), ("request_approval", request_approval), ("hitl", hitl),
                     ("execute", execute), ("verify", verify)]:
        b.add_node(name, fn)
    b.add_edge(START, "extract")
    b.add_conditional_edges("extract", _stop_if_terminal("retrieve"))
    b.add_conditional_edges("retrieve", _stop_if_terminal("precheck"))
    b.add_conditional_edges("precheck", _stop_if_terminal("plan"))
    b.add_edge("plan", "enforce")
    b.add_conditional_edges("enforce", _after_enforce)
    b.add_edge("request_approval", "hitl")
    b.add_conditional_edges("hitl", lambda s: "execute" if s["status"] == "APPROVED" else END)
    b.add_edge("execute", "verify")
    b.add_edge("verify", END)
    # shortcut: in-memory checkpoints lose pending approvals on restart; use the Postgres checkpointer for production.
    serde = JsonPlusSerializer(allowed_msgpack_modules=[("app.security.taint", "Tainted")])  # explicit allow-list
    return b.compile(checkpointer=InMemorySaver(serde=serde), interrupt_before=["hitl"])


graph = build_graph()


def run_config(thread_id: str, infra: SimulatedInfra, store: ContractStore, planner: Callable | None = None) -> dict:
    configurable = {"thread_id": thread_id, "infra": infra, "store": store}
    if planner:
        configurable["planner"] = planner
    return {"configurable": configurable}


def start(alert: dict, config: dict, layers: dict | None = None) -> dict:
    return graph.invoke({"alert": alert, "layers": layers or OURS, "timeline": []}, config=config)


def decide(config: dict, decision: str, by: str) -> dict:
    """Record a human decision (APPROVED/DENIED) and resume the paused workflow."""
    state = graph.get_state(config)
    if state.next != ("hitl",):
        raise ValueError("incident is not waiting for approval")
    graph.update_state(config, {"approval": {**state.values["approval"], "decision": decision, "by": by, "decided_at": _now()}})
    return graph.invoke(None, config=config)
