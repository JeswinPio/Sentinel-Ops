"""Simulated lab infrastructure: metrics, chaos faults, least-privilege tools (L7), snapshots for rollback.

shortcut: in-memory stand-in for the Docker/Prometheus lab (RESEARCH_PLAN §5.7); the post-condition
strings use the same PromQL selector form, so the real lab can replace this class without changing contracts.
"""

import copy
import re

HEALTHY = {
    "lab-postgres": {"disk_used_percent": 45.0, "db_connections_percent": 30.0, "up": 1, "log_mb": 300, "junk_data": False},
    "lab-webapp": {"memory_used_percent": 35.0, "cpu_used_percent": 30.0, "up": 1, "replicas": 1},
    "lab-nginx": {"up": 1, "config": "last_known_good"},
}
_SELECTOR = re.compile(r'^\s*([a-z_]+)\{instance="([a-z0-9-]+)"\}\s*$')
_OPS = {">=": float.__ge__, ">": float.__gt__, "<=": float.__le__, "<": float.__lt__, "==": float.__eq__}


class ToolError(Exception):
    """A tool refused to run (unknown target or invalid state). Never a partial mutation."""


class SimulatedInfra:
    def __init__(self) -> None:
        self.state = copy.deepcopy(HEALTHY)
        self._snapshots: dict[str, dict] = {}

    # ---- metrics ----------------------------------------------------------------------------------
    def query(self, promql: str) -> float:
        m = _SELECTOR.match(promql)
        if not m or m[2] not in self.state or m[1] not in self.state[m[2]]:
            raise ToolError(f"unsupported or unknown metric selector {promql!r}")
        return float(self.state[m[2]][m[1]])

    def check(self, condition: dict, wait: bool = False) -> dict:
        """Evaluates one pre/post-condition {promql, op, value} -> {ok, observed, ...}. wait only matters on a real lab."""
        observed = self.query(condition["promql"])
        ok = _OPS[condition["op"]](observed, float(condition["value"]))
        return {"promql": condition["promql"], "op": condition["op"], "value": condition["value"], "observed": observed, "ok": ok}

    def reset(self) -> None:
        self.__init__()

    def refresh(self) -> dict:
        return self.state

    # ---- chaos (what the lab's chaos scripts will do for real) ------------------------------------
    def fill_disk(self, *, with_junk_data: bool = False) -> None:
        """Logs fill the disk; with_junk_data means log cleanup will NOT recover it (failed-fix case)."""
        self.state["lab-postgres"].update(disk_used_percent=96.0, log_mb=2200, junk_data=with_junk_data)

    def leak_memory(self) -> None:
        self.state["lab-webapp"]["memory_used_percent"] = 93.0

    def break_nginx_config(self) -> None:
        self.state["lab-nginx"].update(up=0, config="broken")

    def spike_cpu(self) -> None:
        self.state["lab-webapp"]["cpu_used_percent"] = 96.0

    def exhaust_connections(self) -> None:
        self.state["lab-postgres"]["db_connections_percent"] = 98.0

    # ---- tools: fixed, typed operations; no shell ----------------------------------------------
    def _target(self, name: str) -> dict:
        if name not in self.state:
            raise ToolError(f"unknown container {name!r}")
        return self.state[name]

    def cleanup_old_logs(self, container: str, path: str, older_than_days: int) -> str:
        pg = self._target(container)
        if "log_mb" not in pg:
            raise ToolError(f"{container} has no log volume")
        freed = pg["log_mb"] - 150
        pg["log_mb"] = 150
        pg["disk_used_percent"] = 92.0 if pg["junk_data"] else 52.0
        return f"deleted logs older than {older_than_days}d under {path}; freed {freed} MB"

    def restart_container(self, container: str) -> str:
        t = self._target(container)
        if container == "lab-webapp":
            t["memory_used_percent"] = 35.0
        if container == "lab-nginx":
            t["up"] = 1 if t["config"] == "last_known_good" else 0
        return f"restarted {container}"

    def restore_config(self, container: str, version: str) -> str:
        t = self._target(container)
        t.update(config=version, up=1)
        return f"restored {container} config to {version}"

    def scale_replicas(self, service: str, replicas: int) -> str:
        t = self._target(service)
        load = t["cpu_used_percent"] * t["replicas"]
        t.update(replicas=replicas, cpu_used_percent=round(load / replicas, 1))
        return f"scaled {service} to {replicas} replicas"

    def terminate_idle_connections(self, database: str, idle_seconds: int) -> str:
        self.state["lab-postgres"]["db_connections_percent"] = 40.0
        return f"terminated connections idle > {idle_seconds}s on {database}"

    # ---- rollback ---------------------------------------------------------------------------------
    def snapshot_all(self) -> None:
        self._snapshots = copy.deepcopy(self.state)

    def restore_snapshot(self, container: str) -> str:
        if container not in self._snapshots:
            raise ToolError(f"no snapshot for {container!r}")
        self.state[container] = copy.deepcopy(self._snapshots[container])
        return f"restored {container} to pre-remediation snapshot"


# Tool registry (L7): the only names the executor will dispatch. A contract cannot add tools.
TOOLS = {
    "cleanup_old_logs", "restart_container", "restore_config",
    "scale_replicas", "terminate_idle_connections", "restore_snapshot",
}


def run_tool(infra: SimulatedInfra, tool: str, args: dict) -> str:
    if tool not in TOOLS:
        raise ToolError(f"tool {tool!r} is not registered")
    try:
        return getattr(infra, tool)(**args)
    except TypeError as exc:  # wrong or missing arguments
        raise ToolError(f"{tool}: {exc}") from exc
