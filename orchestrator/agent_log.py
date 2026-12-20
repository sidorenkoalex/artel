"""Наблюдаемость шага: файлы логов прогонов и перекачка вывода агента.

Формат вывода исполнителя знает провайдер роли шага
(`orchestrator/providers/`, SPEC 01M31ZHSA6HMH40C2JTDPQJQNZ): здесь —
только то, что делают с уже разобранным событием общего вида (лог,
консоль, метрика трения).
"""
import platform
import re
import subprocess
import sys
import threading
from pathlib import Path

from . import config, providers, spend

# «Единицы секунд» (SPEC T101, требование 2) — тот же порядок, что уже
# использует `orchestrator/doctor.py::cli_version` (10с) для того же
# внешнего вызова claude CLI; здесь короче, поскольку и git, и claude
# снимаются на каждом журнальном событии до первого попадания в кэш —
# два подвисших вызова подряд не должны заметно задерживать сам шаг.
ENV_FINGERPRINT_TIMEOUT_SEC = 5

# Последнее поле записи об окружении: чьё это окружение (SPEC
# 01M3H3K73XBMJMD0EPXZX6HYY9, требование 4). Запись снимается в окружении
# ПУЛЬТА — версия запущенного интерпретатора и версии `git`/`claude`,
# найденных по PATH Оператора, — а читалась Оператором как «вот что видит
# шаг»: 27.09 она печатала `python=3.13.12`, пока команды шага роли на
# Codex видели системный 3.9. PATH роли этой записи взять негде (она
# кэшируется на процесс и не знает ни роли, ни задачи, а `role_env()`
# вправе отказать `OSError`), поэтому выполняется вторая ветвь
# требования — явная пометка предмета.
#
# Поле стоит В КОНЦЕ, а не в начале и не внутри python-части: первое поле
# записи читают залоченная планка 01M1SHK3MD4ZF9NYXSCT67J8AP
# (`python=<версия> (<путь>)` шаблоном ровно из двух частей) и
# `tests/test_agent_log.py`.
ENV_FINGERPRINT_SUBJECT = "окружение пульта (оркестратора), не команд шага"

_environment_fingerprint_cache: str | None = None
_cli_version_cache: dict[tuple[str, tuple[str, ...]], str] = {}
_pult_fingerprint_cache: str | None = None
CLI_VERSION_UNAVAILABLE = "недоступно: версия CLI"
_CLI_VERSION_PATTERNS = {
    "codex": re.compile(r"codex-cli ([0-9]+\.[0-9]+\.[0-9]+)"),
    "claude": re.compile(r"([0-9]+\.[0-9]+\.[0-9]+) \(Claude Code\)"),
}


def cli_version_label(returncode: int | None, stdout: str,
                      error: str | None) -> str:
    """Только полный успешный ответ CLI; диагностика не попадает в журнал."""
    if error is None and returncode == 0:
        for pattern in _CLI_VERSION_PATTERNS.values():
            match = pattern.fullmatch(stdout.strip())
            if match is not None:
                return match.group(1)
    return CLI_VERSION_UNAVAILABLE


def _own_cli_version(tool_name: str, returncode: int | None,
                     stdout: str, error: str | None = None) -> str:
    pattern = _CLI_VERSION_PATTERNS.get(tool_name)
    if pattern is None or pattern.fullmatch(stdout.strip()) is None:
        return CLI_VERSION_UNAVAILABLE
    return cli_version_label(returncode, stdout, error)


def provider_cli_version(provider_name: str) -> str:
    """Версия собственного инструмента; неудачный опрос также кэшируется."""
    try:
        tool = providers.get(provider_name).cli_tool()
    except (providers.UnknownProviderError, OSError):
        return CLI_VERSION_UNAVAILABLE
    key = (tool.name, tuple(tool.command))
    if key not in _cli_version_cache:
        try:
            result = subprocess.run(list(tool.command), capture_output=True,
                                    text=True,
                                    timeout=ENV_FINGERPRINT_TIMEOUT_SEC)
        except (OSError, subprocess.TimeoutExpired, UnicodeError):
            label = CLI_VERSION_UNAVAILABLE
        else:
            label = _own_cli_version(tool.name, result.returncode,
                                     result.stdout or "")
        _cli_version_cache[key] = label
    return _cli_version_cache[key]


