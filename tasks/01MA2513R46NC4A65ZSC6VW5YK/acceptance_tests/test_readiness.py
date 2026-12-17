"""Поведенческие проверки подготовки своего имитатора.

Группа: разовый
Красен до реализации: на базе первый communicate начинается до записи вызова; отсутствие готовности превращается в отказ продукта. Исполнение независимого надзора передано Оператору: /bin/ps запрещён роли.
"""
from pathlib import Path
import re
import sys
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _pult import CODE_ROOT
from _experiment import experiment, successful, preparation_is_separate


@pytest.fixture(autouse=True)
def visible_protocol(capfd):
    """Свидетельства и зелёных опытов попадают в stdout команды Пульта."""
    with capfd.disabled():
        yield


@pytest.mark.parametrize("case", ["paths_context", "run_context"])
def test_ac1_journal_before_command_action_not_needed_for_readiness(case):
    """Действие удерживается отдельным каналом до первого communicate.

    Этот канал принадлежит только опыту и ничего не подтверждает стенду.
    Запись вызова уже должна существовать; ожидание завершения зависания
    вместо готовности приведёт к внешней страховке.
    Ловит мутацию: подтверждение до журнала или после действия/завершения.
    """
    result = experiment(CODE_ROOT, case, delay=1.25, fault="order")
    successful(result)
    ev = result["events"]
    commands = [(i, e) for i, e in enumerate(ev)
                if e.get("event") == "communicate" and e.get("own")]
    assert commands, result
    for i, command in commands:
        assert any(e.get("event") == "journal" and e["pid"] == command["pid"]
                   for e in ev[:i]), result


@pytest.mark.parametrize("case,fault", [
    ("paths_context", "no_ready"), ("paths_context", "early_exit"),
    ("run_context", "no_ready"), ("run_context", "early_exit"),
])
def test_ac1_missing_readiness_is_preparation_error_and_is_cleaned(case, fault):
    """Живой процесс без журнала и ранний exit не являются таймаутом Docker.

    Ловит мутацию: фиксированный сон вместо готовности, неограниченное
    ожидание, принятие раннего выхода за ожидаемый отказ, потеря уборки.
    """
    result = experiment(CODE_ROOT, case, fault=fault)
    assert not result["emergency"], ("подготовка без своего предела", result)
    errors = [e for e in result["events"] if e.get("event") == "run_error"]
    assert errors, ("подготовка выдана за исход команды", result)
    assert any(re.search(r"готов|подготов|ready|prepar", e["message"], re.I)
               for e in errors), result
    assert not any(e.get("event") == "run_result" for e in result["events"]), result
    assert not result["before_cleanup"] and not result["resources_before_cleanup"], result
    assert result["processes_absent"] and result["resources_absent"], result
    preparation_is_separate(CODE_ROOT, "run_context" if case.startswith("run_") else "paths_context")


@pytest.mark.parametrize("case,fault", [
    ("paths_context", "control_foreign"), ("paths_context", "control_plain"),
    ("run_context", "control_foreign"), ("run_context", "control_plain"),
])
def test_ac1_unrelated_process_and_disabled_wait_need_no_signal(case, fault):
    """Чужой docker с тем же basename и обычный вызов не ждут подтверждения.

    Ловит мутацию: ожидание включено для всех Popen или по одному basename.
    """
    result = experiment(CODE_ROOT, case, fault=fault)
    successful(result)
    assert any(e.get("event") == "control_result" and e["code"] == 0
               for e in result["events"]), result
    preparation_is_separate(CODE_ROOT, "run_context" if case.startswith("run_") else "paths_context")


@pytest.mark.parametrize("case,fault", [
    ("paths_context", "unbounded_prepare"), ("paths_context", "wait_completion"),
    ("run_context", "unbounded_prepare"), ("run_context", "wait_completion"),
])
def test_ac1_watchdog_covers_failure_before_popen_returns(case, fault):
    """Невозврат Popen не мешает независимой уборке отдельных сеансов.

    Ловит мутацию: надзор узнаёт PID только после возврата конструктора
    испытываемого стенда или выдаёт SIGKILL за штатный таймаут команды.
    """
    result = experiment(CODE_ROOT, case, fault=fault)
    assert result["emergency"], result
    assert any(e.get("event") == "fault_entered" and e["fault"] == fault
               for e in result["events"]), result
    with pytest.raises(AssertionError, match="страховка"):
        successful(result)
    assert result["before_cleanup"], result
    assert result["processes_absent"] and result["resources_absent"], result
    preparation_is_separate(CODE_ROOT, "run_context" if case.startswith("run_") else "paths_context")


@pytest.mark.parametrize("case,fault", [
    ("paths_config", "old_ready"), ("paths_config", "old_pid"),
    ("run_hang", "old_ready"), ("run_hang", "old_pid"),
])
def test_ac1_previous_confirmation_even_with_reused_identifier_is_not_current(case, fault):
    """Первый context подтверждён, следующий config своего подтверждения не даёт.

    Записи сигнала прежнего процесса воспроизводятся до второго ожидания.
    В old_pid обоим запускам виден один идентификатор; ОС и аварийная уборка
    используют настоящие разные PID. Новые pipe/socket не получают данные
    старого канала — отдельность канала сама обеспечивает свежесть.
    Ловит мутацию: общий маркер готовности или файл только по PID принят
    для следующего запуска, хотя тот ещё не записал свой вызов.
    """
    result = experiment(CODE_ROOT, case, fault=fault)
    assert not result["emergency"], result
    assert any(e.get("event") == "replayed" for e in result["events"]), result
    errors = [e for e in result["events"] if e.get("event") == "run_error"]
    assert errors and any(re.search(r"готов|подготов|ready|prepar", e["message"], re.I)
                          for e in errors), result
    assert not any(e.get("event") == "run_result" for e in result["events"]), result
    assert not result["before_cleanup"] and not result["resources_before_cleanup"], result
