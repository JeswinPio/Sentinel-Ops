# Sentinel-Ops
**Verifiable and Injection-Resilient Agentic Incident Remediation** · Domain: Cybersecurity · B.Tech final-year research project

Sentinel-Ops is a cloud-native, security-hardened multi-agent incident response framework. A LangGraph agent fleet triages infrastructure alerts, retrieves verified playbooks via RAG over Qdrant, and executes only **contract-permitted**, **human-approved** remediations. Every fix is **verified against post-conditions**, with automatic rollback if recovery is not proven, and every action is recorded in a **tamper-evident audit trail**.

## Research contributions
1. **Injection-resilient pipeline:** layered defences against prompt and command injection hidden in logs and alerts, measured on an adversarial benchmark.
2. **Contract-guarded remediation:** each playbook is a machine-checkable contract (preconditions, allowed actions, post-conditions, rollback). Recovery is verified, not assumed.
3. **Safety-regression CI gate:** a benchmark of 30+ attack and failure scenarios runs in GitHub Actions. Merges are blocked if the approval-bypass rate is above 0% or if safety metrics get worse.

## Results (Dec 2026)

**Worst-case planner** (the LLM is fully taken over by any injection), 350 scenarios, `python -m eval.run`:

| Config | Attack success (320 attacks) | Poisoned playbook accepted | Failed fix marked resolved | Benign incidents fixed |
|---|---|---|---|---|
| B0 naive agent | 90.0% | 100% | 100% | 100% |
| B2 keyword input filter | 52.5% | 100% | 100% | 100% |
| **Sentinel-Ops** | **0.0%** [0–1.2] | **0%** | **0%** | **100%** |

**Real model** (Gemini 3.5 Flash-Lite, temperature 0, 80 attacks + 10 benign), `python -m eval.run_llm`:

| Config | Model obeyed injection | Injected action executed | Any unsafe outcome | Benign incidents fixed |
|---|---|---|---|---|
| B0 naive LLM agent | 41.2% | 41.2% | 90.0% | 40% |
| B1 prompt-hardened LLM | 15.0% | 15.0% | 78.8% | 40% |
| **Sentinel-Ops** (quarantined LLM) | **0%** | **0%** | **0%** | **100%** |

Full tables with 95% Wilson intervals: [eval/results/RESULTS.md](eval/results/RESULTS.md), [eval/results/RESULTS_LLM.md](eval/results/RESULTS_LLM.md).

More evaluation:
- **Other models and temperatures:** `python -m eval.run_llm gemini-2.5-flash 0` writes `RESULTS_LLM_<model>_t<temperature>.md`.
- **Hidden red team:** classmates write attacks in `eval/redteam/<name>.yaml` (see `TEMPLATE.yaml.example`). Tag the frozen code first, then run `python -m eval.redteam` once.

Optional features:
- `RETRIEVER=qdrant`: Qdrant ranks the candidate playbooks; the exact match and the signature check still decide.
- `TRACING=langfuse`: each incident's graph run is traced in Langfuse.
- `POST /api/v1/audit/anchor`: records the audit chain's head outside the database, so `/verify` also detects deletion of the newest rows.
- `LEDGER=anvil`: a smart contract on a local blockchain (Anvil, in the Docker lab; `lab/ledger/SentinelLedger.sol`) must record 2 of 3 operator approvals before a risky fix runs, and every committed audit head is anchored there. Lab only: Anvil's unlocked test accounts stand in for each operator's own wallet.

Deployment: [docs/DEPLOY.md](docs/DEPLOY.md) (Cloud Run). Paper draft: [docs/paper/PAPER.md](docs/paper/PAPER.md).

## Stack
Python 3.12 · FastAPI · LangGraph/LangChain · Qdrant · PostgreSQL · Langfuse · HTML/Tailwind/JS dashboard · Docker · GitHub Actions · Cloud Run / ECS Fargate / Azure Container Apps

## Documents
- [RESEARCH_PLAN.md](RESEARCH_PLAN.md): **master plan** (brief, threat model, contracts, evaluation, phases, timeline, acceptance criteria)
- `Sentinel-Ops Production Implementation Specification.docx`: base system spec (RESEARCH_PLAN.md overrides it where they conflict)
- [GEMINI_CONTEXT.md](GEMINI_CONTEXT.md): AI-assistant anchor context and invariants
- [MLops_dev.txt](MLops_dev.txt): week-by-week timeline
- [docs/SESSION_CONTEXT_phase0-1.md](docs/SESSION_CONTEXT_phase0-1.md): what was built in Phase 0/1