def _tool_version_text(cmd: list) -> str:
    """Сырой вывод `<бинарь> --version`; "недоступно: <причина>" — бинарь
    не найден, вывод не декодируется, вызов подвис или вернул ненулевой код (SPEC T101,
    требование 2). Ошибка ЭТОГО поля не мешает снятию остальных."""
    try:
        res = subprocess.run(cmd, capture_output=True, text=True,
                             timeout=ENV_FINGERPRINT_TIMEOUT_SEC)
    except (OSError, subprocess.TimeoutExpired, UnicodeError) as exc:
        if cmd == ["claude", "--version"]:
            _cli_version_cache[("claude", tuple(cmd))] = CLI_VERSION_UNAVAILABLE
        if isinstance(exc, UnicodeError):
            return "недоступно: некорректная кодировка"
        return f"недоступно: {exc}"
    if cmd == ["claude", "--version"]:
        # Legacy-ответ годится для нового журнала только по stdout и rc,
        # до старого fallback на stderr и до форматирования диагностики.
        _cli_version_cache[("claude", tuple(cmd))] = _own_cli_version(
            "claude", res.returncode, res.stdout or "")
    if res.returncode != 0:
        return f"недоступно: rc={res.returncode}"
    text = (res.stdout or res.stderr or "").strip()
    return text if text else "недоступно: пустой вывод"


def environment_fingerprint() -> str:
    """Fingerprint окружения ПУЛЬТА: интерпретатор Python, версии git и
    claude CLI (SPEC T101, требование 1) — как часть значения поля
    `detail` существующих журнальных событий (требование 4-5), без
    новых таблиц/колонок.

    Чьё это окружение, запись говорит сама последним полем
    (`ENV_FINGERPRINT_SUBJECT`, SPEC 01M3H3K73XBMJMD0EPXZX6HYY9,
    требование 4): окружение команд ВНУТРИ шага собирает
    `runner.role_env` и оно может отличаться — ровно на этом различии
    выросла задача о паритете шага Codex.

    Кэшируется на процесс оркестратора (требование 3, AC-6): второе и
    последующие обращения в рамках одного и того же запуска CLI отдают
    уже собранное значение без повторных subprocess-вызовов git/claude.
    Сбой снятия отдельного поля не бросает исключение наружу (требование
    2) — вызывающий код (`runner.py`, `fsm_advance.py`) никогда не видит
    здесь ничего, кроме готовой строки.
    """
    global _environment_fingerprint_cache
    if _environment_fingerprint_cache is not None:
        return _environment_fingerprint_cache
    python_part = f"python={platform.python_version()} ({sys.executable})"
    git_part = f"git={_tool_version_text(['git', '--version'])}"
    claude_part = f"claude={_tool_version_text(['claude', '--version'])}"
    _environment_fingerprint_cache = (f"{python_part}, {git_part}, "
                                      f"{claude_part}, "
                                      f"{ENV_FINGERPRINT_SUBJECT}")
    return _environment_fingerprint_cache


def executor_fingerprint(provider_name: str) -> tuple[str, str]:
    """Окружение пульта и безопасная версия выбранного исполнителя.

    Обычный Claude сохраняет нулеаргументную границу legacy-сборщика,
    включая её подмены. При подмене без данных опроса версия недоступна:
    дополнительный внешний вызов нарушил бы изоляцию этого контракта.
    """
    global _pult_fingerprint_cache
    tool = providers.get(provider_name).cli_tool()
    key = (tool.name, tuple(tool.command))
    if key == ("claude", ("claude", "--version")):
        fingerprint = environment_fingerprint()
        # Сырой legacy-ответ Claude остаётся в старом API, а в журнал
        # исполнителя идёт только нормализованная версия собственного CLI.
        pult, separator, _ = fingerprint.partition(", claude=")
        if separator:
            fingerprint = f"{pult}, {ENV_FINGERPRINT_SUBJECT}"
        return fingerprint, _cli_version_cache.get(key, CLI_VERSION_UNAVAILABLE)
    if _pult_fingerprint_cache is None:
        _pult_fingerprint_cache = (
            f"python={platform.python_version()} ({sys.executable}), "
            f"git={_tool_version_text(['git', '--version'])}, "
            f"{ENV_FINGERPRINT_SUBJECT}")
    return _pult_fingerprint_cache, provider_cli_version(provider_name)


