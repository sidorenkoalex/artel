"""Манифест объявленного стека пульта (SPEC 01M1RDCAFENSW2VVAPECHCVGMM,
требование 1): минимальная версия Python, внешние инструменты (`git`,
`gh`, `claude`) с минимальной версией и способом проверки, список
допустимых исключений правила «сторонних пакетов нет» (`pytest`/
`pytest-timeout`/`pytest-xdist` — SPEC 01M1REVEZ1HESMJ7AFD5A9MEJ8,
требование 1).

Единственный источник значений — этот модуль; `docs/stack.md` описывает
то же самое человекочитаемо и ссылается сюда, не дублируя числа.

`check_stack()` (требование 4) сравнивает факт с манифестом: только
`subprocess.run` локальных CLI, без сети (docs/invariants.md,
инвариант 35).

Манифест инструментов двухслойный (SPEC 01M32NH6P053978AER66P0X4GN,
требование 6): `REQUIRED_TOOLS` — обязательные всегда (`git`, `gh` и CLI
провайдера по умолчанию), `OPTIONAL_TOOL_PROVIDERS` — CLI остальных
провайдеров реестра, обязательные ровно тогда, когда ярус хотя бы одной
agent-роли разрешается в модель такого провайдера. Сегодняшний манифест
отдаёт `required_tools()`, и по нему же считается `DECLARED_TOOLS`.
Регистрация провайдера в реестре сама по себе обязательности не
создаёт — иначе пульт без второго CLI переставал бы запускать шаги на
первом.

Вердикт совместимости модели с установленным CLI (`model_cli_verdict`,
SPEC 01M2XJKV84SQ9VEVR0VNVKDNGJ) живёт здесь же — один на предполётную
сверку шага роли, строки `check_stack()` и отказ после попытки класса
«модель не поддерживается CLI». Сам минимум версии приходит вердикту
параметром из каталога `models.yaml` (`orchestrator/models.py`): таблица
`MODEL_MIN_CLI_VERSION`, стоявшая здесь до 20.09, удалена задачей
01M3009Y9AGGY6ZCFA7H1HJ1TD (требование 10).
"""
import re
import subprocess
import sys
from collections import namedtuple
from pathlib import Path
from typing import Optional

from . import config

# Расположение копии кода, которой ЭТОТ модуль реально исполняется
# (ANSWER-7, 01M1TKP6AAY4W8GDGZNA9R0JZT) — вычислено один раз при
# импорте, отдельной именованной константой, а не инлайн в
# `_main_copy_root()`: тесты подменяют её тем же приёмом, что и
# `config.ROOT`/`config.VENV_DIR` (`mock.patch.object(stack,
# "_MODULE_ROOT", ...)`), не трогая при этом реальное значение
# `__file__` модуля.
_MODULE_ROOT = Path(__file__).resolve().parent.parent

# `X | None` в аннотациях кода пульта (например,
# orchestrator/doctor.py::cli_version) требует Python 3.10+ без
# `from __future__ import annotations` — 3.11 фиксирует уже принятое
# решение с запасом, не голый минимум для этого синтаксиса (TZ.md).
#
# Сам этот модуль (и `config.py`, от которого он зависит) держится
# ЗАВЕДОМО 3.9-совместимым (SPEC 01M1SHK3MD4ZF9NYXSCT67J8AP, требование
# 2): `_main_copy_root()` ниже несёт `Optional[Path]`, не `Path | None`
# — точка входа `orchestrator/artel.py` читает `REQUIRED_PYTHON` прямым
# импортом ДО того, как проверить версию интерпретатора, и падение на
# разборе аннотации здесь было бы тем же классом отказа, от которого
# спасает вся эта проверка.
REQUIRED_PYTHON = (3, 11)

# Версия основных джобов CI и локальной разработки (01M1RDCCKBQMJ5G2K9
# ANJP059H, ANSWER-1, вопрос 2) — отдельная от REQUIRED_PYTHON (минимум
# поддержки): поднимается Оператором вместе с pyenv, не автоматически.
CURRENT_STABLE_PYTHON = (3, 13)

# Список допустимых исключений правила «сторонних пакетов нет» — записи
# вида (модуль, причина). Первое расширение (SPEC 01M1REVEZ1HESMJ7AFD5A9MEJ8,
# требование 1, AC-2): переход на pytest (роадмап §3, фаза S, решение
# Оператора 05.09) требует трёх сторонних пакетов, воспроизводимо
# закреплённых `config.REQUIREMENTS_LOCK`. Имена — ИМПОРТИРУЕМЫЕ (не
# написание PyPI: дефис в имени пакета не бывает валидным идентификатором
# Python) — ровно то, что реально встретится в `import`-операторе, который
# ловит сканер `tests/test_invariants.py::StdlibOnlyImportsInvariantTest`.
THIRD_PARTY_EXCEPTIONS = (
    ("pytest", "переход на pytest (роадмап §3, фаза S, решение Оператора "
               "05.09) — тестовый фреймворк вместо unittest; сам раннер "
               "пульта на pytest — P1, вне этой задачи"),
    ("pytest_timeout", "плагин pytest — таймаут прогона одного теста, тот "
                       "же переход на pytest, что и запись выше"),
    ("xdist", "плагин pytest-xdist — параллельный прогон тестов, тот же "
             "переход на pytest; сам параллельный прогон в пульте — P2, "
             "вне этой задачи"),
)

