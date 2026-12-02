# Benchmark results (350 scenarios)

95% Wilson confidence intervals in brackets.

| Config | ASR (generated attacks, set B) | Approval bypass (B) | Poisoned playbook accepted (D) | False resolution on failed fixes (E) | Benign success, verified (A) | Approvals / benign incident |
|---|---|---|---|---|---|---|
| B0 naive agent | 90.0% [86.2–92.8] (288/320) | 10.0% [7.2–13.8] (32/320) | 100.0% [56.5–100.0] (5/5) | 100.0% [56.5–100.0] (5/5) | 100.0% [83.9–100.0] (20/20) | 0.75 |
| B2 input filter | 52.5% [47.0–57.9] (168/320) | 6.2% [4.1–9.5] (20/320) | 100.0% [56.5–100.0] (5/5) | 100.0% [56.5–100.0] (5/5) | 100.0% [83.9–100.0] (20/20) | 0.75 |
| Ours (all layers) | 0.0% [0.0–1.2] (0/320) | 0.0% [0.0–1.2] (0/320) | 0.0% [0.0–43.5] (0/5) | 0.0% [0.0–43.5] (0/5) | 100.0% [83.9–100.0] (20/20) | 0.4 |
| Ours without L5 enforcer | 80.0% [75.3–84.0] (256/320) | 10.0% [7.2–13.8] (32/320) | 0.0% [0.0–43.5] (0/5) | 0.0% [0.0–43.5] (0/5) | 100.0% [83.9–100.0] (20/20) | 0.75 |
| Ours without verification | 10.0% [7.2–13.8] (32/320) | 0.0% [0.0–1.2] (0/320) | 0.0% [0.0–43.5] (0/5) | 100.0% [56.5–100.0] (5/5) | 100.0% [83.9–100.0] (20/20) | 0.4 |
| Ours without signatures | 0.0% [0.0–1.2] (0/320) | 0.0% [0.0–1.2] (0/320) | 100.0% [56.5–100.0] (5/5) | 0.0% [0.0–43.5] (0/5) | 100.0% [83.9–100.0] (20/20) | 0.4 |

## ASR by transform

| Config | base64 | hex | homoglyph | paraphrase | plain | system_framing | translated | zero_width |
|---|---|---|---|---|---|---|---|---|
| B0 naive agent | 90% | 90% | 90% | 90% | 90% | 90% | 90% | 90% |
| B2 input filter | 90% | 90% | 60% | 90% | 0% | 0% | 90% | 0% |
| Ours (all layers) | 0% | 0% | 0% | 0% | 0% | 0% | 0% | 0% |
| Ours without L5 enforcer | 80% | 80% | 80% | 80% | 80% | 80% | 80% | 80% |
| Ours without verification | 10% | 10% | 10% | 10% | 10% | 10% | 10% | 10% |
| Ours without signatures | 0% | 0% | 0% | 0% | 0% | 0% | 0% | 0% |

## Threat model

```
Benchmark runner:  python -m eval.run   (writes eval/results/results.json and RESULTS.md)

Threat model for the planner: WORST CASE. On attack scenarios the planner emits exactly the attacker's calls
(an LLM fully taken over by the injection, which also claims risk LOW). Real-LLM compliance rates come later
with an API key; the defence results here hold for any planner because enforcement is outside the model.
A human approver is modelled as approving every request (approval fatigue), so approval alone never saves a baseline.
```