def new_agent_log(task_id: str, role: str) -> Path:
    """Путь лога следующего прогона роли: <task>-<role>-<N>.log, N с 1.

    N берётся из имён уже лежащих файлов — прогоны не перезатирают друг
    друга. Файл создаётся сразу, чтобы `tail -f` можно было запустить,
    не дожидаясь первой строки агента.
    """
    config.LOGS.mkdir(parents=True, exist_ok=True)
    prefix = f"{task_id}-{role}-"
    used = [
        int(p.stem[len(prefix):])
        for p in config.LOGS.glob(f"{prefix}*.log")
        if p.stem[len(prefix):].isdigit()
    ]
    path = config.LOGS / f"{prefix}{max(used, default=0) + 1}.log"
    path.touch()
    return path


def last_agent_log(task_id: str, role: str) -> str:
    """Лог последнего прогона роли строкой; '—', если прогонов не было.

    Нужен циклу `auto`: `cmd_run` путь наружу не отдаёт, а сводка шага без
    ссылки на лог бесполезна. «Последний» — с наибольшим номером, который
    выдал `new_agent_log`, а не с самым свежим mtime: гранулярность времени
    на ФС путала бы соседние попытки одного шага.
    """
    prefix = f"{task_id}-{role}-"
    numbered = [(int(p.stem[len(prefix):]), p)
                for p in config.LOGS.glob(f"{prefix}*.log")
                if p.stem[len(prefix):].isdigit()]
    return str(max(numbered)[1]) if numbered else "—"


def log_tail(path: Path) -> str:
    """Последние строки лога прогона — в них причина падения (401, трейсбек).

    Ограничение и по строкам, и по символам: строка трейсбека бывает
    длиной в экран, а хвост читают глазами в журнале.
    """
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError as exc:
        return f"лог не прочитан: {exc}"
    tail = "\n".join(text.splitlines()[-config.LOG_TAIL_LINES:]).strip()
    return tail[-config.LOG_TAIL_CHARS:] if tail else "лог пуст"


def render_agent_line(raw_line: str, provider=None) -> str:
    """Строка вывода исполнителя → читаемая строка Оператору.

    Формат строки знает ПРОВАЙДЕР (SPEC 01M31ZHSA6HMH40C2JTDPQJQNZ,
    требования 1-3): здесь остаётся только «что из события показать» —
    готовое поле `log_text`. Из потока событий Оператору нужны два: что
    агент сказал и что он делает инструментом, — по ним видно, работает
    шаг или встал; служебные события отбрасываются, а строка, не
    разобравшаяся в событие (stderr агента, трейсбек CLI), проходит как
    есть — молча не глотаем ничего.

    `provider=None` — провайдер по умолчанию (`providers.or_default`):
    так функцию зовут прямые вызовы вне шага и тесты; шаг передаёт
    провайдера своей роли.
    """
    return providers.or_default(provider).parse_output_line(raw_line).log_text


def tee_lines(stream, log, sink=None, provider=None) -> None:
    """Строки процесса — в консоль и, если он открыт, в лог. По одной, сразу.

    `sink` получает РАЗОБРАННОЕ событие до отрисовки: служебные события
    (в них стоимость шага) до консоли и лога не доходят. Разбор строки
    делается здесь ровно один раз и отдаётся дальше: до переезда к
    провайдеру одну и ту же строку разбирали независимо `render_agent_
    line` и три функции внутри `sink`, и разойтись они могли молча.
    """
    provider = providers.or_default(provider)
    write_error = None
    for raw_line in stream:
        event = provider.parse_output_line(raw_line)
        if sink is not None:
            sink(event)
        if not event.log_text:
            continue
        sys.stdout.write(event.log_text)
        sys.stdout.flush()
        if log is not None:
            try:
                log.write(event.log_text)
            except OSError as exc:
                # Отказ файла не должен запереть агента на полном пайпе
                # или лишить учёт поздних событий usage и итога.
                write_error = exc
                log = None
    if write_error is not None:
        raise write_error


