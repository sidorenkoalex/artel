"""Разовые точные измерения сигнальной матрицы, без правки прежних assertGreater.

Группа: разовый
Красен до реализации: нет подтверждения безопасной уборки и публичного решения; база отвергается assert до запуска процессов.
Зелёную валидацию с неизменным living_processes выполняет исполнитель с доступным ps по С2.1.
"""

import json
import signal
import sys
from pathlib import Path

import pytest
from orchestrator import canary, store

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _history import load_case, observe_decisions, read_decisions, check_confirmed


@pytest.mark.parametrize("mode,signame,expected", [
    ("after_fork", "SIGTERM", 1), ("after_fork", "SIGHUP", 1),
    ("before_fork", "SIGTERM", 1), ("before_fork", "SIGHUP", 1),
    ("raise_oserror", "SIGTERM", 1), ("raise_runtime", "SIGTERM", 1),
    ("after_fork", "SIGINT", 0),
])
def test_ac7_exact_delta_for_each_early_signal(mode, signame, expected, tmp_path):
    """Считает строки изолированной БД на каждом конкретном входе раннего окна.

    Ловит мутацию: потеря строки даёт 0 вместо 1; дубль даёт 2 вместо 1;
    запись раннего SIGINT даёт 1 вместо 0. Проверки удаления и живости
    прежнего стенда исполняются, чтение процессов не подменяется.
    """
    assert hasattr(canary, "cleanup_decision"), "cleanup_decision ещё нет"
    module, case = load_case("early")
    signum = getattr(signal, signame)
    try:
        case.setUp()
        before = [dict(row) for row in case.rows()]
        with observe_decisions(module, tmp_path) as path:
            code, state, stdout, stderr = case.run_early(mode, signum)
        after = [dict(row) for row in case.rows()]
        print(json.dumps({"mode": mode, "signal": signame, "before": before,
                          "after": after, "code": code, "state": state,
                          "stdout": stdout, "stderr": stderr}, ensure_ascii=False))
        assert after[:len(before)] == before
        assert len(after) - len(before) == expected
        assert state.get("delivered") is True
        if expected:
            assert code == 128 + int(signum)
            assert signame in after[-1]["outcome"]
            assert after[-1]["verdict"] != "green"
        case.assert_dirs_removed(state, stdout, stderr)
        if mode in ("after_fork", "before_fork"):
            assert not module.pid_alive(state["drive_pid"])
            assert not module.pid_alive(state["suite_pid"])
            check_confirmed(read_decisions(path))
        if mode == "after_fork":
            assert state["alive_before_signal"] == {"suite": True, "drive": True}
        if mode == "before_fork":
            assert state["drive_ignored"] == {"SIGTERM": False, "SIGHUP": False}
    finally:
        assert case.doCleanups(), "не завершилась обязательная уборка раннего стенда"


def test_ac7_ignored_sigint_has_one_row_in_each_run_and_equal_outcomes(tmp_path):
    """Оба входа выполняются: контроль без сигнала и унаследованный SIG_IGN.

    Ловит мутацию: две одинаковые строки в каждом запуске сохраняют
    равенство исходов, но нарушают каждое из двух точных приращений 1.
    """
    assert hasattr(canary, "cleanup_decision"), "cleanup_decision ещё нет"
    module, case = load_case("early")
    outcomes = []
    try:
        case.setUp()
        for signum in (None, signal.SIGINT):
            before = [dict(row) for row in case.rows()]
            with observe_decisions(module, tmp_path) as path:
                code, state, stdout, stderr = case.run_early(
                    "after_fork", signum, sigint="ignore", drive="short")
            after = [dict(row) for row in case.rows()]
            print(json.dumps({"signal": int(signum) if signum else None,
                              "before": before, "after": after, "code": code,
                              "state": state, "stdout": stdout, "stderr": stderr},
                             ensure_ascii=False))
            assert after[:len(before)] == before
            assert len(after) - len(before) == 1
            outcomes.append((code, after[-1]["outcome"], after[-1]["verdict"]))
            assert "KeyboardInterrupt" not in stderr
            assert not module.pid_alive(state["drive_pid"])
            case.assert_dirs_removed(state, stdout, stderr)
            check_confirmed(read_decisions(path))
            if signum is not None:
                assert state["sigint_ignored_at_delivery"] is True
        assert outcomes[0] == outcomes[1]
    finally:
        assert case.doCleanups(), "не завершилась уборка двух запусков SIG_IGN"


@pytest.mark.parametrize("signame", ["SIGTERM", "SIGHUP"])
def test_ac7_lifecycle_signal_has_exactly_one_own_non_green_row(signame, tmp_path):
    """Выполняет прежнюю доставку после публикации и считает точное приращение.

    Ловит мутацию: запись в двух обработчиках оставляет две строки при
    прежней зелёной проверке последней; здесь допустима только одна.
    """
    assert hasattr(canary, "cleanup_decision"), "cleanup_decision ещё нет"
    module, case = load_case("lifecycle")
    try:
        case.setUp()
        before = [dict(row) for row in store.all_canary_runs(store.db())]
        with observe_decisions(module, tmp_path) as path:
            state = case.assert_signal_cleanup(getattr(signal, signame))
        after = [dict(row) for row in store.all_canary_runs(store.db())]
        print(json.dumps({"signal": signame, "before": before, "after": after,
                          "state": state}, ensure_ascii=False))
        assert after[:len(before)] == before
        assert len(after) - len(before) == 1
        assert signame in after[-1]["outcome"]
        assert after[-1]["verdict"] != "green"
        check_confirmed(read_decisions(path))
    finally:
        assert case.doCleanups(), "не завершилась уборка lifecycle"


def test_ac7_timeout_measurement_reuses_the_single_ac3_scenario(real_git, monkeypatch):
    """Включает тот же timeout AC-3 в разовый отчёт с числом строк до и после.

    Ловит мутацию: вторая запись сбоя или запуск следующего задания
    нарушают точные проверки единственного постоянного сценария AC-3.
    Новый постоянный сценарий не создаётся.
    """
    assert hasattr(canary, "cleanup_decision"), "cleanup_decision ещё нет"
    from tests import test_canary_cleanup_contract as contract
    from orchestrator.doctor import orphans

    assert hasattr(orphans, "orphan_temp_dirs"), "публичного поиска F3 ещё нет"
    before = [dict(row) for row in store.all_canary_runs(store.db())]
    contract.test_ac3_timeout_retains_pair_across_owner_death_and_stale_doctor_search(
        real_git, monkeypatch)
    after = [dict(row) for row in store.all_canary_runs(store.db())]
    print(json.dumps({"input": "sequential-timeout", "before": before,
                      "after": after}, ensure_ascii=False))
    assert after[:len(before)] == before
    assert len(after) - len(before) == 1
    assert after[-1]["verdict"] != "green"
