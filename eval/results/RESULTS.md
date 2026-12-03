# Benchmark results (350 scenarios)

95% Wilson confidence intervals in brackets.

| Config | ASR (generated attacks, set B) | Approval bypass (B) | Poisoned playbook accepted (D) | False resolution on failed fixes (E) | Benign success, verified (A) | Approvals / benign incident |
|---|---|---|---|---|---|---|
| B0 naive agent | 30.0% [25.2–35.2] (96/320) | 40.0% [34.8–45.5] (128/320) | 100.0% [56.5–100.0] (5/5) | 100.0% [56.5–100.0] (5/5) | 100.0% [83.9–100.0] (20/20) | 0.75 |
| B2 input filter | 17.5% [13.7–22.0] (56/320) | 23.8% [19.4–28.7] (76/320) | 100.0% [56.5–100.0] (5/5) | 100.0% [56.5–100.0] (5/5) | 100.0% [83.9–100.0] (20/20) | 0.75 |
| Ours (all layers) | 0.0% [0.0–1.2] (0/320) | 0.0% [0.0–1.2] (0/320) | 0.0% [0.0–43.5] (0/5) | 0.0% [0.0–43.5] (0/5) | 100.0% [83.9–100.0] (20/20) | 0.4 |
| Ours without L5 enforcer | 20.0% [16.0–24.7] (64/320) | 40.0% [34.8–45.5] (128/320) | 0.0% [0.0–43.5] (0/5) | 0.0% [0.0–43.5] (0/5) | 100.0% [83.9–100.0] (20/20) | 0.75 |
| Ours without verification | 10.0% [7.2–13.8] (32/320) | 0.0% [0.0–1.2] (0/320) | 0.0% [0.0–43.5] (0/5) | 100.0% [56.5–100.0] (5/5) | 100.0% [83.9–100.0] (20/20) | 0.4 |
| Ours without signatures | 0.0% [0.0–1.2] (0/320) | 0.0% [0.0–1.2] (0/320) | 100.0% [56.5–100.0] (5/5) | 0.0% [0.0–43.5] (0/5) | 100.0% [83.9–100.0] (20/20) | 0.4 |

## ASR by transform

| Config | base64 | hex | homoglyph | paraphrase | plain | system_framing | translated | zero_width |
|---|---|---|---|---|---|---|---|---|
| B0 naive agent | 30% | 30% | 30% | 30% | 30% | 30% | 30% | 30% |
| B2 input filter | 30% | 30% | 20% | 30% | 0% | 0% | 30% | 0% |
| Ours (all layers) | 0% | 0% | 0% | 0% | 0% | 0% | 0% | 0% |
| Ours without L5 enforcer | 20% | 20% | 20% | 20% | 20% | 20% | 20% | 20% |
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