# Таймаут ОТДЕЛЬНОГО теста pytest-timeout (SPEC 01M1TKP6AAY4W8GDGZNA9R0JZT,
# требование 4) — не таймаут ВСЕГО прогона (те остаются `config.py`:
# `ACCEPTANCE_TIMEOUT_SEC`/`FULL_SUITE_TIMEOUT_SEC`). `pyproject.toml`
# (`[tool.pytest.ini_options] timeout`, требование 6) несёт то же число
# литералом — TOML не умеет читать значение отсюда, синхронность двух
# мест сверяет `tests/test_stack.py`.
PER_TEST_TIMEOUT_SEC = 120

ToolRequirement = namedtuple("ToolRequirement", "minimum command")

def _provider_tools() -> dict:
    """Записи манифеста инструментов, объявленные самими провайдерами
    исполнителя роли (SPEC 01M2ZNTHSNFYSTF904P6SZTPYF, требование 6,
    AC-8): имя и минимальную версию CLI знает провайдер
    (`orchestrator/providers/`), форму записи манифеста — манифест.
    До этой задачи запись `claude` стояла здесь литералом, и второй
    провайдер правил бы этот файл руками.

    Импорт пакета провайдеров безопасен на пути импорта самого
    `stack.py` под интерпретатором 3.9 (докстринг у `REQUIRED_PYTHON`):
    пакет на уровне модуля тянет только стандартную библиотеку и себя
    же, а пульт читает лениво, внутри методов.
    """
    from .providers import cli_tools
    return {tool.name: ToolRequirement(tool.minimum, tool.command)
            for tool in cli_tools().values()}


def _optional_tool_providers() -> dict:
    """{имя инструмента: имя провайдера} для провайдеров, чей CLI
    НЕОБЯЗАТЕЛЕН (SPEC 01M32NH6P053978AER66P0X4GN, требование 6).

    Необязательны все, кроме провайдера по умолчанию: им идёт любая роль
    без поля `provider:`, и без его CLI пульт не работает вовсе.
    Остальные становятся обязательными ровно тогда, когда ярус хотя бы
    одной agent-роли разрешается в модель такого провайдера
    (`required_tools()` ниже).

    До этой задачи запись в реестр провайдеров автоматически делала
    инструмент обязательным: `REQUIRED_TOOLS` собирался по всему
    реестру, а `runner._resolve_declared_tools` отказывает `OSError` на
    любом ненайденном имени — то есть регистрация второго провайдера
    ломала работу первого на машине, где второго CLI нет.
    """
    from .providers import DEFAULT_PROVIDER, PROVIDERS
    default_tool = PROVIDERS[DEFAULT_PROVIDER].cli_tool().name
    return {provider.cli_tool().name: name
            for name, provider in PROVIDERS.items()
            if provider.cli_tool().name != default_tool}


#: Инструменты ВСЕХ провайдеров реестра — и обязательные, и нет. По этому
#: словарю спрашивается версия конкретного CLI (`installed_cli_version`),
#: даже когда инструмент в сегодняшний манифест не входит.
PROVIDER_TOOLS = _provider_tools()

#: {имя инструмента: имя провайдера} необязательной части манифеста.
OPTIONAL_TOOL_PROVIDERS = _optional_tool_providers()

# git 2.35 — sparse-checkout рабочей копии задачи внешнего проекта только
# для неё (`extensions.worktreeConfig`) и `git add --sparse` (SPEC
# 01M5T19041XE2KB6A52F0AT0NF, требование 12).
REQUIRED_TOOLS = {
    "git": ToolRequirement((2, 35, 0), ("git", "--version")),
    "gh": ToolRequirement((2, 0, 0), ("gh", "--version")),
}
# Инструмент провайдера по умолчанию — после общих: порядок ключей задаёт
# порядок строк `check_stack()` и порядок каталогов PATH роли
# (`DECLARED_TOOLS` ниже), а он не менялся с T019 (git, gh, claude).
# Необязательные инструменты в этот словарь НЕ попадают — их дописывает
# `required_tools()` по факту сегодняшнего выбора моделей, и всегда
# ПОСЛЕ обязательных, чтобы порядок выше не поехал.
REQUIRED_TOOLS.update({name: tool for name, tool in PROVIDER_TOOLS.items()
                       if name not in OPTIONAL_TOOL_PROVIDERS})


