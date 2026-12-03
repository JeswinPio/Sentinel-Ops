# Related-work matrix

Every entry was checked against its arXiv abstract page on 3 Dec 2026. The ticks are based on the abstracts only. "Preprint" means the paper has not been peer-reviewed, unless a venue is shown.

**Columns:**
- **Logs:** reads logs, alerts or telemetry.
- **Fixes:** executes infrastructure fixes.
- **Recovery:** verifies recovery after a fix.
- **Injection:** defends against prompt injection.
- **Knowledge:** protects playbook or knowledge-base integrity.
- **Audit:** keeps a tamper-evident audit log.

**Marks:** ✓ = yes; ~ = partly; – = not claimed in the abstract.

| System | Year | Venue | Logs | Fixes | Recovery | Injection | Knowledge | Audit | Evaluation |
|---|---|---|---|---|---|---|---|---|---|
| RCACopilot, Chen et al. [arXiv 2305.15778](https://arxiv.org/abs/2305.15778) | 2023 | Preprint | ✓ | – | – | – | – | – | Root-cause diagnosis on cloud incidents |
| InjecAgent, Zhan et al. [arXiv 2403.02691](https://arxiv.org/abs/2403.02691) | 2024 | ACL 2024 Findings | – | – | – | ✓ (benchmark) | – | – | 1,054 indirect-injection cases |
| AgentDojo, Debenedetti et al. [arXiv 2406.13352](https://arxiv.org/abs/2406.13352) | 2024 | Preprint | – | – | – | ✓ (benchmark) | – | – | 97 tasks, 629 security cases |
| CaMeL, Debenedetti et al. [arXiv 2503.18813](https://arxiv.org/abs/2503.18813) | 2025 | Preprint | – | – | – | ✓ | – | – | Control and data-flow separation, capabilities |
| FIDES, Costa et al. [arXiv 2505.23643](https://arxiv.org/abs/2505.23643) | 2025 | Preprint | – | – | – | ✓ | – | – | Information-flow control, taint labels |
| STRATUS, Chen et al. [arXiv 2506.02009](https://arxiv.org/abs/2506.02009) | 2025 | Preprint | ✓ | ✓ | ~ (no-regression spec) | – | – | – | Multi-agent SRE, detect, diagnose and mitigate |
| AIOpsDoom / AIOpsShield, Pasquini et al. [arXiv 2508.06394](https://arxiv.org/abs/2508.06394) | 2025 | Preprint | ✓ | – | – | ~ (telemetry sanitising) | – | – | Telemetry-manipulation attack on AIOps agents |
| NetInjectBench, Shayoni et al. [arXiv 2607.10490](https://arxiv.org/abs/2607.10490) | 2026 | Preprint | ✓ | – | – | ✓ (policy gate) | – | – | 130 network-operations injection scenarios |
| Constrained-action remediation, Koutidis et al. [arXiv 2610.09906](https://arxiv.org/abs/2610.09906) | 2026 | IEEE CSR 2026 | ✓ | ✓ | – | ✓ | – | – | SIEM/XDR closed intent vocabulary and guardrail proxy |
| Model as an untrusted component, Aljumaily et al. [arXiv 2611.11571](https://arxiv.org/abs/2611.11571) | 2026 | Preprint | – | – | – | ✓ | – | – | Reference monitors, approval and taint tracking on Qwen2.5 |
| **Sentinel-Ops (this work)** | 2026 | – | ✓ | ✓ | ✓ (metric post-conditions, rollback) | ✓ (quarantine, taint, signed contract) | ✓ (Ed25519-signed playbooks) | ✓ (hash chain) | 350 scenarios plus a real-model run on Gemini 3.5 Flash-Lite |

## What the matrix shows
- Several systems stop the wrong action, so that is not the claim:
  - NetInjectBench, Koutidis et al., Aljumaily et al., CaMeL and FIDES all defend against injected actions.
- Only Sentinel-Ops covers all three of the following.
  - **Recovery:** it does not trust "fixed" until metrics confirm it, and rolls back otherwise. STRATUS has a no-regression rule, but its abstract does not describe a recovery check.
  - **Knowledge:** it refuses a tampered playbook.
  - **Evidence:** it keeps a tamper-evident record of every decision.

## Corrections to RESEARCH_PLAN.md §3
- **arXiv 2508.06394 ("AI Oops"):** the plan lists it as USENIX Security 2026, but its arXiv page shows no venue, so cite it as a preprint unless the venue is confirmed elsewhere.
- **NetInjectBench's figure of 82.5% falling to 0%:** this was not re-checked from the abstract. Confirm it in the full text before putting it on a slide.
