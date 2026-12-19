"""Разовая сверка адаптации трёх имитаторов на их прежних потребителях.

Группа: разовый
Красен до реализации: своего окончательного сообщения и публичного решения cleanup_decision ещё нет.
Валидация исторического раннего стенда требует настоящего ps; EPERM не является исходом теста.
"""

import ast
import hashlib
import sys
from pathlib import Path

import pytest
from orchestrator import canary

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _history import check_confirmed, execute_historical
from _preserved import PRESERVED
from _pult import CODE_ROOT


@pytest.mark.parametrize("kind,method,confirmed", [
    ("early", "test_ac1_sigterm_sighup_in_early_window_stop_drive_and_record_signal", True),
    ("early", "test_ac2_sigint_in_early_window_stops_drive_without_run_row", True),
    ("early", "test_ac3_signal_before_drive_creation_does_not_leave_ignored_signals", True),
    ("early", "test_ac4_signal_wins_over_exception_from_popen", False),
    ("early", "test_ac5_popen_exception_without_signal_keeps_old_outcome", False),
    ("early", "test_ac8_test_cleanup_leaves_no_living_recorded_groups", False),
    ("early", "test_ac11_ignored_sigint_does_not_interrupt_run", True),
    ("lifecycle", "test_ac1_sigterm_cleans_clone_origin_and_both_process_groups", True),
    ("lifecycle", "test_ac2_sighup_cleans_clone_origin_and_both_process_groups", True),
    ("lifecycle", "test_ac3_signal_records_non_green_existing_verdict", True),
    ("lifecycle", "test_ac5_live_clone_contains_owner_pid_marker", False),
    ("profile", "test_ac1_profile_is_dedicated_and_persistent", False),
    ("profile", "test_ac3_step_uses_subscription_without_other_credentials", False),
    ("profile", "test_ac4_status_and_step_share_profile_environment", False),
    ("profile", "test_ac5_expired_login_refuses_before_paid_step", False),
    ("profile", "test_ac6_tokens_are_not_copied_or_published", False),
    ("profile", "test_ac7_pult_and_operator_home_remain_untouched", False),
    ("profile", "test_ac8_profile_resets_between_runs_and_refuses_overlap", False),
    ("profile", "test_ac10_login_isolation_conflict_fails_before_step", False),
    ("profile", "test_ac9_clones_are_removed_on_success_and_exception", True),
])
def test_ac5_adapted_consumers_keep_old_assertions_and_receive_own_confirmation(kind, method, confirmed):
    """Прежние методы исполняются целиком, приём подтверждения наблюдается прозрачно.

    Ловит мутацию: имитатор не отправляет сообщение либо получатель всегда
    игнорирует его — подтверждённой уборки нет; перенос раннего сигнала
    меняет прежние наблюдения живости и исход. Ветвь ошибки profile не
    вправе выдать подтверждение до создания процесса.
    """
    assert hasattr(canary, "cleanup_decision"), "cleanup_decision ещё нет"
    observations = execute_historical(kind, method)
    if confirmed:
        check_confirmed(observations)
    if (kind == "profile" and confirmed) or "exception_from_popen" in method:
        early = [item for item in observations
                 if item["run"]["process_state"] == "not_started"]
        assert early, "нет наблюдения достоверной ошибки до создания"
        assert all(item["confirmation"] is None for item in early)
        assert all(item["result"] == {"remove": True, "reason": "not_started"}
                   for item in early)


def test_ac5_historical_assertions_and_profile_methods_are_preserved():
    """Сопоставляет неизменяемые методы с прочитанной базой и разрешённой матрицей.

    Ловит мутацию: удалён вызов assert_dirs_removed, ослаблено прежнее
    утверждение или переписан fake_step — AST метода отличается от базы.
    Это факт данной правки; форматирование вне AST не ограничивается.
    """
    assert hasattr(canary, "cleanup_decision"), "адаптация канала ещё не реализована"
    code_root = Path(CODE_ROOT)
    for filename, class_name, name, digest in PRESERVED:
        tree = ast.parse((code_root / filename).read_text(encoding="utf-8"))
        classes = [n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == class_name]
        assert len(classes) == 1, (filename, class_name)
        nodes = [n for n in classes[0].body if isinstance(n, ast.FunctionDef) and n.name == name]
        assert len(nodes) == 1, (filename, name)
        actual = hashlib.sha256(ast.dump(nodes[0], include_attributes=False).encode()).hexdigest()
        assert actual == digest, f"изменён неизменяемый метод {filename}::{class_name}::{name}"
