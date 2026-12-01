"""Повтор ожидания `gh run watch` в `ci.trigger_rerun` на временном ответе GitHub.

Группа: долгоживущий
Красен до реализации: функции `ci.gh_failure_is_transient` и настройки `config.CI_RERUN_WATCH_RETRY_PAUSE_SEC` нет (AttributeError), а `ci.trigger_rerun` зовёт `gh run watch` ровно один раз и возвращает stderr без слов о повторах и о потолке.

Правило классификации — чистая функция, проверяется перебором литералов и
случайными кодами. Узел повтора — `ci.trigger_rerun` с заданным `run_id`
и `repo` по умолчанию: `gh` подменён на уровне `ci.gh`, модуль `time`
модуля `ci` подменён целиком объектом с `monotonic` и `sleep` на
подделанных часах — без сети и без настоящих пауз. Случайные величины
(id прогона, старт часов, шаг часов на вызов `gh`) порождаются модулем
`random`; зерно печатается и входит в текст провала.

Провалидировано временным стабом реализации (функция правила, настройка
паузы, цикл повтора в `ci.trigger_rerun`; удалён, не закоммичен): все
методы зелёные; мутация «повторный `watch` с полным потолком» красит
AC-2 и AC-4.
"""
import random
from typing import NamedTuple
from unittest import mock

import pytest

from orchestrator import ci, config

pytestmark = pytest.mark.size("small")

# Строка 502 из AC-1 — с хостом 127.0.0.1 вместо api.github.com: в tests/
# сетевые адреса только локальные (инвариант 35); путь с номером прогона,
# ради которого строка взята (число без слова HTTP — не код), сохранён.
TRANSIENT = [
    "failed to get jobs: HTTP 502: Server Error "
    "(https://127.0.0.1/repos/o/r/actions/runs/46660024872/jobs"
    "?per_page=100)",
    "HTTP 503",
    "gh: API rate limit exceeded (HTTP 429)",
    "read tcp 10.0.0.1:5000: connection reset by peer",
    "dial tcp: lookup api.github.com: no such host",
    "i/o timeout",
    "dial tcp 140.82.112.6:443: connect: connection refused",
    "net/http: TLS handshake timeout",
    "unexpected EOF",
]

PERMANENT = [
    "HTTP 404: Not Found",
    "HTTP 403: Resource not accessible by integration",
    "HTTP 401: Bad credentials",
    "HTTP 422",
    "run 4250312 failed",
    "test_x:502: AssertionError",
    "exit code 503",
    "gh молчал дольше 1200 с",
    "",
]


class Answer(NamedTuple):
    """Ответ подделанного `gh` — поля `subprocess.CompletedProcess`."""
    args: list
    returncode: int
    stdout: str
    stderr: str


class FakeTime:
    """Подделанные часы: `monotonic` — текущее значение, `sleep` двигает его."""

    def __init__(self, start: int):
        self.now = start
        self.sleeps: list = []

    def monotonic(self):
        return self.now

    def sleep(self, seconds):
        self.sleeps.append(seconds)
        self.now += seconds


class FakeGh:
    """Подделка `ci.gh`: `gh run rerun` — код 0, ответы `gh run watch` —
    по сценарию `watch_answer(номер, timeout)`; каждый вызов двигает часы
    на `step` после записи момента начала; после 1000-го вызова — исключение.
    """

    def __init__(self, clock: FakeTime, step: int, watch_answer):
        self.clock = clock
        self.step = step
        self.watch_answer = watch_answer
        self.calls: list = []
        self.watches: list = []

    def __call__(self, *args, timeout=None, repo=None):
        if len(self.calls) >= 1000:
            raise RuntimeError("подделка gh: больше 1000 вызовов — цикл без конца")
        self.calls.append(args)
        start = self.clock.now
        self.clock.now += self.step
        if args[:2] == ("run", "watch"):
            self.watches.append({"args": args, "timeout": timeout,
                                 "start": start})
            code, out, err, extra = self.watch_answer(len(self.watches),
                                                      timeout)
            self.clock.now += extra
            return Answer(list(args), code, out, err)
        return Answer(list(args), 0, "", "")


def seeded() -> tuple:
    seed = random.randrange(1 << 30)
    print(f"зерно: {seed}")
    return seed, random.Random(seed)


def run_rerun(rng, step: int, watch_answer):
    """`ci.trigger_rerun` с заданным `run_id` под подделанными `gh` и часами."""
    run_id = str(rng.randrange(10 ** 9, 10 ** 11))
    clock = FakeTime(rng.randrange(1000, 10 ** 6))
    fake = FakeGh(clock, step, watch_answer)
    with mock.patch.object(ci, "gh", fake), \
            mock.patch.object(ci, "time", clock):
        note = ci.trigger_rerun("task/t001-x", run_id)
    return note, run_id, clock, fake