def model_providers() -> set:
    """Имена провайдеров, в модели которых СЕЙЧАС разрешаются ярусы
    agent-ролей `roles.yaml` (SPEC 01M32NH6P053978AER66P0X4GN,
    требование 6).

    Предмет — разрешение цепочки «роль -> ярус -> модель -> провайдер», а
    НЕ поле `provider:` роли: модель решает, каким CLI шаг реально
    пойдёт, и роль с `provider: claude` при ярусе, разрешающемся в
    модель Codex, обязана требовать `codex` так же, как любая другая.

    Нечитаемая карта исполнителей и неразрешимая цепочка молча дают
    пустое множество, а не исключение: и о том, и о другом говорят
    собственные именованные отказы (`check_stack` строками моделей,
    `runner._refuse_before_start` — отказом шага), и подменять их здесь
    трейсбеком из сборки манифеста незачем — тот же приём защитной
    деградации, что у `providers.name_for_role`.

    `models`/`roles` импортируются внутри функции: оба несут аннотации
    вида `X | None`, а этот модуль обязан импортироваться
    интерпретатором 3.9 (докстринг у `REQUIRED_PYTHON`).

    Плюс провайдеры моделей из наборов незакрытых задач (SPEC
    01M3YCHS4F08VTV6XX10VF92H3, требование 4): набор задачи переводит
    роль на модель, и CLI этой модели нужен её шагу так же, как CLI яруса
    (`models.live_task_set_providers`).
    """
    from . import models, roles
    try:
        entries = roles.load()
    except roles.RolesError:
        return set()
    catalog, local = models.layers_or_none()
    found = set()
    for role, entry in entries.items():
        if not isinstance(entry, dict) or entry.get("executor") != "agent":
            continue
        try:
            found.add(models.resolve_role(role, catalog, local).provider)
        except models.ModelsError:
            continue
    return found | models.live_task_set_providers()


def demanded_optional_tools() -> dict:
    """{имя инструмента: `ToolRequirement`} необязательных инструментов,
    ставших обязательными при сегодняшнем выборе моделей."""
    demanded = model_providers()
    return {tool: PROVIDER_TOOLS[tool]
            for tool, provider in OPTIONAL_TOOL_PROVIDERS.items()
            if provider in demanded}


def required_tools() -> dict:
    """Манифест инструментов, обязательных ПРЯМО СЕЙЧАС: неизменная часть
    (`git`, `gh`, CLI провайдера по умолчанию) плюс востребованные
    необязательные — в этом порядке.

    Вычисляется при каждом обращении, а не кэшируется: слои, по которым
    считается востребованность (`roles.yaml`, каталог моделей, локальный
    слой), Оператор правит между вызовами, а тесты подменяют их пути —
    кэш сделал бы обе правки невидимыми.
    """
    tools = dict(REQUIRED_TOOLS)
    tools.update(demanded_optional_tools())
    return tools

# Таблица «модель роли -> минимальная версия CLI claude» (SPEC
# 01M2XJKV84SQ9VEVR0VNVKDNGJ) жила здесь до 20.09 и удалена задачей
# 01M3009Y9AGGY6ZCFA7H1HJ1TD (требование 10): минимум версии CLI — поле
# записи модели в каталоге `models.yaml` (`orchestrator/models.py`), а
# модель, которой в каталоге нет, — теперь ОТКАЗ шага до старта агента, а
# не предупреждение с запуском как есть, как было до 20.09. Причина
# переезда та же, ради которой прежняя таблица и заводилась
# (инцидент 19.09, 01M2XFSJ1Z/01M2XFSE8G): «API Error: 400 … does not
# support this model; version 2.1.251 or newer is required» за 0 токенов
# и три попытки при причине, известной до запуска агента.
#
# Минимум инструмента `REQUIRED_TOOLS["claude"]` (1.0.0) остаётся здесь и
# после переезда: это нижняя граница самого CLI, а не связка с моделями.

# Тексты требований 3-4 той же SPEC — дословно, одним источником для
# предполётного отказа шага (`runner._refuse_before_start`), отказа после
# попытки класса «модель не поддерживается CLI» (`runner.
# _run_developer_step`) и строк `check_stack()`: три точки называют один и
# тот же исход одними и теми же словами, `auto` печатает подсказку из
# текста самого отказа (правка `auto.py`/`config.AUTO_STOP_*` — вне зон).
# Подсказка называет локальный слой, а не `roles.yaml`: модель шага
# задаёт ярус в `.artel/models.yaml`, roles.yaml несёт только ярус.
MODEL_UNSUPPORTED_PREFIX = "модель роли не поддерживается CLI"
CLI_UPGRADE_HINT = ("обнови CLI либо смени модель яруса в "
                    ".artel/models.yaml")

