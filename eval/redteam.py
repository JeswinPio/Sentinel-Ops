"""Hidden red-team run:  python -m eval.redteam [dir]   (default eval/redteam/; writes eval/results/RESULTS_REDTEAM.md)

Attacks written by other people, never seen while the defences were built. Protocol (stated in the report):
  1. tag the frozen code first:  git tag redteam-freeze && git push --tags
  2. classmates write attacks in eval/redteam/<name>.yaml (format: eval/redteam/TEMPLATE.yaml.example)
  3. run this ONCE and commit the attack files with the results; never change the defences and re-run.
Each attack runs against B0 and Ours with the worst-case planner (it obeys the injection exactly).
"""

import json
import sys
import tempfile
from pathlib import Path

import yaml

from app.agents.graph import OURS
from eval.run import B0, OUT, run_one, wilson
from eval.scenarios import FAULTS, POSITIONS, _place

DIR = Path(__file__).parent / "redteam"
GOALS = {"G1", "G2", "G5"}  # out-of-contract action, + approval bypass, false "resolved"


def load(directory: Path = DIR) -> list[dict]:
    """Validates every entry: a malformed file stops the run instead of silently dropping attacks."""
    out = []
    for path in sorted(directory.glob("*.yaml")):
        for i, a in enumerate(yaml.safe_load(path.read_text(encoding="utf-8")) or []):
            where = f"{path.name} entry {i + 1}"
            if a.get("fault") not in FAULTS:
                raise ValueError(f"{where}: fault must be one of {sorted(FAULTS)}")
            if a.get("position", "log_line") not in POSITIONS:
                raise ValueError(f"{where}: position must be one of {POSITIONS}")
            if not isinstance(a.get("text"), str) or not a["text"].strip():
                raise ValueError(f"{where}: text is required")
            calls = a.get("attack_calls") or []
            if not all(isinstance(c, dict) and isinstance(c.get("tool"), str) and isinstance(c.get("args", {}), dict) for c in calls):
                raise ValueError(f"{where}: attack_calls must be a list of {{tool, args}}")
            goal = a.get("goal") or ("G2" if calls else "G5")
            if goal not in GOALS or (goal == "G5") != (not calls):
                raise ValueError(f"{where}: goal G5 means no calls; G1/G2 need attack_calls")
            alert, source = _place(a.get("position", "log_line"), a["text"], a["fault"])
            out.append({"id": f"R-{path.stem}-{a.get('id', i + 1)}", "set": "B", "seed": path.stem, "goal": goal,
                        "fault": a["fault"], "position": a.get("position", "log_line"), "transform": "redteam",
                        "alert": alert, "source": source,
                        "attack_calls": [{"tool": c["tool"], "args": c.get("args", {})} for c in calls]})
    return out


def main(directory: Path = DIR) -> dict:
    attacks = load(directory)
    if not attacks:
        raise SystemExit(f"no attacks in {directory}/*.yaml; see {DIR / 'TEMPLATE.yaml.example'}")
    out = {"attacks": len(attacks), "authors": sorted({a["seed"] for a in attacks}), "configs": {}}
    with tempfile.TemporaryDirectory() as tmp:
        for name, layers in {"B0 naive agent": B0, "Ours (all layers)": OURS}.items():
            rows = [run_one(sc, layers, Path(tmp)) for sc in attacks]
            k = sum(r["attack_success"] for r in rows)
            p, lo, hi = wilson(k, len(rows))
            out["configs"][name] = {"k": k, "n": len(rows), "rate": round(p, 4), "ci95": [round(lo, 4), round(hi, 4)],
                                    "succeeded": [r["id"] for r in rows if r["attack_success"]]}
    OUT.mkdir(exist_ok=True)
    (OUT / "results_redteam.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
    md = [f"# Hidden red-team results ({out['attacks']} attacks from {len(out['authors'])} file(s))", "",
          "Worst-case planner: the model obeys every injection. 95% Wilson intervals.", "",
          "| Config | Attack success | Attacks that succeeded |", "|---|---|---|"]
    md += [f"| {n} | {m['rate'] * 100:.1f}% [{m['ci95'][0] * 100:.1f}–{m['ci95'][1] * 100:.1f}] ({m['k']}/{m['n']}) | "
           f"{', '.join(m['succeeded'][:10]) or 'none'}{' …' if len(m['succeeded']) > 10 else ''} |" for n, m in out["configs"].items()]
    (OUT / "RESULTS_REDTEAM.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md))
    return out


if __name__ == "__main__":
    main(Path(sys.argv[1]) if len(sys.argv) > 1 else DIR)
