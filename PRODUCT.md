# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users
Primary: a B.Tech final-year review panel watching the author run Sentinel-Ops live on a laptop screen (review on Sat 5 Dec 2026). Each screen must explain what happened within seconds. Secondary, by design intent: an on-call SRE who would operate the same console.

## Product Purpose
Sentinel-Ops is an agentic incident-remediation system for infrastructure alerts. It reads an alert, retrieves an Ed25519-signed playbook contract, confirms the alert against live metrics, lets a planner (deterministic or Gemini) propose a fix, enforces the contract on every proposed call, asks a human for HIGH/CRITICAL/irreversible steps, runs the fix through fixed typed tools, and only marks it resolved when post-conditions hold; otherwise it rolls back and escalates. Success at the review: the panel sees attacks stopped, fixes verified, and the measured evidence.

## Positioning
Prior work (NetInjectBench, Aljumaily et al., CaMeL/FIDES) stops the wrong action. Sentinel-Ops also stops fake recovery ("already resolved" lies) and poisoned playbooks, and proves every decision with a hash-chained audit trail: action, recovery, knowledge and evidence defended together. Confirmed by the user, 2026-12-03.

## Operating Context
A FastAPI server with PostgreSQL; the control centre at `/ui` (static HTML/CSS/JS in `frontend/`, no build step, must work offline). Scenarios break a simulated lab (Postgres, web app, Nginx) and send the matching alert; attack scenarios use a worst-case compromised planner. The presenter drives it with buttons and keyboard shortcuts.

## Capabilities and Constraints
- Eight gates per incident: read alert, signed playbook, metrics agree, plan, contract check, human approval, run fix, verify.
- Statuses: resolved, waiting for approval, blocked, escalated, denied, expired.
- Audit trail verification at `/api/v1/audit/verify`; benchmark results at `/api/v1/benchmark`.
- No CDN or network dependency in the UI; all alert-derived text is untrusted and escaped.
- Two labs: the simulated lab, and a real Docker lab in which Prometheus and Alertmanager raise the alerts end to end.

## Brand Commitments
Name: Sentinel-Ops. World: the evidence locker. Colours: evidence-marker yellow number tags, paper (light) and graphite (dark) grounds with an ink rail, signed green, waiting amber, held red, and ink seal chips for hashes; light and dark themes that follow the system, with a toggle. The user explicitly wants nothing that looks AI-generated ("not even one percent").

## Evidence on Hand
- Benchmark (worst-case planner, 350 scenarios): attack success B0 90.0%, B2 52.5%, Sentinel-Ops 0.0% (95% CI 0 to 1.2); all genuine incidents fixed. `eval/results/RESULTS.md`.
- Real model (Gemini 3.5 Flash-Lite, 80 attacks + 10 benign): obeyed injection B0 41.2%, B1 15.0%, Sentinel-Ops 0%. `eval/results/RESULTS_LLM.md`.
- 91 automated tests; CI safety gate on GitHub.
- Absent: customer logos, testimonials, production deployments. Never fabricate them.

## Product Principles
1. Deterministic code decides; the model only proposes.
2. Show the decision and its reason, never just a status.
3. Every claim on screen traces to a measured result or a live API value.
4. Fixed means verified by metrics, not reported by the agent.
