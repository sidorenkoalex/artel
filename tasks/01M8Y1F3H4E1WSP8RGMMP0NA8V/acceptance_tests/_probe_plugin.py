"""Плагин pytest дочернего прогона разовых тестов (AC-17, AC-21, AC-22).

Подключается флагом `-p _probe_plugin` к pytest, запущенному в рабочей
копии кода; каталог планки — в `PYTHONPATH` дочернего процесса. Только
наблюдает и, по просьбе, закрепляет зерно стенда:

- `ARTEL_PROBE_OUT` — префикс пути файла итога; процесс пишет
  `<префикс>.<pid>.json` (у каждого процесса прогона свой файл);
- `ARTEL_PROBE_SEED` — литерал зерна: `random.randrange(1 << 32)` (так
  стенд `DocsSandbox.setUp` выбирает зерно) возвращает его, прочие вызовы
  `random.randrange` идут в настоящую функцию.

Итог процесса: исходы узлов (`outcomes`), возвраты каждого исполнения
настоящей `orchestrator.manual_check.approve_refuses` (`calls` — `repr`
значения; профилировщик узнаёт функцию по коду и имени модуля, поэтому
подмена атрибута модуля её исполнения не изображает) и аргументы
`plank_text(tests, manual)`, вызванной из `test_ac2_…` стенда закрытия
(`plank`).
"""
import json
import os
import random
import sys
import threading

_AC2 = "test_ac2_closing_retro_carries_outcome_cost_and_counters"
_CALLS: list = []
_PLANK: list = []
_OUTCOMES: dict = {}


def _profile(frame, event, arg):
    code = frame.f_code
    if code.co_name == "approve_refuses":
        if (event == "return"
                and frame.f_globals.get("__name__") == "orchestrator.manual_check"):
            _CALLS.append(repr(arg))
    elif code.co_name == "plank_text" and event == "call":
        caller = frame.f_back
        if caller is not None and caller.f_code.co_name == _AC2:
            _PLANK.append([frame.f_locals.get("tests"),
                           frame.f_locals.get("manual")])


sys.setprofile(_profile)
threading.setprofile(_profile)

_SEED = os.environ.get("ARTEL_PROBE_SEED")
if _SEED:
    _real_randrange = random.randrange

    def _randrange(*args, **kwargs):
        if args == (1 << 32,) and not kwargs:
            return int(_SEED)
        return _real_randrange(*args, **kwargs)

    random.randrange = _randrange


def pytest_runtest_logreport(report):
    previous = _OUTCOMES.get(report.nodeid)
    if report.failed:
        _OUTCOMES[report.nodeid] = "failed"
    elif report.skipped and previous != "failed":
        _OUTCOMES[report.nodeid] = "skipped"
    elif report.when == "call" and previous is None:
        _OUTCOMES[report.nodeid] = "passed"


def pytest_unconfigure(config):
    out = os.environ.get("ARTEL_PROBE_OUT")
    if not out:
        return
    with open(f"{out}.{os.getpid()}.json", "w", encoding="utf-8") as fh:
        json.dump({"outcomes": _OUTCOMES, "calls": _CALLS, "plank": _PLANK}, fh,
                  ensure_ascii=False)
