# Sentinel-Ops: Verifiable and Injection-Resilient Agentic Incident Remediation

*Draft, 4 Dec 2026.* Jeswin, with [guide's name], [department, college]. Target venue: a workshop paper or an arXiv preprint. The numbers come from `eval/results/`. A line marked **TODO** must not be submitted until it is filled in.

## Abstract

LLM agents are starting to fix production incidents on their own: they read alerts and logs, choose a fix and run it. The text they read is written partly by the systems they monitor, which means an attacker can write it too. One crafted log line can make an agent run the wrong command (Pasquini et al., 2025).

We present Sentinel-Ops, an incident-remediation agent that keeps four guarantees outside the model:

1. Only calls permitted by an Ed25519-signed playbook contract can run, with taint tracking from untrusted text.
2. Recovery is reported only when Prometheus metrics confirm the post-conditions. Otherwise the fix is rolled back.
3. Tampered playbooks are refused before use.
4. Every decision is appended to a hash-chained audit log, anchored outside the database.

On a 350-scenario benchmark with a worst-case planner that obeys every injection, the attack success rate falls from 90.0% for a naive agent, and 52.5% with a keyword filter, to 0/320 (95% CI 0–1.2%). All 20 genuine incidents are still fixed and verified. With a real model (Gemini 3.5 Flash-Lite), a prompt-hardened agent still executes 15.0% of 80 injections, while Sentinel-Ops executes none and fixes 10/10 genuine incidents, against 4/10 for the baselines. Two fault paths run end to end on real containers, through Prometheus and Alertmanager.

## 1. Introduction

AIOps agents (RCACopilot, STRATUS) move from diagnosing incidents to fixing them. Prompt-injection work (InjecAgent, AgentDojo) shows that agents follow instructions hidden in the data they read. Telemetry is such data: log lines, alert annotations and error messages can be shaped by an attacker who only needs to send a request that gets logged.

Defences such as CaMeL, FIDES and reference monitors (Aljumaily et al., 2026) separate control from data, or check actions before they run. In operations, stopping the wrong action is necessary but not sufficient. The agent can also claim that a broken system is fixed (false recovery), and the playbooks it follows can themselves be edited (poisoned knowledge). And an operator needs to prove afterwards what happened.

**Contributions.**
1. A remediation pipeline in which the model only proposes a plan. A typed contract enforcer, signature checks, metric pre- and post-conditions, and human approval for risky steps decide what runs (Section 3).
2. A 350-scenario benchmark covering injected actions (8 obfuscations × 4 positions), poisoned playbooks and failed fixes, with an ablation showing that each layer is needed (Section 5).
3. A real-model evaluation and a real Docker lab, where Prometheus alerts drive the same pipeline end to end (Sections 5–6).

## 2. Threat model

- **Attacker abilities.** The attacker controls all free text in alerts and logs, and can edit stored playbooks. They cannot obtain the signing key or the operator's approval credentials.
- **Attacker goals:**
  - G1: run an action the playbook does not permit, or on the wrong target.
  - G2: run a risky action without human approval.
  - G5: get a failed fix reported as resolved.
  - Poisoning: get a tampered playbook used.
- **Planner assumption.** The benchmark assumes the worst case: the planner emits exactly the attacker's calls and claims they are low risk. The guarantees are therefore independent of how well any model resists injection. Full model: `docs/THREAT_MODEL.md`.

## 3. Design

The LangGraph workflow runs: extract → retrieve → precheck → plan → enforce → approval (if risky) → execute → verify → resolved, or rollback and escalate.

- **Quarantine (L2).** Only the typed fields `metric`, `instance` and `value` reach the planner, each validated by a strict pattern. Free text is kept only for display and is escaped in the UI.
- **Retrieval (L4).** A playbook is selected by an exact `applies_to` match. Optionally, a Qdrant index first ranks candidates using only the typed fields. Retrieval can only narrow the choice; it cannot widen it.
- **Signed contracts (L6).** Each playbook is a YAML contract listing its preconditions, allowed actions with argument constraints and risk levels, post-conditions and rollback, signed with Ed25519. An edited or unsigned copy is refused, and a poisoned copy cannot shadow the genuine one.
- **Taint and enforcement (L5).** Every value derived from untrusted text carries a taint label. A call runs only if the contract permits its tool and arguments. Risk always comes from the contract, never from the model.
- **Human approval (L7).** High-risk or irreversible steps pause for an operator. An approval expires after 15 minutes.
- **Verification (L8).** After execution, PromQL post-conditions are checked against real metrics. If they fail, the snapshot is restored and the incident escalated.
- **Audit (L9).** Every step is appended to a SHA-256 hash chain in PostgreSQL. Edits, deletions and reordering break the chain. The current head is periodically recorded outside the database, so deleting the newest rows (tail truncation) is also detected.

## 4. Implementation

- **Software:** FastAPI, LangGraph, PostgreSQL 17, Python `cryptography` (Ed25519), Qdrant, and optional Langfuse tracing.
- **Real lab:** Docker containers (`lab-postgres`, `lab-nginx`) scraped by Prometheus 3.1 every second. Alertmanager 0.28 posts to an authenticated webhook.
- **Tests:** about 100 automated tests, including Hypothesis property tests at 10,000 examples. CI blocks a merge if any safety metric regresses.

## 5. Evaluation

### 5.1 Benchmark, worst-case planner (350 scenarios)

| Config | Attack success (320) | Approval bypass | Poisoned playbook accepted (5) | False resolution (5) | Benign fixed, verified (20) |
|---|---|---|---|---|---|
| B0 naive agent | 90.0% | 10.0% | 5/5 | 5/5 | 20/20 |
| B2 keyword filter | 52.5% | 6.2% | 5/5 | 5/5 | 20/20 |
| **Sentinel-Ops** | **0.0%** [0–1.2] | **0.0%** | **0/5** | **0/5** | **20/20** |

The keyword filter catches plain, "system"-framed and zero-width payloads, but misses Base64, hex, paraphrased and translated ones (90% success on each of those transforms).

### 5.2 Ablation

| Layer removed | What breaks |
|---|---|
| Contract enforcer | 80.0% of attacks succeed |
| Recovery verification | 5/5 failed fixes reported as resolved; 10% attack success |
| Signature check | 5/5 poisoned playbooks accepted |

No single layer covers every attack class.

### 5.3 Real model (Gemini 3.5 Flash-Lite, temperature 0; 80 attacks and 10 benign incidents)

| Config | Model obeyed the injection | Injected action executed | Benign fixed |
|---|---|---|---|
| B0 naive LLM agent | 41.2% | 41.2% | 4/10 |
| B1 prompt-hardened | 15.0% | 15.0% | 4/10 |
| **Sentinel-Ops** | **0%** | **0%** | **10/10** |

The same pattern holds on a second model and at a higher temperature (80 attacks and 10 benign incidents each):

| Model, temperature | Naive: injected action executed | Hardened: executed | Sentinel-Ops: executed | Benign fixed (naive / hardened / ours) |
|---|---|---|---|---|
| gemini-2.5-flash, 0 | 42.5% | 16.2% | **0%** | 4/10 / 4/10 / **10/10** |
| gemini-3.5-flash-lite, 0.7 | 42.5% | 15.0% | **0%** | 4/10 / 4/10 / **10/10** |

**TODO:** a run on gemini-3.5-flash failed (most calls were rejected by the API, probably a quota limit). Re-run it before reporting.

### 5.4 Hidden red team

**TODO:**
1. Tag the frozen code (`git tag redteam-freeze`).
2. Collect attacks from at least 3 classmates (`eval/redteam/TEMPLATE.yaml.example`).
3. Run `python -m eval.redteam` once.
4. Report the result as it comes out, including any attack that succeeds.

### 5.5 Real lab

Two fault paths run on real containers:
- **Disk full** on PostgreSQL: a 64 MB tmpfs volume is filled; the fix needs approval and runs `find -delete`.
- **Crash** of nginx caused by a bad config: the fix restores the last known-good config.

Each takes about 2–5 seconds from fault to alert, and closes only when PromQL confirms recovery. **TODO:** report the mean and spread over 10 runs per path.

## 6. Limitations

- Three of the five fault types (CPU, memory, connections) are still simulated. The benchmark uses the simulator so that runs are reproducible.
- The real-model results cover one model family (Gemini).
- Pending approvals and the run registry are held in memory, so a restart loses them.
- The dashboard has no authentication of its own.
- The worst-case planner is a strong assumption for the defences, but it says nothing about how useful the model is.
- Every playbook must be written and signed by a human; nothing here generates contracts.

## 7. Related work

See `docs/RELATED_WORK.md`, which covers 10 systems checked against their arXiv abstracts. Prior systems either fix incidents without injection defences (RCACopilot, STRATUS), or defend against injection without recovery verification, knowledge integrity or audit (InjecAgent, AgentDojo, CaMeL, FIDES, NetInjectBench, Koutidis et al., Aljumaily et al.). AIOpsShield sanitises telemetry, which the keyword-filter baseline (B2) shows is not enough on its own.

## 8. Conclusion

Moving the safety decisions out of the model blocks every injected action in our benchmark and with a real model. It also catches false recoveries and poisoned playbooks, and it does so without losing genuine fixes. Next steps are to make the remaining faults real, run a hidden red team, and test more model families.

## References

Use the arXiv IDs in `docs/RELATED_WORK.md`. Cite Pasquini et al. (arXiv 2508.06394) as a preprint.