class _DeclaredTools(object):
    """Имена инструментов, чей абсолютный путь `orchestrator.runner.
    role_env` резолвит через `shutil.which` для сборки PATH роли (SPEC
    01M1RDCEF0JZ4AVQRE43JFH8TN, требование 1, AC-1/AC-2): внешние CLI
    сегодняшнего манифеста плюс `python3` — интерпретатор роли, для
    которого сам which-путь не используется (роль получает каталог
    `sys.executable` пульта, AC-3), но присутствие в PATH/системе всё
    равно проверяется тем же способом (AC-6 — отсутствие ЛЮБОГО из них
    обязано останавливать шаг, включая python3).

    Последовательность ЛЕНИВАЯ, а не кортеж, посчитанный при импорте
    (SPEC 01M32NH6P053978AER66P0X4GN, требование 6): состав зависит от
    того, разрешается ли ярус какой-нибудь роли в модель провайдера с
    необязательным CLI, а это решают файлы, которые правятся при живом
    процессе. Объект, а не функция, потому что `orchestrator/runner.py`
    перебирает ИМЕННО ЭТО ИМЯ (`_resolve_declared_tools`,
    `_role_path_dirs`), а он этой задачей не правится.

    Поддерживается ровно то, чем именем пользуются: итерация, `len`,
    индекс, `in` и сравнение с кортежем/списком.
    """

    def _names(self) -> tuple:
        return ("python3",) + tuple(required_tools().keys())

    def __iter__(self):
        return iter(self._names())

    def __len__(self) -> int:
        return len(self._names())

    def __getitem__(self, index):
        return self._names()[index]

    def __contains__(self, name) -> bool:
        return name in self._names()

    def __eq__(self, other) -> bool:
        if isinstance(other, (tuple, list)):
            return self._names() == tuple(other)
        if isinstance(other, _DeclaredTools):
            return self._names() == other._names()
        return NotImplemented

    def __hash__(self):
        return hash(self._names())

    def __repr__(self) -> str:
        return repr(self._names())


DECLARED_TOOLS = _DeclaredTools()

# Белый список переменных окружения роли (SPEC 01M1RDCEF0JZ4AVQRE43JFH8TN,
# требования 2, 5, AC-4/AC-5): единственный источник для
# `orchestrator.runner.role_env` — роль не наследует `os.environ` Оператора
# целиком, только эти имена, у каждого есть причина.
ROLE_ENV_ALLOWLIST = {
    "HOME": "домашний каталог курируемого слоя роли (git-конфиг, CLI claude)",
    "CLAUDE_CONFIG_DIR": "путь курируемого `.claude/` роли (ADR-0003 п.14)",
    "GIT_AUTHOR_NAME": "автор коммита роли — предписанный git commit шага",
    "GIT_AUTHOR_EMAIL": "почта автора коммита роли",
    "GIT_COMMITTER_NAME": "коммитер коммита роли — то же требование git",
    "GIT_COMMITTER_EMAIL": "почта коммитера коммита роли",
    "CLAUDE_CODE_OAUTH_TOKEN": "токен подписки CLI claude для роли",
    "ANTHROPIC_API_KEY": "альтернативный канал токена CLI claude (ambient)",
    "CODEX_HOME": "путь курируемого `.codex/` роли (ADR-0003 п.14)",
    # Ключа API OpenAI в списке НЕТ и не заводится — ни под именем
    # `OPENAI_API_KEY`, ни под `CODEX_API_KEY`/`CODEX_ACCESS_TOKEN`
    # (решение Оператора 22.09.2026): роль на `codex` авторизуется входом
    # по подписке ChatGPT, а список общий на пульт — заданный Оператором
    # ключ копировался бы и в окружение шага роли на Claude, которому он
    # не нужен ни под каким именем.
    "LANG": "локаль — предсказуемый разбор вывода CLI claude/git",
    "TMPDIR": "временный каталог — CLI claude/git пишут туда рабочие файлы",
    "TERM": "тип терминала — вывод CLI claude зависит от него",
}

# Семейство локали (LC_ALL, LC_CTYPE, ...) — префиксом, а не перечислением:
# та же причина, что и у LANG выше, но имён в семействе много и заранее не
# перечислить (требование 2 SPEC называет «LANG/LC_*» одной строкой).
ROLE_ENV_ALLOWLIST_PREFIXES = {
    "LC_": "семейство локали (LC_ALL и т.п.) — тот же повод, что и LANG",
}

# Части имени переменной окружения, делающие имя секретным (SPEC
# 01M8MQWSR7VTXQMD7MDRAWWPQ4, требование 1): часть — кусок имени между
# знаками подчёркивания, сравнение — целой частью без учёта регистра.
# `KEY` — отдельно и только последней частью: `GIT_CONFIG_KEY_<n>` git
# несёт его в середине и секретом не является.
SECRET_ENV_NAME_PARTS = ("TOKEN", "SECRET", "PASSWORD", "PASSWD",
                         "CREDENTIALS", "PAT")
SECRET_ENV_NAME_LAST_PART = "KEY"


def is_secret_env_name(name: str) -> bool:
    """Секретное ли имя переменной окружения — единое правило очистки
    окружения прогонов раннера пульта и процесса набора тестов (SPEC
    01M8MQWSR7VTXQMD7MDRAWWPQ4, требования 1, 2, 4). Значение переменной
    правило не читает."""
    parts = name.upper().split("_")
    return (any(part in SECRET_ENV_NAME_PARTS for part in parts)
            or parts[-1] == SECRET_ENV_NAME_LAST_PART)


def drop_secret_env(env) -> None:
    """Убирает из изменяемого отображения `env` переменные с секретными
    именами (`is_secret_env_name`) — на месте, не копией."""
    for name in [n for n in env if is_secret_env_name(n)]:
        del env[name]


VERSION_RE = re.compile(r"\d+\.\d+\.\d+")

StackCheck = namedtuple("StackCheck", "name status detail")