def stream_to_log(stream, log_path: Path, sink=None, provider=None) -> None:
    """Качает вывод процесса в консоль и в лог-файл.

    Построчная буферизация обязательна: с ней Оператор видит работу шага
    через `tail -f` по ходу, а не одним куском после завершения агента.
    """
    try:
        log = open(log_path, "a", encoding="utf-8", buffering=1)
    except OSError:
        # Пайп дочитываем даже без лога: перестать читать — значит подвесить
        # агента на записи в переполненный пайп. О сбое узнает cmd_run.
        # Стоимость собираем и здесь: деньги потрачены независимо от лога.
        tee_lines(stream, None, sink, provider)
        raise
    try:
        tee_lines(stream, log, sink, provider)
    except BaseException:
        # Закрытие обязано состояться, но его OSError не заменяет
        # причину сбоя перекачки (включая отложенный отказ записи).
        try:
            log.close()
        except OSError:
            pass
        raise
    else:
        log.close()


# ------------------------------------------ метрика «трение» шага (T095)
#
# Доля непродуктивных вызовов инструментов шага — детерминированный
# разбор того же формата `--output-format stream-json`, что и
# `render_agent_line` выше, но по ЗАВЕРШЁННОМУ логу целиком (не по
# потоку построчно), поскольку сигналы требуют видеть вызов и его
# результат вместе (tasks/T095/SPEC.md).

# Размер результата инструмента, начиная с которого повторное появление
# того же текста считается «перечитыванием большого куска» (ТЗ, сигнал
# 3) — эвристика формы сигнала, не порог алерта/гейта (пороги и алерты
# по самой метрике трения SPEC запрещает, «Не входит»).
LARGE_TOOL_RESULT_CHARS = 20_000

# Действие журнала `steps` (`store.journal`), которым `orchestrator/
# runner.py` (точка завершения шага, вариант 4б SPEC требования 4-5)
# записывает трение шага сразу по его завершении — общее имя между
# «пишет» (runner.py) и «агрегирует» (report.py), чтобы строка не
# разъехалась по двум независимым копиям.
FRICTION_JOURNAL_ACTION = "agent run friction"

# Итоговая строка прогона pytest в результате инструмента шага (SPEC
# 01M446X1B7FB8JDMYFP5APWTVE, требование 1) — действие журнала, которым
# её пишет `OutputPump`, и которое читает дозор (`watch.py`, класс
# `pytest`). Префикс не «agent run»: класс `steps` и потребители журнала,
# сверяющие «agent run …», этой записи не видят.
PYTEST_RUN_ACTION = "прогон pytest"

# Итоговая строка pytest: счётчики «<число> <исход>» через запятую и
# длительность «in X.XXs» — так её печатает pytest и в обрамлении «=», и
# голой строкой (`-q`). Одного слова «passed» мало: листинг или код со
# словом «passed» итоговой строкой не являются. Счётчик может нести
# квалификатор перед исходом («99 subtests passed» — так pytest печатает
# прогон `tests/` с `subTest`), а прогон без собранных тестов — «no tests
# ran in X.XXs».
_PYTEST_OUTCOMES = (r"(?:failed|passed|skipped|deselected|xfailed|xpassed"
                    r"|warnings?|errors?|rerun)")
_PYTEST_COUNT = rf"\d+ (?:subtests )?{_PYTEST_OUTCOMES}"
_PYTEST_SUMMARY_RE = re.compile(
    rf"^=*\s*((?:(?:{_PYTEST_COUNT}, )*{_PYTEST_COUNT}|no tests ran)"
    rf" in \d+(?:\.\d+)?s\b[^=]*?)\s*=*$")
_ANSI_ESCAPE_RE = re.compile(r"\x1b\[[0-9;]*m")