@pytest.mark.parametrize("text", TRANSIENT)
def test_ac1_transient_answers_are_recognised(text):
    """Ответ 5xx/429 после слова HTTP и обрыв сети — временный ответ.

    Каждая из шести фраз обрыва сети и коды 502/503/429 в живой форме
    stderr `gh` дают `True`.

    Ловит мутацию: из правила выпала одна из фраз обрыва сети (например,
    «unexpected EOF») или 429 считается постоянным — функция вернёт
    `False` на соответствующей строке.
    """
    assert ci.gh_failure_is_transient(text) is True, text


@pytest.mark.parametrize("text", PERMANENT)
def test_ac1_permanent_answers_are_not_transient(text):
    """4xx кроме 429, число без слова HTTP, «gh молчал» и пусто — не временный.

    Ловит мутацию: код ищется подстрокой или без слова `HTTP` — «:502»
    номера строки и «503» кода выхода дадут `True`; 4xx считаются
    временными — «HTTP 404» даст `True`.
    """
    assert ci.gh_failure_is_transient(text) is False, text


def test_ac1_random_codes_follow_the_http_word_rule():
    """Случайные коды: 5xx и 429 после HTTP — да, прочие 4xx и голые числа — нет.

    Ловит мутацию: диапазон временных кодов сужен до перечня (502/503/504)
    — случайный «HTTP 521» даст `False`; код берётся без слова `HTTP` —
    случайный «run 5xx… failed» даст `True`.
    """
    seed, rng = seeded()
    for _ in range(200):
        code5 = rng.randrange(500, 600)
        code4 = rng.choice([c for c in range(400, 500) if c != 429])
        bare = rng.randrange(500, 600)
        cases = [
            (f"HTTP {code5}: Server Error", True),
            (f"failed to get jobs: HTTP {code5}", True),
            ("(HTTP 429)", True),
            (f"HTTP {code4}: Client Error", False),
            (f"run {bare}{rng.randrange(10 ** 6)} failed", False),
            (f"exit code {bare}", False),
            (f"test_mod.py:{bare}: AssertionError", False),
        ]
        for text, expected in cases:
            assert ci.gh_failure_is_transient(text) is expected, \
                f"зерно {seed}: {text!r} -> ожидалось {expected}"


def test_ac2_transient_watch_failure_is_retried_with_the_remaining_ceiling():
    """Первое ожидание — HTTP 502, второе — код 0: один повтор того же прогона.

    Часы двигает каждый вызов `gh` на случайный шаг и пауза на свою
    длительность. Проверяются: два `watch` одного id, одна пауза
    `CI_RERUN_WATCH_RETRY_PAUSE_SEC`, предел первого — полный потолок,
    второго — остаток потолка на подделанных часах; итог — повтор
    запущен, «повторов ожидания: 1» и «HTTP 502».

    Ловит мутацию: ожидание не повторяется (один `watch`); повтор идёт
    по другому прогону; повторное ожидание есть только на пути поиска по
    sha (здесь `run_id` задан — один `watch`); повторный `watch` идёт с
    `timeout=config.GH_TIMEOUT_SEC` или полным потолком (не равен
    остатку); итог без числа повторов.
    """
    seed, rng = seeded()
    step = rng.randrange(1, 120)

    def answer(n, timeout):
        if n == 1:
            return 1, "", "HTTP 502", 0
        return 0, "", "", 0

    note, run_id, clock, fake = run_rerun(rng, step, answer)
    where = f"зерно {seed}"
    assert [w["args"][:3] for w in fake.watches] == \
        [("run", "watch", run_id)] * 2, where
    assert clock.sleeps == [config.CI_RERUN_WATCH_RETRY_PAUSE_SEC], where
    first, second = fake.watches
    assert first["timeout"] == config.CI_RERUN_WAIT_SEC, where
    elapsed = second["start"] - first["start"]
    assert second["timeout"] == config.CI_RERUN_WAIT_SEC - elapsed, where
    assert ci.rerun_started(note), f"{where}: {note}"
    assert "повторов ожидания: 1" in note, f"{where}: {note}"
    assert "HTTP 502" in note, f"{where}: {note}"


LONG_RUN_TEXT = "".join(
    f"X build / python ({i}) failed in {i}m{i}s\n  Process completed "
    f"with exit code 1.\n" for i in range(1, 12))


