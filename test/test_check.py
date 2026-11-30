"""Proste testy dla scripts/check.py (uruchom: pytest)."""

import subprocess
import sys
from pathlib import Path

from scripts import check

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "check.py"


def test_build_steps_check_mode():
    steps = {s.name: s.cmd for s in check.build_steps(fix=False)}
    assert "--check" in steps["ruff format"]
    assert "--fix" not in steps["ruff check"]
    assert "-check" in steps["terraform fmt"]


def test_build_steps_fix_mode():
    steps = {s.name: s.cmd for s in check.build_steps(fix=True)}
    assert "--fix" in steps["ruff check"]
    assert "--check" not in steps["ruff format"]
    assert "-check" not in steps["terraform fmt"]


def test_run_skips_missing_tool(capsys):
    step = check.Step("fake", "ruff", ["x"], "narzedzie-ktorego-nie-ma-xyz")
    assert check.run(step) is True
    assert "SKIP" in capsys.readouterr().out


def test_help_exits_zero():
    result = subprocess.run([sys.executable, str(SCRIPT), "--help"], capture_output=True, text=True)
    assert result.returncode == 0
    assert "--fix" in result.stdout


def _steps(fix, tmp_path, monkeypatch, with_terraform_dir=False):
    if with_terraform_dir:
        (tmp_path / ".terraform").mkdir()
    monkeypatch.setattr(check, "ROOT", tmp_path)
    return check.build_steps(fix=fix)


def test_build_steps_exact_commands_check_mode(tmp_path, monkeypatch):
    steps = _steps(False, tmp_path, monkeypatch)
    assert [(s.name, s.group, s.cmd, s.tool) for s in steps] == [
        ("ruff check", "ruff", ["ruff", "check", "scripts"], "ruff"),
        ("ruff format", "ruff", ["ruff", "format", "scripts", "--check"], "ruff"),
        (
            "terraform fmt",
            "terraform",
            ["terraform", "fmt", "-recursive", "-check", "-diff"],
            "terraform",
        ),
    ]


def test_build_steps_exact_commands_fix_mode(tmp_path, monkeypatch):
    steps = _steps(True, tmp_path, monkeypatch)
    assert [s.cmd for s in steps] == [
        ["ruff", "check", "scripts", "--fix"],
        ["ruff", "format", "scripts"],
        ["terraform", "fmt", "-recursive"],
    ]


def test_build_steps_adds_validate_only_after_init(tmp_path, monkeypatch):
    steps = _steps(False, tmp_path, monkeypatch, with_terraform_dir=True)
    assert len(steps) == 4
    last = steps[-1]
    assert (last.name, last.group, last.cmd, last.tool) == (
        "terraform validate",
        "terraform",
        ["terraform", "validate"],
        "terraform",
    )


def test_root_points_to_repo_root():
    assert (check.ROOT / "scripts" / "check.py").is_file()


def test_run_reports_success(capsys):
    step = check.Step("good", "ruff", [sys.executable, "-c", "pass"], sys.executable)
    assert check.run(step) is True
    assert capsys.readouterr().out == "OK    good\n"


def test_run_reports_failure_with_output(capsys):
    code = "import sys; print('to-stdout'); print('to-stderr', file=sys.stderr); sys.exit(3)"
    step = check.Step("bad", "ruff", [sys.executable, "-c", code], sys.executable)
    assert check.run(step) is False
    out = capsys.readouterr().out
    assert out.startswith("FAIL  bad\n")
    assert "to-stdout" in out
    assert "to-stderr" in out


def test_run_skip_message_names_step_and_tool(capsys):
    step = check.Step("fake", "ruff", ["x"], "brak-takiego-narzedzia-xyz")
    check.run(step)
    assert capsys.readouterr().out == "SKIP  fake: brak 'brak-takiego-narzedzia-xyz' w PATH\n"


def _run_main(monkeypatch, argv, results):
    seen = {}

    def fake_build_steps(fix):
        seen["fix"] = fix
        return [
            check.Step("a", "ruff", ["a"], "a"),
            check.Step("b", "terraform", ["b"], "b"),
        ]

    monkeypatch.setattr(check, "build_steps", fake_build_steps)
    monkeypatch.setattr(check, "run", lambda step: results[step.name])
    monkeypatch.setattr(sys, "argv", ["check.py", *argv])
    return seen, check.main()


def test_main_all_ok(monkeypatch, capsys):
    seen, code = _run_main(monkeypatch, [], {"a": True, "b": True})
    assert code == 0
    assert seen["fix"] is False
    assert "Wszystko OK." in capsys.readouterr().out


def test_main_reports_failed_steps(monkeypatch, capsys):
    _, code = _run_main(monkeypatch, [], {"a": False, "b": False})
    assert code == 1
    out = capsys.readouterr().out
    assert "Niepowodzenia: a, b" in out
    assert "Wszystko OK." not in out


def test_main_fix_flag_is_passed(monkeypatch):
    seen, _ = _run_main(monkeypatch, ["--fix"], {"a": True, "b": True})
    assert seen["fix"] is True


def test_main_skip_ignores_failures_in_group(monkeypatch, capsys):
    _, code = _run_main(monkeypatch, ["--skip", "ruff"], {"a": False, "b": True})
    assert code == 0
    assert "Niepowodzenia" not in capsys.readouterr().out