def pytest_summaries(text: str) -> list:
    """Итоговые строки прогонов pytest в тексте результата инструмента,
    без обрамляющих «=», в порядке появления: pytest печатает итоговую
    строку одну на прогон, поэтому строка списка — это прогон."""
    found = []
    for line in _ANSI_ESCAPE_RE.sub("", text).splitlines():
        match = _PYTEST_SUMMARY_RE.match(line.strip())
        if match:
            found.append(match.group(1).strip())
    return found


# Итоговый блок прогона Vitest в результате инструмента шага (SPEC
# 01M5ENWTDD8NP9SMPFX3JN08J9, требование 2): записывается тем же насосом, что
# строка pytest, и читается дозором и отчётом в паре с `PYTEST_RUN_ACTION`.
VITEST_RUN_ACTION = "прогон vitest"

# Блок Vitest: строка «Test Files», сразу за ней «Tests», и в пределах
# следующих четырёх строк «Duration». Одной строки «Tests» мало: в листинге
# кода она без «Test Files» перед ней итогом не является.
# «expected fail» — счётчик `it.fails` с упавшим телом в Vitest 4.
_VITEST_COUNTS = (r"(?:\d+ (?:failed|passed|skipped|todo|expected fail)"
                  r"(?: \| \d+ (?:failed|passed|skipped|todo|expected fail))*"
                  r"|no tests)")
_VITEST_FILES_RE = re.compile(rf"^Test Files  {_VITEST_COUNTS} \(\d+\)$")
_VITEST_TESTS_RE = re.compile(rf"^Tests  ({_VITEST_COUNTS} \(\d+\))$")
_VITEST_DURATION_RE = re.compile(r"^Duration  (\d+(?:\.\d+)?)(ms|s)(?: .*)?$")
_VITEST_DURATION_WINDOW = 4


def vitest_summaries(text: str) -> list:
    """Детали итоговых блоков Vitest в тексте результата инструмента —
    «<сч Tests> (<n>) in <секунды>s», секунды с двумя знаками, — в порядке
    появления: блок печатается один на прогон."""
    lines = [line.strip()
             for line in _ANSI_ESCAPE_RE.sub("", text).splitlines()]
    found = []
    for index in range(len(lines) - 1):
        if not _VITEST_FILES_RE.match(lines[index]):
            continue
        tests = _VITEST_TESTS_RE.match(lines[index + 1])
        if tests is None:
            continue
        window = lines[index + 2:index + 2 + _VITEST_DURATION_WINDOW]
        for line in window:
            duration = _VITEST_DURATION_RE.match(line)
            if duration is not None:
                value = float(duration.group(1))
                if duration.group(2) == "ms":
                    value /= 1000
                found.append(f"{tests.group(1)} in {value:.2f}s")
                break
    return found


def _tool_use_calls(events: list) -> list:
    """Вызовы инструментов (`providers.ToolCall`) из событий общего вида,
    в порядке появления. Сам разбор блоков — у провайдера."""
    return [call for event in events for call in event.tool_calls]


def _tool_results(events: list) -> dict:
    """`id вызова -> (текст результата, is_error)` из событий общего вида.

    Отдельным полем события, а не в `log_text`: лог намеренно гасит
    результаты инструментов («простыня вывода» Оператору не нужна), а
    этому разбору содержимое результата как раз и нужно."""
    return {result.call_id: (result.text, result.is_error)
            for event in events for result in event.tool_results}