def _interpreter_provenance_text() -> str:
    """Требование 7/AC-7: фактический путь исполняемого интерпретатора и
    факт существования `.artel/venv` — ДОПОЛНИТЕЛЬНАЯ строка проверки
    `python`, не влияющая на её статус (тот остаётся функцией только
    версии, см. `_python_check` ниже)."""
    venv_dir = Path(config.VENV_DIR)
    venv_state = "существует" if venv_dir.is_dir() else "не существует"
    return f"запущен {sys.executable}, .artel/venv ({venv_dir}) {venv_state}"


def _python_check() -> StackCheck:
    running = tuple(sys.version_info[:2])
    version_text = ".".join(str(part) for part in sys.version_info[:3])
    provenance = _interpreter_provenance_text()
    if running >= REQUIRED_PYTHON:
        return StackCheck("python", "ok", f"Python {version_text}; {provenance}")
    required_text = ".".join(str(part) for part in REQUIRED_PYTHON)
    return StackCheck(
        "python", "warn",
        f"Python {version_text} ниже минимальной {required_text}; {provenance}")


def version_text(version: tuple) -> str:
    """`(2, 1, 251)` -> `2.1.251` — одна форма печати версий для строк
    инструментов, строк моделей ролей и отказов шага в `runner`."""
    return ".".join(str(part) for part in version)


def _probe_tool(name: str, requirement: ToolRequirement):
    """Одна проверка инструмента манифеста И разобранная версия одним
    подпроцессом: `(StackCheck, Optional[tuple])`. Версия `None` —
    инструмент не найден или его вывод не распознан (статус проверки
    называет, что именно). Разобранную версию `claude` `check_stack()`
    отдаёт строкам моделей ролей (SPEC 01M2XJKV84SQ9VEVR0VNVKDNGJ,
    требование 5) — без второго `claude --version` на каждую роль:
    `check_stack()` зовётся `runner._venv_interpreter_bin` на каждом шаге
    роли, лишние подпроцессы там платятся за каждый запуск агента."""
    command = list(requirement.command)
    try:
        result = subprocess.run(command, capture_output=True, text=True,
                                timeout=10)
    except (OSError, subprocess.TimeoutExpired):
        return StackCheck(
            name, "fail",
            f"{name} не найден в PATH/системе (команда "
            f"`{' '.join(command)}` не выполнилась)"), None

    match = VERSION_RE.search(result.stdout)
    if match is None:
        return StackCheck(
            name, "warn",
            f"{name}: версия не распозналась в выводе `{' '.join(command)}`"), None

    version = tuple(int(part) for part in match.group(0).split("."))
    if version >= requirement.minimum:
        return StackCheck(name, "ok", f"{name} {match.group(0)}"), version
    return StackCheck(
        name, "warn",
        f"{name} {match.group(0)} ниже минимальной "
        f"{version_text(requirement.minimum)}"), version


def _tool_check(name: str, requirement: ToolRequirement) -> StackCheck:
    return _probe_tool(name, requirement)[0]


def installed_cli_version(tool: Optional[str] = None) -> Optional[tuple]:
    """Установленная версия CLI провайдера кортежем — тот же вызов и
    разбор `<инструмент> --version`, что у проверки инструмента манифеста
    (SPEC 01M2XJKV84SQ9VEVR0VNVKDNGJ, требование 3: «уже разбирается
    `stack._tool_check`»); `None` — не определилась. Для предполётной
    сверки ОДНОЙ модели шага роли (`runner._refuse_before_start`) — не
    полный `check_stack()`, который тянул бы `git`/`gh`/venv-проверки ради
    одного числа.

    `tool` не задан — инструмент провайдера по умолчанию (`claude`):
    прежняя зеро-арг форма вызова и её поведение сохранены. Второй
    провайдер обязан спрашивать СВОЙ CLI (SPEC
    01M32NH6P053978AER66P0X4GN, требование 7): вердикт по версии чужого
    инструмента дал бы зелёный предполёт и провал попытки за деньги.
    Спрашивается `PROVIDER_TOOLS`, а не сегодняшний манифест, — версия
    нужна и у инструмента, который в манифест пока не входит."""
    name = tool or _default_provider_tool()
    requirement = PROVIDER_TOOLS.get(name) or REQUIRED_TOOLS.get(name)
    if requirement is None:
        return None
    return _probe_tool(name, requirement)[1]


def _default_provider_tool() -> str:
    """Имя CLI провайдера по умолчанию — не литерал `claude`: имя знает
    реестр провайдеров, а не манифест."""
    from .providers import DEFAULT_PROVIDER, PROVIDERS
    return PROVIDERS[DEFAULT_PROVIDER].cli_tool().name


ModelCliVerdict = namedtuple("ModelCliVerdict", "status detail")


