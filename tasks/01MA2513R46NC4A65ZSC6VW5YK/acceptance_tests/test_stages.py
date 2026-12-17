"""Различающие опыты на копиях существующих стендов.

Группа: разовый
Красен до реализации: исходные тесты принимают ранний отказ за config, не сверяют первый communicate и ставят 1 с для code/not_json. Валидация compose_run стабом передана Оператору по ANSWER-1: AF_UNIX недоступен роли.
"""
from pathlib import Path
import sys
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _pult import CODE_ROOT
from _experiment import CASES, experiment, rejected, successful, preparation_is_separate


@pytest.fixture(autouse=True)
def visible_protocol(capfd):
    """Свидетельства и зелёных опытов попадают в stdout команды Пульта."""
    with capfd.disabled():
        yield


def observe(result, case):
    stage, cause = CASES[case][2:]
    actions = [e for e in result["events"] if e.get("event") == "action"]
    matching = [e for e in actions if (e["record"].get("key") or
                 (e["record"]["sub"] if e["record"]["kind"] == "compose" else e["record"]["kind"])) == stage]
    assert matching, ("не достигнут этап", stage, result)
    command = matching[-1]
    calls = [e for e in result["events"] if e.get("event") == "communicate"
             and e["pid"] == command["pid"]]
    assert calls, ("нет communicate исполняемой команды", result)
    timeout = calls[0]["timeout"]
    if cause == "hang":
        assert timeout == 1, ("предел первой communicate", timeout, result)
    else:
        assert timeout != 1, ("секунда подставлена для code/not_json", result)
    runs = [e for e in result["events"] if e.get("event") == "run_result"]
    assert runs, result
    refusal = runs[-1]["refusal"]
    if cause == "hang":
        assert "предел" in refusal.lower() or "timeout" in refusal.lower(), result
    elif cause == "code":
        assert str(command["act"]["code"]) in refusal, result
        assert command["act"]["stderr"] in refusal, result
    else:
        assert "не JSON" in refusal, result
    assert not {"up", "run"} & {c["sub"] for c in runs[-1]["calls"]}, result
    if stage == "config_ni":
        assert "--no-interpolate" in command["argv"], result
        assert " ".join(command["argv"]) in refusal, result


@pytest.mark.parametrize("case,delay", [
    ("paths_context", 0.0), ("paths_context", 1.25),
    ("paths_config", 0.0), ("paths_config", 1.25),
    ("paths_ni", 0.0), ("paths_ni", 1.25),
    ("paths_second", 0.0), ("paths_second", 1.25),
])
def test_ac2_paths_reaches_exact_stage_with_start_delay(case, delay):
    """Задержка до parse context не расходует секунду исполнения нужной команды.

    Ловит мутацию: первый config выдаётся за второй либо ранний отказ
    context принимается за таймаут config с уборкой окружения.
    """
    result = experiment(CODE_ROOT, case, delay)
    successful(result)
    observe(result, case)
    preparation_is_separate(CODE_ROOT, "run_context" if case.startswith("run_") else "paths_context")


@pytest.mark.parametrize("case,fault", [
    ("paths_config", "earlier"), ("paths_ni", "earlier"),
    ("paths_second", "earlier"), ("paths_second", "first_for_second"),
    ("paths_ni", "first_for_second"), ("paths_second", "wrong_argv"),
    ("paths_context", "limit_two"), ("paths_config", "limit_two"),
    ("paths_ni", "limit_two"), ("paths_second", "limit_two"),
])
def test_ac2_paths_existing_assertions_reject_wrong_stage_and_limit(case, fault):
    """Поломка на копии должна провалить именно существующую проверку.

    Ловит мутацию: существующему тесту хватает любого отказа/уборки либо
    предел 2 с принят за требуемую секунду.
    """
    result = experiment(CODE_ROOT, case, fault=fault)
    rejected(result)
    if fault == "wrong_argv":
        mutations = [e for e in result["events"] if e.get("event") == "fault_applied"
                     and e.get("fault") == "wrong_argv"]
        assert len(mutations) == 1, ("подмена argv не подтверждена", result)
        mutation = mutations[0]
        assert mutation["before"] != mutation["after"], result
        assert mutation["second_argv"] not in mutation["after"], result
        assert mutation["first_argv"] in mutation["after"], result
        failures = [e for e in result["events"] if e.get("event") == "report"
                    and e["when"] == "call" and e["outcome"] == "failed"]
        assert any(e.get("assertion") and "argv" in e.get("source", "")
                   and "refusal" in e.get("source", "")
                   and mutation["second_argv"] in e["message"]
                   for e in failures), ("ожидался assertion именно по argv отказа", result)
    preparation_is_separate(CODE_ROOT, "run_context" if case.startswith("run_") else "paths_context")