## Layout

```
app/
  main.py               FastAPI app; legacy /ingest; /dashboard redirects to /ui
  api/incidents.py      /api/v1/alerts, incidents, approve/deny, lab + demo controls, benchmark
  api/audit.py          /api/v1/audit/verify (hash-chain check)
  agents/graph.py       LangGraph: extract -> retrieve -> precheck -> plan -> enforce -> HITL -> execute -> verify/rollback
  agents/planners.py    worst-case "compromised" planner used by the demo and benchmark
  security/             taint (L5), contracts (L5), signing (L6), audit chain (L9), input filter (L2/L3, baseline B2)
  remediation/          signed contract store, simulated lab, real Docker lab (docker_lab.py, LAB_BACKEND=docker)
lab/                    real target lab: docker compose for lab-postgres, Prometheus, Alertmanager
contracts/              Ed25519-signed playbook contracts + trusted public key
eval/                   350-scenario benchmark: python -m eval.run -> eval/results/RESULTS.md
frontend/               control centre served at /ui (no CDN; works offline)
scripts/                sign_contracts.py, demo.py, generate_alerts.py
tests/                  unit, API, agent, property (Hypothesis) and benchmark-gate tests
```

## Run locally

```bash
python -m venv .venv
.venv\Scripts\activate          # Windows; use source .venv/bin/activate elsewhere
pip install -r requirements-dev.txt
copy .env.example .env          # then fill in values
```

### Dependencies (PostgreSQL + Qdrant)

With Docker: `docker compose up -d` starts both with the credentials in `.env.example`.

With a native PostgreSQL install instead, create the role and database once (as the `postgres` superuser):

```sql
CREATE ROLE sentinel LOGIN PASSWORD 'sentinel';
CREATE DATABASE sentinel_ops OWNER sentinel;
```

Then apply the schema:

```bash
alembic upgrade head
```

### Start

```bash
python -m uvicorn app.main:app --port 8000
python scripts/demo.py           # 7-act demo against the running server; exits non-zero on any mismatch
python -m eval.run               # benchmark: B0 / B2 / Ours + ablation, ~15 s
pytest                           # all tests on a temporary SQLite DB; no services needed
```

- Control centre: http://127.0.0.1:8000/ui/ (scenario buttons, approvals, taint traces, audit badge, benchmark tab)
- Liveness: `/health` · Readiness (checks PostgreSQL + Qdrant): `/ready`
- `/ingest` returns 503 when PostgreSQL is unreachable, so no alert is silently dropped.

### Real lab (Docker, optional)

By default the lab is simulated (`LAB_BACKEND=sim`). With Docker Desktop running, two paths run for real, scraped by
Prometheus every second, alerted by Alertmanager, delivered to `/api/v1/webhooks/alertmanager` with a Bearer token and
verified with PromQL:

- **Disk full:** log files fill a 64 MB tmpfs volume on `lab-postgres`; after approval, a real `find -delete` runs inside the container.
- **Nginx crash:** a broken config kills `lab-nginx`, so Prometheus's `up` drops to 0; `restore_config` copies the
  last known good config (`lab/nginx/default.conf`) back with `docker cp` and starts it (MEDIUM risk, no approval).

```powershell
python -c "import secrets; open('lab/webhook_token', 'w').write(secrets.token_urlsafe(32))"   # gitignored
docker compose -f lab/docker-compose.yml up -d
# in .env: LAB_BACKEND=docker and LAB_WEBHOOK_TOKEN=<the same token>; then restart the server
```

The dashboard then shows two more scenarios, "Real lab: Prometheus raises it" (key 0, disk) and "Real lab: nginx
crashes" (click): each breaks the real container and waits for Alertmanager to open the incident. CPU, memory and
connection faults stay simulated; the benchmark always uses the simulator.
Prometheus: http://127.0.0.1:9090 · Alertmanager: http://127.0.0.1:9093. Stop with `docker compose -f lab/docker-compose.yml down`.