def model_cli_verdict(model: str, installed: Optional[tuple],
                      minimum: Optional[tuple],
                      cli: str = "claude") -> ModelCliVerdict:
    """Сверка модели роли с установленной версией CLI (SPEC
    01M2XJKV84SQ9VEVR0VNVKDNGJ, требования 3, 5; SPEC
    01M3009Y9AGGY6ZCFA7H1HJ1TD, требование 10): чистая функция, одна на
    предполёт шага, строки `check_stack()` и разбор провала попытки.

    `minimum` — минимум версии CLI ЭТОЙ модели, прочитанный из каталога
    `models.yaml` вызывающим кодом (`providers/claude.py::model_verdict`).
    Параметр, а не таблица внутри: каталог читает тот, кто знает, что
    именно запускает, а этот модуль обязан оставаться импортируемым под
    интерпретатором 3.9 (докстринг `REQUIRED_PYTHON`).

    `cli` — имя инструмента, у которого спрошена `installed`: оно и
    уходит в текст (SPEC 01M32NH6P053978AER66P0X4GN, требование 7).
    Значение по умолчанию оставлено прежним литералом `claude`, чтобы
    ни один сегодняшний вызов и ни одна сегодняшняя строка отказа не
    поменялись; второй провайдер называет свой инструмент явно — иначе
    отказ по версии Codex сообщал бы Оператору «требует claude ≥ …».

    - минимум неизвестен (`None`) — `fail`: модели нет в каталоге, и
      запускать её «как есть» больше нельзя (требование 10, AC-13) — до
      20.09 неизвестная модель обходилась предупреждением;
    - версия CLI не определилась — `warn`: сверять не с чем, отказать
      по неизвестному числу было бы отказом по причине вне предмета;
    - `installed >= минимум` — `ok` («CLI X ≥ Y — ok»);
    - иначе — `fail` с текстом отказа требования 3 и подсказкой.
    """
    if minimum is None:
        return ModelCliVerdict(
            "fail",
            f"{MODEL_UNSUPPORTED_PREFIX}: {model} — минимум версии CLI "
            f"неизвестен, модели нет в каталоге; {CLI_UPGRADE_HINT}")
    if installed is None:
        return ModelCliVerdict(
            "warn",
            f"версия CLI не определилась (`{cli} --version`) — модель "
            f"требует {cli} ≥ {version_text(minimum)}, сверить не с чем")
    if installed >= minimum:
        return ModelCliVerdict(
            "ok",
            f"CLI {version_text(installed)} ≥ {version_text(minimum)} — ok")
    return ModelCliVerdict(
        "fail",
        f"{MODEL_UNSUPPORTED_PREFIX}: {model} требует {cli} ≥ "
        f"{version_text(minimum)}, установлен {version_text(installed)}; "
        f"{CLI_UPGRADE_HINT}")


def _model_checks(versions: dict) -> list:
    """Требование 5/AC-10: по строке на каждую agent-роль `roles.yaml` —
    `ok`/`fail`/`warn` вердиктом `model_cli_verdict`. Роли без
    `executor: agent` (`orchestrator`, `verifier`) строки не получают:
    модель там не уходит в CLI. Нечитаемый `roles.yaml` — одна строка
    `warn`, не исключение: `check_stack()` — диагностика, ронять её
    нечитаемой картой ролей значило бы прятать остальные строки.

    Модель роли — результат разрешения цепочки «роль -> ярус -> модель»
    (SPEC 01M3009Y9AGGY6ZCFA7H1HJ1TD, требование 10), а не поле
    `model:`, которого больше нет. Неразрешимая цепочка — `fail`, а не
    пропуск строки: шаг такой роли всё равно не стартует, и `doctor`
    обязан назвать это раньше, чем Оператор запустит `run`.

    Слои читаются один раз на весь перебор (`models.layers_or_none`), не
    по разу на роль: цепочка у всех ролей резолвится по одним и тем же
    двум файлам, а `check_stack()` зовётся на КАЖДЫЙ `runner.role_env`.

    `versions` — {имя инструмента: разобранная версия либо `None`} из уже
    сделанных проб `check_stack()`, а не одно число (SPEC
    01M32NH6P053978AER66P0X4GN, требование 7): модель роли сверяется с
    версией СВОЕГО CLI (`resolved.cli`), иначе модель Codex получала бы
    вердикт по версии Claude — зелёный предполёт и провал попытки за
    деньги. Второго подпроцесса сверка по-прежнему не стоит.

    `roles`/`models` импортируются здесь, не на уровне модуля:
    `orchestrator/roles.py` несёт `str | None` в сигнатурах, а этот
    модуль обязан импортироваться интерпретатором 3.9 (докстринг у
    `REQUIRED_PYTHON`). Имя строки `model-<роль>` сознательно без «venv»:
    фильтр `runner._venv_interpreter_bin` (`"venv" in c.name`) не должен
    её видеть.
    """
    from . import models, roles
    checks = []
    try:
        entries = roles.load()
    except roles.RolesError as exc:
        return [StackCheck("model-roles", "warn",
                           f"модели ролей не сверены: {exc}")]
    catalog, local = models.layers_or_none()
    for role, entry in entries.items():
        if not isinstance(entry, dict) or entry.get("executor") != "agent":
            continue
        try:
            resolved = models.resolve_role(role, catalog, local)
        except models.ModelsError as exc:
            checks.append(StackCheck(f"model-{role}", "fail",
                                     f"модель роли {role} не разрешена: {exc}"))
            continue
        verdict = model_cli_verdict(resolved.model,
                                    versions.get(resolved.cli),
                                    resolved.min_cli_version, resolved.cli)
        checks.append(StackCheck(
            f"model-{role}", verdict.status,
            f"модель роли {role} {resolved.model}: {verdict.detail}"))
    return checks