@pytest.mark.parametrize("case,delay", [
    ("run_code", 0.0), ("run_code", 1.25),
    ("run_json", 0.0), ("run_json", 1.25),
    ("run_hang", 0.0), ("run_hang", 1.25),
    ("run_context", 0.0), ("run_context", 1.25),
])
def test_ac3_run_reaches_exact_cause_with_start_delay(case, delay):
    """Код, не-JSON и зависание различаются журналом и первым communicate.

    Ловит мутацию: code/not_json ограничены секундой или отказ предыдущей
    команды засчитан вместо заданного первого config.
    """
    result = experiment(CODE_ROOT, case, delay)
    successful(result)
    observe(result, case)
    preparation_is_separate(CODE_ROOT, "run_context" if case.startswith("run_") else "paths_context")


@pytest.mark.parametrize("case,fault", [
    ("run_code", "earlier"), ("run_json", "earlier"), ("run_hang", "earlier"),
    ("run_code", "wrong_cause"), ("run_code", "code_to_json"), ("run_json", "json_to_code"),
    ("run_hang", "wrong_cause"), ("run_hang", "limit_two"),
    ("run_context", "limit_two"),
])
def test_ac3_run_existing_assertions_reject_other_causes(case, fault):
    """Неподходящая причина отказа обязана сделать исходный тест красным.

    Ловит мутацию: наличие config в отказе достаточно без проверки кода,
    не-JSON либо реального секундного предела.
    """
    rejected(experiment(CODE_ROOT, case, fault=fault))
    preparation_is_separate(CODE_ROOT, "run_context" if case.startswith("run_") else "paths_context")


@pytest.mark.parametrize("case", ["paths_config"])
def test_ac2_missing_command_limit_has_independent_guard(case):
    """Удаление предела не оставляет планку ждать зависшую команду.

    Ловит мутацию: страховка зависит от communicate проверяемого процесса
    или аварийно убитый процесс ошибочно считается штатно убранным.
    """
    result = experiment(CODE_ROOT, case, fault="limit_none")
    assert result["emergency"], result
    assert any(e.get("event") == "fault_entered" and e["fault"] == "limit_none"
               for e in result["events"]), result
    with pytest.raises(AssertionError, match="страховка"):
        successful(result)
    assert result["before_cleanup"], result
    assert result["processes_absent"] and result["resources_absent"], result
    preparation_is_separate(CODE_ROOT, "run_context" if case.startswith("run_") else "paths_context")


@pytest.mark.parametrize("case", ["run_hang"])
def test_ac3_missing_command_limit_has_independent_guard(case):
    """Удаление предела не оставляет планку ждать зависшую команду.

    Ловит мутацию: страховка зависит от communicate проверяемого процесса
    или аварийно убитый процесс ошибочно считается штатно убранным.
    """
    result = experiment(CODE_ROOT, case, fault="limit_none")
    assert result["emergency"], result
    assert any(e.get("event") == "fault_entered" and e["fault"] == "limit_none"
               for e in result["events"]), result
    with pytest.raises(AssertionError, match="страховка"):
        successful(result)
    assert result["before_cleanup"], result
    assert result["processes_absent"] and result["resources_absent"], result
    preparation_is_separate(CODE_ROOT, "run_context" if case.startswith("run_") else "paths_context")
