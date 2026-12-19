"""Разовая проверка изменения ожидания в существующем lifecycle-сценарии.

Группа: разовый
Красен до реализации: timeout возвращается из cmd_canary, а AC-4 требует ровно SystemExit(1).
"""

import importlib
from unittest import mock

from orchestrator import canary


def test_ac4_existing_lifecycle_distinguishes_timeout_from_normal_and_exception():
    """Исполняются прежние три ветви и их проверки suite с точным новым исходом.

    Ловит мутацию: возврат, RuntimeError, SystemExit(0) или SystemExit(2)
    вместо SystemExit(1) в timeout отвергаются; изменение normal/exception
    отвергается отдельно. Исторический метод и его утверждения не меняются.
    """
    module = importlib.import_module(
        "tests.test_01m4axpy1py4ps1yafamd47vby_canary_lifecycle")
    name = "test_ac4_suite_run_stops_on_normal_timeout_and_exception"
    case = module.CanaryLifecycleTest(name)
    original = canary.cmd_canary
    observed = []

    def checked(*args, **kwargs):
        index = len(observed)
        assert index < 3, "исторический метод добавил подслучай вне AC-4"
        kind = ("normal", "timeout", "exception")[index]
        try:
            result = original(*args, **kwargs)
        except BaseException as exc:
            observed.append(kind)
            if kind == "timeout":
                assert type(exc) is SystemExit, repr(exc)
                assert exc.code == 1, repr(exc)
            elif kind == "exception":
                assert type(exc) is RuntimeError, repr(exc)
            else:
                raise AssertionError("normal обязан вернуться без исключения") from exc
            raise
        observed.append(kind)
        assert kind == "normal", f"{kind}: неожиданный обычный возврат"
        return result

    try:
        case.setUp()
        with mock.patch.object(canary, "cmd_canary", checked):
            getattr(case, name)()
        assert observed == ["normal", "timeout", "exception"]
    finally:
        case.doCleanups()