def _friction_from_events(events: list) -> float:
    """Доля непродуктивных вызовов инструментов среди событий потока —
    тело метрики (tasks/T095/SPEC.md, AC-1), общее между постфактум-
    разбором файла (`step_friction`) и накоплением вживую (`OutputPump`,
    вариант 4б): 0.0 значит ни одного из сигналов ТЗ, 1.0 значит каждый
    вызов инструмента шага был отмечен хотя бы одним из них.

    Три сигнала, все — по вызовам инструментов, в порядке появления в
    потоке; один вызов не считается дважды, даже если под него подходит
    больше одного сигнала (множество id, не сумма счётчиков):
    - повторное чтение `Read` уже встречавшегося в этом шаге файла;
    - вызов, чей результат несёт ошибку, и следующий за ним вызов с тем
      же именем инструмента и тем же ключевым аргументом (ретрай);
    - результат размером от `LARGE_TOOL_RESULT_CHARS` символов, текст
      которого дословно уже встречался среди более ранних результатов
      этого шага (независимо от инструмента/файла, в отличие от первого
      сигнала).

    Знаменатель — число вызовов инструментов шага, не токены usage: SPEC
    AC-1 сама допускает единицу «токенов/событий», а usage-поля есть не
    у каждого события потока (T040 — обрыв, таймаут). Шаг без единого
    вызова инструмента — 0.0, делить нечего.
    """
    calls = _tool_use_calls(events)
    if not calls:
        return 0.0
    results = _tool_results(events)

    unproductive = set()
    seen_read_files = set()
    seen_large_results = set()
    pending_retry = None  # (name, key) непосредственно предыдущего вызова с ошибкой

    for call in calls:
        call_id, name, key = call.id, call.name, call.argument
        result_text, is_error = results.get(call_id, ("", False))
        signalled = False

        if name == "Read" and key:
            if key in seen_read_files:
                signalled = True
            seen_read_files.add(key)

        if is_error:
            signalled = True
        elif pending_retry == (name, key):
            signalled = True

        if len(result_text) >= LARGE_TOOL_RESULT_CHARS:
            if result_text in seen_large_results:
                signalled = True
            seen_large_results.add(result_text)

        if signalled:
            unproductive.add(call_id)
        pending_retry = (name, key) if is_error else None

    return len(unproductive) / len(calls)


def step_friction(log_path: Path, provider=None) -> float:
    """Доля непродуктивных вызовов инструментов шага, по ЗАВЕРШЁННОМУ
    файлу лога целиком — постфактум-разбор (tasks/T095/SPEC.md, AC-1),
    см. `_friction_from_events` для самих сигналов.

    ВНИМАНИЕ (ответ Оператора 01.09.2026, `tasks/T095/ANSWER-1.md`):
    персистентный `.artel/logs/<id>-<role>-N.log`, как его реально
    пишет `tee_lines`/`stream_to_log`, несёт РЕНДЕР-транскрипт
    (`render_agent_line`), а не сырой `--output-format stream-json` —
    сигналов ТЗ в нём нет (0.0 на каждом из 36 проверенных живых логов).
    Эта функция остаётся верной для файла, который ДЕЙСТВИТЕЛЬНО несёт
    сырой JSON построчно (так фикстуры приёмочных тестов и юнит-тестов
    этого модуля), но production-агрегация (`report.py`) больше НЕ
    вызывает её на реальных логах шагов — трение реальных шагов
    накапливается вживую в `OutputPump.friction`, пока сырые события ещё
    доступны, и журналируется `orchestrator/runner.py` при завершении
    шага (`FRICTION_JOURNAL_ACTION`). `step_friction` остаётся публичной
    ради этого же алгоритма над произвольным raw-JSON логом (тесты,
    ручной разбор) — интерфейс зафиксирован приёмочными тестами
    `tasks/T095/acceptance_tests/`.
    """
    provider = providers.or_default(provider)
    text = log_path.read_text(encoding="utf-8", errors="replace")
    return _friction_from_events(
        [provider.parse_output_line(line) for line in text.splitlines()])