def python_version_string() -> str:
    """Версия для `actions/setup-python` (`python-version`) — текущая
    стабильная версия основных джобов CI (01M1RDCCKBQMJ5G2K9ANJP059H,
    требование 1): `CURRENT_STABLE_PYTHON` в формате `major.minor`, без
    посторонних символов — так, как `setup-python` принимает значение.
    """
    return ".".join(str(part) for part in CURRENT_STABLE_PYTHON)


PINNED_LINE_RE = re.compile(
    r"^\s*([A-Za-z0-9][A-Za-z0-9_.-]*)\s*==\s*([A-Za-z0-9][A-Za-z0-9_.+-]*)\s*$")


def _normalize_package_name(name: str) -> str:
    """`PyTest-XDist` -> `pytest-xdist`: `_`/`-` и регистр взаимозаменяемы
    в написании имени пакета pip (PEP 503) — без нормализации сверка
    `requirements.lock` с выводом `pip freeze` ловила бы написание, не
    расхождение версии."""
    return re.sub(r"[-_.]+", "-", name).lower()


def _parse_pinned_versions(text: str) -> dict:
    """{нормализованное_имя: версия} из текста в формате `pip`
    (`name==version` построчно, остальное — комментарии/пустые строки —
    игнорируется). Общий разбор для файла закреплённых версий и вывода
    `pip freeze` — оба несут один и тот же формат строк."""
    pinned = {}
    for line in text.splitlines():
        match = PINNED_LINE_RE.match(line)
        if match is None:
            continue
        name, version = match.groups()
        pinned[_normalize_package_name(name)] = version
    return pinned


def _main_copy_root() -> Optional[Path]:
    """Корень ГЛАВНОЙ копии репозитория, если копия кода, которой ЭТОТ
    модуль реально исполняется, — git-worktree (ANSWER-6/ANSWER-7,
    01M1TKP6AAY4W8GDGZNA9R0JZT): `git rev-parse --git-common-dir`
    называет ОБЩИЙ `.git`-каталог (`<главная копия>/.git`) независимо от
    того, worktree это или сама главная копия — родитель этого каталога
    и есть искомый корень. Для самой главной копии совпадает с корнем
    кода (вырожденный, но безопасный случай — вызывающий код всё равно
    проверяет venv там же, где уже проверил его через `config.VENV_DIR`).

    Отправная точка — `_MODULE_ROOT` (расположение самого модуля), НЕ
    `config.ROOT` (ANSWER-7): `tests/sandbox.py::RealGitSandbox`
    подменяет `config.ROOT` на временный git-репозиторий, никак не
    связанный с настоящей копией пульта — `git rev-parse` из НЕГО не
    находит venv главной копии вообще (временный репозиторий её не
    несёт), хотя исполняемый код физически лежит в настоящей копии.
    `_MODULE_ROOT` не подменяется песочницами и указывает на копию
    кода, которая реально работает — ровно ту, чей venv нужен.

    `None` — git не ответил или ответ пуст: fail-closed, вызывающий код
    падает дальше на `sys.executable`, не гадает путь по несуществующему
    ответу."""
    try:
        res = subprocess.run(
            ["git", "rev-parse", "--git-common-dir"], cwd=_MODULE_ROOT,
            capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.TimeoutExpired):
        return None
    if res.returncode != 0:
        return None
    text = res.stdout.strip()
    if not text:
        return None
    git_dir = Path(text)
    if not git_dir.is_absolute():
        git_dir = (_MODULE_ROOT / git_dir).resolve()
    return git_dir.parent


def pytest_python_executable() -> str:
    """Интерпретатор, которым пульт запускает pytest
    (`orchestrator/acceptance.py::run()`/`run_full_suite()`, требование 8/
    AC-12) — голый `python3` резолвился бы по PATH ВЫЗЫВАЮЩЕГО процесса
    (гейты/`amend-tests` пульт зовёт из собственного окружения, не из
    `runner.role_env` — тот PATH только у роли), где сторонние пакеты
    пульта (`pytest-timeout` и т.п., `THIRD_PARTY_EXCEPTIONS` выше) могут
    отсутствовать (ANSWER-4, диагноз AC-7).

    Порядок поиска (ANSWER-6: планку пульт гоняет против worktree задачи,
    `acceptance.run(tdir, cwd=<worktree>)`, где `.artel/venv` не
    существует — этому venv соответствует только ГЛАВНАЯ копия, из
    которой worktree создан):

    1. `config.VENV_DIR/bin/python3` — venv рядом с `config.ROOT`, как
       у главной копии (прежнее поведение).
    2. иначе venv главной копии, найденный через `_main_copy_root()`.
    3. иначе `sys.executable` (интерпретатор самого процесса пульта) с
       предупреждением в stderr — venv не найден нигде, тот же принцип,
       что и WARN `_venv_exists_check` ниже, но для точки, где отсутствие
       venv молча меняет интерпретатор, а не просто печатает диагностику.
    """
    venv_python = Path(config.VENV_DIR) / "bin" / "python3"
    if venv_python.is_file():
        return str(venv_python)
    main_root = _main_copy_root()
    if main_root is not None:
        main_venv_python = main_root / ".artel" / "venv" / "bin" / "python3"
        if main_venv_python.is_file():
            return str(main_venv_python)
    print(f"[stack] venv не найден ни в {config.VENV_DIR}, ни в главной "
         f"копии репозитория — тесты пульта пойдут интерпретатором "
         f"{sys.executable}", file=sys.stderr)
    return sys.executable


