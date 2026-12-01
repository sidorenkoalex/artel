"""Предел повторного `gh run watch` в `ci.trigger_rerun` на дробных часах и
повтор, кончившийся не временным отказом (ANSWER-1 задачи
01M8SJH8AJG16FE6ZX1Z9950NR, пп. 2-3).

`gh` подменён на уровне `ci.gh`, модуль `time` модуля `ci` — объектом с
`monotonic` и `sleep` на подделанных часах: без сети и без настоящих пауз.
"""
from typing import NamedTuple
from unittest import mock

import pytest

from orchestrator import ci, config

pytestmark = pytest.mark.size("small")


class Answer(NamedTuple):
    args: list
    returncode: int
    stdout: str
    stderr: str


class FakeTime:
    """Дробные часы: `sleep` двигает `monotonic` на свою длительность."""

    def __init__(self, start: float):
        self.now = start
        self.sleeps: list = []

    def monotonic(self):
        return self.now

    def sleep(self, seconds):
        self.sleeps.append(seconds)
        self.now += seconds


def rerun(watch_answers: list, first_watch_takes: float):
    """`ci.trigger_rerun` с заданным `run_id`; первый `watch` двигает часы
    на `first_watch_takes`, ответы `watch` — по списку."""
    clock = FakeTime(100.25)
    watches: list = []

    def fake_gh(*args, timeout=None, repo=None):
        if len(watches) > 50:
            raise RuntimeError("подделка gh: цикл без конца")
        if args[:2] != ("run", "watch"):
            return Answer(list(args), 0, "", "")
        watches.append(timeout)
        if len(watches) == 1:
            clock.now += first_watch_takes
        code, err = watch_answers[min(len(watches), len(watch_answers)) - 1]
        return Answer(list(args), code, "", err)

    with mock.patch.object(ci, "gh", fake_gh), \
            mock.patch.object(ci, "time", clock):
        note = ci.trigger_rerun("task/t001-x", "4242")
    return note, watches


def test_retry_limit_is_whole_seconds_rounded_down():
    """Дробный остаток потолка: предел повторного `watch` — целое, вниз.

    Первый `watch` длится 12.7 с, пауза — `CI_RERUN_WATCH_RETRY_PAUSE_SEC`;
    предел второго — `int(потолок - 12.7 - пауза)`, целого типа.

    Ловит мутацию: остаток передаётся дробным (`1172.3` вместо `1172`) или
    округляется вверх — предел второго `watch` не равен целому вниз.
    """
    pause = config.CI_RERUN_WATCH_RETRY_PAUSE_SEC
    note, watches = rerun([(1, "HTTP 502"), (0, "")], 12.7)
    expected = int(config.CI_RERUN_WAIT_SEC - 12.7 - pause)
    assert watches == [config.CI_RERUN_WAIT_SEC, expected]
    assert type(watches[1]) is int
    assert "повторов ожидания: 1" in note


def test_remainder_below_one_second_ends_with_ceiling_expiry():
    """Остаток потолка меньше секунды: повтор не запускается, потолок истёк.

    Первый `watch` занимает потолок без паузы и половины секунды.

    Ловит мутацию: условие остатка `<= 0` вместо `< 1` — второй `watch`
    запускается с пределом 0.5 с, и итог не говорит об истёкшем потолке.
    """
    pause = config.CI_RERUN_WATCH_RETRY_PAUSE_SEC
    note, watches = rerun([(1, "HTTP 502")],
                          config.CI_RERUN_WAIT_SEC - pause - 0.5)
    assert watches == [config.CI_RERUN_WAIT_SEC]
    assert (f"потолок ожидания {config.CI_RERUN_WAIT_SEC} с истёк, "
            f"повторов ожидания: 0") in note
    assert ci.rerun_started(note)


def test_retry_then_permanent_failure_names_retries_and_last_failure():
    """502, затем «HTTP 404: Not Found»: два `watch`, повтор и текст 404.

    Ловит мутацию: не временный отказ после повтора теряет число повторов
    (итог без «повторов ожидания: 1») или текст последнего отказа (итог
    несёт только 502), либо 404 повторяется как временный (третий `watch`).
    """
    note, watches = rerun([(1, "HTTP 502"), (1, "HTTP 404: Not Found")], 3)
    assert len(watches) == 2
    assert "повторов ожидания: 1" in note
    assert "HTTP 404: Not Found" in note
    assert ci.rerun_started(note)
