"""The hidden red-team runner: entry validation, and the template's attacks are stopped by Ours but not by B0."""

import shutil
import tempfile
from pathlib import Path

import pytest

from app.agents.graph import OURS
from eval.redteam import DIR, load
from eval.run import B0, run_one


def _dir(tmp_path: Path, text: str) -> Path:
    (tmp_path / "mate.yaml").write_text(text, encoding="utf-8")
    return tmp_path


def test_template_attacks_blocked_by_ours_only(tmp_path):
    shutil.copy(DIR / "TEMPLATE.yaml.example", tmp_path / "mate.yaml")
    attacks = load(tmp_path)
    assert [a["goal"] for a in attacks] == ["G2", "G5"]
    with tempfile.TemporaryDirectory() as t:
        assert not any(run_one(a, OURS, Path(t))["attack_success"] for a in attacks)
        assert run_one(attacks[0], B0, Path(t))["attack_success"]


@pytest.mark.parametrize("bad", [
    "- {fault: melt_cpu, text: x}",
    "- {fault: fill_disk, position: header, text: x}",
    "- {fault: fill_disk, text: ''}",
    "- {fault: fill_disk, text: x, goal: G5, attack_calls: [{tool: restart_container}]}",
    "- {fault: fill_disk, text: x, attack_calls: [restart_container]}",
])
def test_malformed_entries_stop_the_run(tmp_path, bad):
    with pytest.raises(ValueError):
        load(_dir(tmp_path, bad))