@pytest.mark.parametrize("stdout, stderr", [
    ("", "HTTP 404: Not Found"),
    ("ANNOTATIONS\nX dial tcp 140.82.112.6:443: connect: connection "
     "refused\nX failed to get jobs: HTTP 503\n" + LONG_RUN_TEXT, ""),
    ("", LONG_RUN_TEXT),
])
def test_ac3_permanent_watch_failure_keeps_the_previous_text(stdout, stderr):
    """Не временный отказ ожидания: один `watch`, без паузы, прежний текст итога.

    Три случая: stderr «HTTP 404»; пустой stderr при стандартном выводе
    упавшего прогона с аннотациями «connection refused» и «HTTP 503»;
    stderr — длинный текст упавшего прогона без кода HTTP. Итог равен
    «ре-ран прогона <id> запущен, ожидание завершения: <первые 200 знаков
    stderr, при пустом — стандартного вывода>».

    Ловит мутацию: повторяется любая ошибка ожидания (второй `watch`,
    пауза); классифицируется стандартный вывод (аннотация «HTTP 503»
    даёт повтор); итог потерял текст stderr или получил слова о повторах
    (итог не равен прежнему тексту).
    """
    seed, rng = seeded()

    def answer(n, timeout):
        return 1, stdout, stderr, 0

    note, run_id, clock, fake = run_rerun(rng, rng.randrange(1, 120), answer)
    where = f"зерно {seed}"
    assert len(fake.watches) == 1, where
    assert clock.sleeps == [], where
    detail = (stderr or stdout).strip()[:200]
    assert note == (f"ре-ран прогона {run_id} запущен, ожидание завершения: "
                    f"{detail}"), where
    assert "повторов ожидания" not in note, where


def test_ac4_ceiling_expires_on_endless_transient_answers():
    """Ожидание всегда HTTP 502: повторы до потолка, каждый предел — остаток.

    `sleep` двигает часы на свою длительность, каждый вызов `gh` — на
    случайный фиксированный шаг, подделка `gh` бросает исключение после
    1000-го вызова. Предел каждого `watch` равен остатку потолка в момент
    его начала, ни одно ожидание не выходит за границу «начало первого +
    потолок» и не начинается после неё; итог — «потолок ожидания <N> с
    истёк, повторов ожидания: <число watch − 1>», «HTTP 502», повтор
    запущен.

    Ловит мутацию: потолок отсчитывается заново на каждом повторе
    (предел не равен остатку или исключение подделки); цикл без конца
    (исключение подделки); повторный `watch` с `GH_TIMEOUT_SEC` или
    полным потолком; отсчёт по `time.time` вместо `ci.time.monotonic`
    (часы не двигают потолок — исключение подделки); итог без слов об
    истёкшем потолке или без числа повторов; «не запущен» в итоге.
    """
    seed, rng = seeded()
    step = rng.randrange(20, 200)

    def answer(n, timeout):
        return 1, "", "HTTP 502", 0

    note, run_id, clock, fake = run_rerun(rng, step, answer)
    where = f"зерно {seed}, шаг {step}"
    assert len(fake.watches) >= 2, where
    start0 = fake.watches[0]["start"]
    boundary = start0 + config.CI_RERUN_WAIT_SEC
    for i, w in enumerate(fake.watches):
        assert w["args"][:3] == ("run", "watch", run_id), where
        expected = config.CI_RERUN_WAIT_SEC - (w["start"] - start0)
        assert w["timeout"] == expected, f"{where}: watch №{i + 1}"
        assert w["start"] + w["timeout"] <= boundary, f"{where}: watch №{i + 1}"
        assert w["start"] <= boundary, f"{where}: watch №{i + 1}"
    retries = len(fake.watches) - 1
    assert (f"потолок ожидания {config.CI_RERUN_WAIT_SEC} с истёк, "
            f"повторов ожидания: {retries}") in note, f"{where}: {note}"
    assert "HTTP 502" in note, f"{where}: {note}"
    assert ci.rerun_started(note), f"{where}: {note}"


def test_ac4_last_watch_ending_by_its_own_remaining_limit_is_ceiling_expiry():
    """Второй `watch` кончился по своему пределу-остатку: итог — истёкший потолок.

    Первое ожидание — HTTP 502, второе отвечает «gh молчал дольше
    <timeout> с» и двигает часы на свой `timeout`. Ждётся ровно два
    `watch`, итог «потолок ожидания <N> с истёк, повторов ожидания: 1»
    с «gh молчал дольше», повтор запущен.

    Ловит мутацию: предел-остаток последнего `watch` даёт прежний текст
    «ожидание завершения: gh молчал…» без слов об истёкшем потолке; после
    исчерпанного остатка идёт третий `watch`.
    """
    seed, rng = seeded()
    step = rng.randrange(1, 120)

    def answer(n, timeout):
        if n == 1:
            return 1, "", "HTTP 502", 0
        return 1, "", f"gh молчал дольше {timeout} с", timeout

    note, run_id, clock, fake = run_rerun(rng, step, answer)
    where = f"зерно {seed}"
    assert len(fake.watches) == 2, where
    assert (f"потолок ожидания {config.CI_RERUN_WAIT_SEC} с истёк, "
            f"повторов ожидания: 1") in note, f"{where}: {note}"
    assert "gh молчал дольше" in note, f"{where}: {note}"
    assert ci.rerun_started(note), f"{where}: {note}"