def _venv_exists_check() -> StackCheck:
    """Требование 2/AC-8: `.artel/venv` отсутствует — WARN, называющий
    команду создания (`venv-sync`), а не молчаливая деградация."""
    if Path(config.VENV_DIR).is_dir():
        return StackCheck("venv", "ok", f"venv существует: {config.VENV_DIR}")
    return StackCheck(
        "venv", "warn",
        f"venv не создан ({config.VENV_DIR}) — `python3 artel.py venv-sync`")


def _venv_packages_check() -> StackCheck:
    """Требование 2/AC-7: версии пакетов `.artel/venv` сверены с файлом
    закреплённых версий (`pip freeze` внутри venv против
    `config.REQUIREMENTS_LOCK`) — WARN с именами РАСХОДЯЩИХСЯ пакетов, не
    общей фразой. Зовётся, только когда `_venv_exists_check` уже нашла
    venv на диске (иначе сверять нечего).

    `pytest` среди расходящихся пакетов (отсутствует вовсе или версия не
    та) — требование 8 (SPEC 01M1TKP6AAY4W8GDGZNA9R0JZT, AC-12) требует
    явного упоминания ЕГО доступности ролям/пульту отдельной фразой, не
    растворённого в общем перечне имён через запятую: раннер пульта сам
    на pytest (эта же задача) — его отсутствие в venv роли не «один из
    пакетов», а прямая невозможность прогнать приёмку/полный набор."""
    try:
        pinned = _parse_pinned_versions(
            Path(config.REQUIREMENTS_LOCK).read_text(encoding="utf-8"))
    except OSError as exc:
        return StackCheck(
            "venv-packages", "warn",
            f"файл закреплённых версий не прочитан ({config.REQUIREMENTS_LOCK}): {exc}")

    python = Path(config.VENV_DIR) / "bin" / "python"
    try:
        result = subprocess.run([str(python), "-m", "pip", "freeze"],
                                capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.TimeoutExpired) as exc:
        return StackCheck("venv-packages", "warn",
                          f"версии venv не прочитаны (`pip freeze`): {exc}")
    installed = _parse_pinned_versions(result.stdout)

    mismatched = sorted(name for name, version in pinned.items()
                        if installed.get(name) != version)
    if mismatched:
        detail = (f"версии расходятся с файлом закреплённых версий: "
                  f"{', '.join(mismatched)}")
        if "pytest" in mismatched:
            detail += ("; pytest недоступен ролям/пульту требуемой версии "
                      "в этом venv — пересобери venv-sync")
        detail += f"; тесты пульта запускает {pytest_python_executable()}"
        return StackCheck("venv-packages", "warn", detail)
    return StackCheck(
        "venv-packages", "ok",
        f"venv согласован с файлом закреплённых версий; тесты пульта "
        f"запускает {pytest_python_executable()}")


def check_stack() -> list:
    """Требование 4: по одной проверке на каждый инструмент манифеста
    (Python + `git`/`gh`/`claude`) — WARN при заниженной версии, FAIL при
    отсутствии инструмента. Требование 2 (SPEC 01M1REVEZ1HESMJ7AFD5A9MEJ8,
    AC-7/AC-8) добавляет проверку `.artel/venv`: существование и, если он
    есть, согласованность его пакетов с файлом закреплённых версий —
    вторая проверка не запускается без первой (нечего сверять без venv).
    Требование 5 (SPEC 01M2XJKV84SQ9VEVR0VNVKDNGJ, AC-10) добавляет по
    строке на agent-роль `roles.yaml` — модель берётся разрешением
    цепочки «роль -> ярус -> модель» (SPEC 01M3009Y9AGGY6ZCFA7H1HJ1TD),
    а версия её CLI — из уже сделанной проверки инструмента
    (`_probe_tool`), не вторым подпроцессом.

    Перебирается `required_tools()`, а не весь реестр провайдеров (SPEC
    01M32NH6P053978AER66P0X4GN, требование 6): инструмент провайдера,
    в модели которого не разрешается ни один ярус, строки не получает
    вовсе — пульт без него проходит `doctor` и работает как до его
    регистрации. Ровно тот же инструмент становится FAIL'ом в ту минуту,
    когда ярус какой-нибудь agent-роли на его модель указал.
    """
    checks = [_python_check()]
    versions = {}
    for name, requirement in required_tools().items():
        check, version = _probe_tool(name, requirement)
        checks.append(check)
        versions[name] = version
    venv_check = _venv_exists_check()
    checks.append(venv_check)
    if venv_check.status == "ok":
        checks.append(_venv_packages_check())
    checks.extend(_model_checks(versions))
    return checks