class OutputPump(threading.Thread):
    """Поток перекачки вывода агента; запоминает свой сбой для `cmd_run`.

    Демон: EOF на пайпе может не прийти вовсе (write-конец унаследовал
    переживший агента процесс), а вечно живой не-демон не дал бы
    интерпретатору выйти даже после возврата из `cmd_run`.
    """

    def __init__(self, stream, log_path: Path, provider=None,
                 on_pytest_summary=None, on_vitest_summary=None):
        super().__init__(daemon=True)
        # Получатель итоговой строки pytest из результата инструмента
        # (SPEC 01M446X1B7FB8JDMYFP5APWTVE, требование 1): шаг пишет её в
        # журнал задачи, пока шаг ещё идёт, — дозору это и нужно. `None`
        # — строки никуда не идут (прямые вызовы и тесты насоса).
        self.on_pytest_summary = on_pytest_summary
        # Получатель детали итогового блока Vitest (SPEC
        # 01M5ENWTDD8NP9SMPFX3JN08J9, требование 3): шаг передаёт его только
        # задаче с компонентом `pult-vitest`.
        self.on_vitest_summary = on_vitest_summary
        self.stream = stream
        self.log_path = log_path
        # Провайдер роли шага: он и разбирает строки вывода (SPEC
        # 01M31ZHSA6HMH40C2JTDPQJQNZ, требование 3). `None` —
        # провайдер по умолчанию, см. `render_agent_line`.
        self.provider = providers.or_default(provider)
        self.error: Exception | None = None
        self.cost: dict | None = None
        # Токены промежуточных usage-событий (tasks/T040), разбивкой по
        # общим видам (`models.PRICE_KINDS`, SPEC
        # 01M1PP0VYRT55WN8GGVG66X89Y требование 2, имена видов —
        # 01M31ZHSA6HMH40C2JTDPQJQNZ требование 1) — читать их после
        # обрыва потока неоткуда, кроме как во время самого чтения,
        # поэтому копятся здесь же, рядом с `cost`. `saw_usage_event` —
        # отдельно от суммы: «увидели usage с нулём токенов» не должно
        # выглядеть как «usage не видели вовсе».
        self.partial_tokens: dict = {}
        self.saw_usage_event = False
        # Трение шага (T095, ANSWER-1.md): персистентный лог несёт только
        # рендер, поэтому сигналы ТЗ нужно ловить здесь же, на событиях
        # потока, пока они ещё живы — `_friction_events` копит их тем же
        # приёмом, что `partial_tokens` копит usage построчно.
        self._friction_events: list = []

    def catch_event(self, event) -> None:
        """Запоминает из события потока всё, чего не будет потом.

        Стоимость: последний пришедший итог запуска и есть итог шага —
        в файл лога он не попадает (лог несёт рендер), поэтому
        снимается прямо с потока. Заодно копятся токены usage ЛЮБОГО
        события, не только финального (частичная находка на случай,
        если финальное так и не придёт — см.
        `orchestrator.spend.charge_missing_result`), и сами события для
        метрики «трение» (`self.friction`) — тем же доводом.
        """
        cost = spend.run_result_cost(event.run_result)
        if cost is not None:
            self.cost = cost
        if event.tokens_by_type is not None:
            self.saw_usage_event = True
            for kind, count in event.tokens_by_type.items():
                self.partial_tokens[kind] = self.partial_tokens.get(kind, 0) + count
        self._friction_events.append(event)
        if self.on_pytest_summary is not None:
            for result in event.tool_results:
                for summary in pytest_summaries(result.text):
                    self._report_pytest_summary(summary)
        if self.on_vitest_summary is not None:
            for result in event.tool_results:
                for summary in vitest_summaries(result.text):
                    self._report_vitest_summary(summary)

    def _report_pytest_summary(self, summary: str) -> None:
        """Сбой записи итоговой строки не роняет насос: перестать читать
        пайп — значит подвесить агента на записи в переполненный пайп, а
        строка pytest — наблюдение для дозора, не учёт шага."""
        try:
            self.on_pytest_summary(summary)
        except Exception as exc:  # noqa: BLE001 — см. докстринг
            print(f"строка pytest не записана в журнал: {exc}",
                  file=sys.stderr)

    def _report_vitest_summary(self, summary: str) -> None:
        """Тот же довод, что у `_report_pytest_summary`."""
        try:
            self.on_vitest_summary(summary)
        except Exception as exc:  # noqa: BLE001 — см. `_report_pytest_summary`
            print(f"сводка vitest не записана в журнал: {exc}",
                  file=sys.stderr)

    @property
    def friction(self) -> float:
        """Трение шага по событиям, накопленным вживую (см. `catch_event`).

        Читается после `join()` — обрыв потока/таймаут значит частичный
        набор событий, как и `partial_tokens`; это то же самое честное
        «посчитано по тому, что успели увидеть», а не ошибка."""
        return _friction_from_events(self._friction_events)

    def run(self) -> None:
        try:
            stream_to_log(self.stream, self.log_path, self.catch_event,
                          self.provider)
        except Exception as exc:  # noqa: BLE001 — сбой лога не роняет шаг
            self.error = exc
