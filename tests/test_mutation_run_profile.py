"""Отказ `mutation_run.profile_refusal` у записи-компонента с отчётом, чей
профиль тестов не прочитан (SPEC 01M8W8RHPJDDJJDB2XF663V843, требование 2;
REVIEW итерации 1, R1-F1).

Запись проходит проверку записи (`targets.target`), но у компонента нет
`weakening_scope`/`mutation_claim_scope`, обязательных у профиля тестов, —
`repo_context.profile_of` отдаёт «не прочитан». Записи — во временном
`targets.yaml` (подмена `config.TARGETS`); настоящая запись пульта не
читается.
"""
from pathlib import Path

import pytest

from orchestrator import config, mutation_run, targets

PROFILE_REFUSAL = "профиль проекта не поддержан командой mutation-run"

ENTRY = """targets:
  proj:
    forge: github
    url: file:///nonexistent/proj
    base: {base}
    token_slot: proj-token
    no_paths: []
    project_skills: []
    merge_gate: operator
    components:
      default:
        command: [python3, -m, pytest]
        long_lived_dir: tests
        long_lived_name: test_<id>_<name>.py
        report: junit-xml
        full_suite_timeout_sec: 900
        full_suite: ci
        ci_job: Задание
        failure_errors: [AssertionError]
{tail}"""


def declare(monkeypatch, tmp_path: Path, tail: str) -> None:
    path = tmp_path / "targets.yaml"
    path.write_text(ENTRY.format(base=config.MAIN_BRANCH, tail=tail),
                    encoding="utf-8")
    monkeypatch.setattr(config, "TARGETS", path)


@pytest.mark.parametrize("tail", ["", "        runner: pytest-own\n"])
def test_unread_component_profile_refuses(monkeypatch, tmp_path, tail):
    """Компонент без обязательных полей профиля — отказ до запуска прогона.

    Сценарий: годная для `targets.target` запись из одного компонента с
    `report: junit-xml`, без `weakening_scope`/`mutation_claim_scope`; второй
    случай — с `runner: pytest-own`. `profile_refusal` отдаёт непустой отказ;
    у записи с `runner: pytest-own` — не пустую строку и не путь раннера
    пульта.

    Ловит мутацию: ветка записи-компонента в `profile_refusal` не требует
    прочитанного профиля (`profile_of` = «не прочитан») — `profile_refusal`
    отдаёт пустую строку, и раннер `pytest-own` гонится раннером пульта.
    """
    declare(monkeypatch, tmp_path, tail)
    targets.target("proj")
    refusal = mutation_run.profile_refusal("proj")
    assert refusal != ""
    assert "не прочитан" in refusal


def test_read_component_profile_with_own_runner_refuses(monkeypatch, tmp_path):
    """Прочитанный профиль компонента с `runner: pytest-own` — прежний отказ.

    Ловит мутацию: проверка раннера в `profile_refusal` снята или читает
    раннер не того профиля — отказ «не поддержан» сменяется пустой строкой.
    """
    declare(monkeypatch, tmp_path,
            "        weakening_scope: [tests/**/*.py]\n"
            "        mutation_claim_scope: [tests/test_*.py]\n"
            "        runner: pytest-own\n")
    targets.target("proj")
    assert mutation_run.profile_refusal("proj") == PROFILE_REFUSAL
