"""Общая тестовая песочница.

SPEC T037, требование 1; SPEC T061 — второй заход: `FakeProc` и
claude-only side_effect.

`TmpRootTest`, `capture` и `fake_git` копировались по 9/17/8 тестовым
файлам с расхождениями в наборе подменяемых путей `config` —
непропатченный путь в очередной копии означал тихую утечку теста на
реальное дерево пульта (SPEC T037, «Контекст»). Файлы, которым нужен
не полный набор или доп. подготовка (git-заглушка, `cmd_init`, копия
`skills/`/`templates/`), наследуют `TmpRootTest` и переопределяют
`PATCHED_ATTRS`/`setUp` — см. tasks/T037/PLAN.md, «Таблица переносов».

`FakeProc` и пара `claude_only_run`/`claude_only_popen` копировались
той же дорогой (SPEC T061, находка CR-2026-08-28-2, ★5): подмена
только запуска `claude`, настоящий git — тем же общим `subprocess`,
что и у `runner`/`gitcmd`.

`resilient_tmp_cleanup` (SPEC T083, требование 1) — та же копипаста ещё
раз: `TemporaryDirectory.cleanup()` с настоящим git внутри изредка падает
`OSError: [Errno 39] Directory not empty` при удалении `.git` (гонка ФС
некоторых CI-раннеров между записью git-объекта и `rmtree` того же
каталога; ран post-merge T038, 26.08) — десяток тестовых файлов держали
свою копию `tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.
cleanup)` в обход этого модуля.

`_ts_ago`, `FakeStream` (было приватным `_FakeStream`), `SpyRun`,
`RealGitSandbox`, `_dead_pid` — третье поколение той же копипасты
(SPEC T089, находка CR-2 ревизии 31.08): `_ts_ago` байт-в-байт повторён в
4 файлах (формат метки времени heartbeat lease), `FakeStream` — в 4
копиях, `SpyRun`/`RealGitSandbox`/`_dead_pid` — по 2. `SpyRun` сведён к
варианту-надмножеству (спецкейс `rev-parse --verify refs/heads/*`, тот же
приём, что `fake_git` ниже); `RealGitSandbox` несёт только общую часть
(git-репозиторий с одним коммитом на main + патч `ALL_CONFIG_ATTRS`) —
файл-специфичная надстройка (`head`/`write_and_commit` или
`TASK`/`commit_on_branch`) остаётся локальным подклассом там, где нужна.

`network_guarded_real_run`/`_network_git_command_denial`/
`_is_local_git_address` (SPEC 01M1QHQ277PQQA894X97RVEX9Y, требование 1) —
единая точка перехвата сетевых git-команд (`fetch`/`push`/`ls-remote`/
`clone` с адресом не-`file://`/не-абсолютным путём): `SpyRun.__call__`
зовёт её вместо прямого `_REAL_RUN` в ветке `passthrough_unknown`, и
`tests/test_git_fixation.py::_GitFixationTmpRootTest` патчит ей
`gitcmd.subprocess.run` вместо сырого модульного `subprocess.run` —
без этого DNS-адрес фикстуры target'а (SPEC «Контекст») уходил в
реальный резолвер и висел на таймауте при обрыве сети.

Р8 (SPEC 01M2DC6SQVSANMECXPDZJDP75D) — шестое поколение: 22 группы
байт-в-байт одинаковых `setUp`/помощников нашлись уже МЕЖДУ файлами, не
внутри одного (`event`, и ниже — `TmpDirTest`, `TmpPlanPathTest`,
`InitializedTmpRootTest`, `TaskSeededTmpRootTest`,
`BudgetSeededTmpRootTest`, `SchemaTmpRootTest`, `SchemaConnTmpRootTest`,
`SchemaSeededTmpRootTest`, `TaskIdSchemaConnTmpRootTest`,
`DeveloperBriefTmpRootTest`, `ConnRealGitSandbox`,
`SyncedOriginConnSandbox`, `OriginRealGitSandbox`, `AutoOriginSandbox`,
`GitignoreCommittedRealGitSandbox`, `GITIGNORE_TEXT`) — докстринг каждого
класса называет файлы, чьи копии он заменил. Заодно 7 из 10 файлов с
собственным подмножеством `PATCHED_ATTRS` расширены до полного
`ALL_CONFIG_ATTRS` (обоснования не нашлось — ни один тест этих файлов не
трогает исключённые пути `config`); `tests/test_doctor.py::
_RoleHomeReferenceTmpRootTest` — единственный, где сужение оправдано
(нужен настоящий `config.ROOT`), несёт explicit-комментарий.
"""
import atexit
import contextlib
import errno
import functools
import importlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.parse
from collections import namedtuple
from datetime import datetime, timedelta, timezone
from contextlib import ExitStack, redirect_stdout
from pathlib import Path
from unittest import mock

from orchestrator import (catalog, config, fsm, gitcmd, gitlab_adapter,
                          keychain, models, runner, stack, store, workspace)

# Все пути `config`, которые сегодня подменяет хотя бы одна песочница
# (SPEC T037, AC-2) — порядок как в orchestrator/config.py.
ALL_CONFIG_ATTRS = (
    "DB", "TASKS", "LOGS", "ROOT", "PROJECTS", "TARGETS",
    "ROLE_HOME", "ROLE_CONFIG_DIR", "BACKUP_MARKER", "WORKTREES",
    # Локальный слой моделей (SPEC 01M3009Y9AGGY6ZCFA7H1HJ1TD, требование
    # 6) — вне git и свой у каждого пульта: песочница обязана держать его
    # во временном каталоге, иначе тест писал бы в слой машины Оператора.
    # Сам каталог моделей (`config.MODELS`) в списке сознательно
    # отсутствует — он в git, всегда лежит рядом с кодом и от сценария к
    # сценарию не меняется (тот же довод, что у `TEMPLATES`).
    #
    # `ROLES` в списке тоже нет, но по ОБРАТНОЙ причине (SPEC
    # 01M3HP7RQEY0SBYNKQ902QD2CZ, требование 2): карта исполнителей от
    # сценария к сценарию как раз меняется, и настоящим файлом
    # репозитория она для тестов не остаётся ни на минуту — этот модуль
    # уводит `config.ROLES` на фикстуру НА ВЕСЬ ПРОЦЕСС при импорте (см.
    # `_SANDBOX_ROLES_PATH` ниже), а сценарию свою карту выдаёт
    # `TmpRootTest.use_role_map`. Место `ALL_CONFIG_ATTRS` — пути, чей
    # адрес песочница уводит в tmp-корень ТЕСТА; `ROLES` живёт в общем
    # каталоге фикстуры процесса, и его пришлось бы собирать до
    # `setUp`-времени.
    "MODELS_LOCAL",
)

# `runner.role_env` (SPEC 01M1RDCEF0JZ4AVQRE43JFH8TN, требования 1-3)
# резолвит объявленные манифестом инструменты РЕАЛЬНЫМ `shutil.which` при
# старте каждого шага роли — отсутствие любого из них останавливает шаг
# `OSError`'ом ещё до того, как код дойдёт до подменённого `spawn_agent`/
# `Popen`. Машина разработчика несёт `gh`/`claude` физически, раннер CI —
# не обязательно (ANSWER-2 Оператора: «на раннере GitHub нет исполняемых
# claude и gh»): десятки тестов, которым важно поведение шага С УЖЕ
# ПОДДЕЛЬНЫМ CLI (`FakeProc`/подмена `spawn_agent`), а не сам факт
# присутствия этих двух бинарей на машине прогона, иначе ложно падали бы
# на `OSError` до предмета своей проверки — ровно этот класс уводил
# `tests/test_step_cost.py`/`tests/test_step_refixation.py` в красный CI,
# будучи зелёным локально. `python3`/`git` — резолвятся по-настоящему
# (часть тестов реально исполняет git: пробы идентичности `role_env`);
# подмена PATH конкретным тестом (например `tests.test_multitarget.
# RoleEnvTest.test_role_path_is_built_from_declared_tools_not_copied`)
# по-прежнему валит резолвинг до `OSError` — стаб ниже маскирует только
# отсутствие `gh`/`claude` НА МАШИНЕ, не отсутствие инструмента в
# ПОДСУНУТОМ тестом PATH.
_REAL_WHICH = shutil.which


def _stub_which(name, *args, **kwargs):
    found = _REAL_WHICH(name, *args, **kwargs)
    if found is not None or name not in ("gh", "claude"):
        return found
    return f"/artel-test-stub-bin/{name}"


shutil.which = _stub_which

# Тот же класс риска, что и `_stub_which` выше, второй заход: `runner.
# role_env` (SPEC 01M1REVEZ1HESMJ7AFD5A9MEJ8, требование 4) теперь зовёт
# `stack.check_stack()` на КАЖДЫЙ вызов — а он, помимо новой венв-проверки,
# ещё и реально спавнит `git --version`/`gh --version`/`claude --version`
# субпроцессом и заведомо не найдёт согласованный `.artel/venv` во
# временном каталоге песочницы. До этой задачи `role_env()` вообще не знал
# о `check_stack()` — тесты, которые мокают `subprocess.Popen`/
# `subprocess.run` УЗКО под свой сценарий (например `tests.test_doctor.
# LiveSmokeTest`, ждущий РОВНО один спавн агента смоука), не были готовы к
# побочным субпроцессам ИЗНУТРИ `role_env()`.
#
# В отличие от `_stub_which` (переменная модуля, патчится РОВНО ОДИН РАЗ
# на весь процесс — `shutil.which` идемпотентна и не зависит от песочницы
# теста), `stack.check_stack` подменяется ЛОКАЛЬНО, per-instance, в
# `TmpRootTest.setUp()`, тем же приёмом, что и `ALL_CONFIG_ATTRS` ниже:
# модульная переменная от import time до import time одна на весь
# процесс — глобальная замена сломала бы `tests/test_stack.py`/
# `tests.test_multitarget.RoleEnvVenvInterpreterTest`, которым нужен
# РЕАЛЬНЫЙ `stack.check_stack()` и которые в ОДНОМ прогоне `unittest
# discover` делят процесс с файлами, импортирующими эту песочницу.
_STUB_STACK_CHECKS = tuple(
    stack.StackCheck(name, "ok", f"тестовая песочница: {name} не проверяется")
    for name in ("python", "git", "gh", "claude", "venv"))


def _stub_check_stack():
    return list(_STUB_STACK_CHECKS)


# Карта исполнителей и локальный слой моделей — ОДНА фикстура песочницы
# (SPEC 01M3HP7RQEY0SBYNKQ902QD2CZ, требования 2-3).
#
# До этой задачи карта песочницы ВЫВОДИЛАСЬ из боевого `roles.yaml` (его
# текст с дописанным `model_tier:`, у части песочниц — со снятым
# `provider:`), и штатная правка карты Оператором красила тесты, предмет
# которых — не карта: смена яруса роли analyst (a6da0abe) уронила
# `tests/test_stack_optional_tools.py` (откат d910c523), а перевод той же
# роли на провайдер Codex ронял `tests/test_analyst_role.py` отказом
# «модель роли не поддерживается CLI». Производная карта закрыть класс не
# может в принципе: текст боевого файла несёт и состав ролей, и их ярусы,
# то есть остаётся чувствительной к обеим крутилкам Оператора, а
# требование «исход не меняется при ДОБАВЛЕНИИ agent-роли» на ней
# невыполнимо.
#
# Поэтому карта здесь — ЛИТЕРАЛ ниже, а не чтение файла. Сценарий, которому
# нужно СВОЁ значение поля (ярус роли под тестом, провайдер, лишняя
# agent-роль), получает его параметром `role_map_fixture` — второго
# сборщика карты в `tests/` не заводится.
#
# Боевой `roles.yaml` остаётся предметом тестов, чей предмет он и есть
# (`tests/test_yaml_parsing.py`, `tests/test_roles_map_fixture.py::
# LiveRolesMapConsistencyTest`): они адресуют файл репозитория явно, а не
# через `config.ROLES`.

#: Ярус agent-ролей фикстуры. Имя яруса — из перечня `models.TIERS`, и
#: крутилкой Оператора оно не является: перечень ярусов живёт в коде.
FIXTURE_TIER = "strong"


def _fixture_tier_model() -> str:
    """Модель, которой шаблон локального слоя пульта называет
    `FIXTURE_TIER`.

    Из шаблона, а не литералом: литерал был бы ВТОРОЙ крутилкой «модель
    яруса по умолчанию» рядом с `models.LOCAL_TEMPLATE` — сменили модель
    шаблона и сняли прежнюю из каталога `models.yaml`, и каждый сценарий,
    зовущий фикстуру с `tiers=`, получил бы ярусы на модели, которой в
    каталоге нет, то есть покраснел бы строкой `model-<роль>` мимо своего
    предмета (REVIEW.md итерации 1, R1-F4). Тем же доводом и тем же
    способом модель яруса берёт планка этой задачи
    (`acceptance_tests/_util.py::template_tier_model`).
    """
    layer = models.local_template_layer()
    model = layer.tiers.get(FIXTURE_TIER)
    if not model:
        raise RuntimeError(
            f"шаблон локального слоя (models.LOCAL_TEMPLATE) не называет "
            f"модель ярусу {FIXTURE_TIER!r} — фикстуре карты негде взять "
            f"модель agent-ролей")
    return model


#: Модель, которой локальный слой фикстуры называет `FIXTURE_TIER`.
FIXTURE_TIER_MODEL = _fixture_tier_model()

#: Вторая модель каталога-фикстуры — та, которая сценарию нужна как
#: «КАКАЯ-НИБУДЬ ДРУГАЯ модель каталога» (шаг чужой модели, выборка по
#: `model=`). Имя заведомо не из боевого каталога: сценарий обязан
#: опираться на модель фикстуры, а не на соседа по `models.yaml`.
FIXTURE_OTHER_MODEL = "model-beta-fikstury"

#: Модель раздела `codex` каталога-фикстуры. Нужна там, где предмет —
#: ветка учёта по признаку `cost_from_cli` раздела (`spend.charge_step`),
#: а не конкретный идентификатор.
FIXTURE_CODEX_MODEL = "model-codex-fikstury"

#: Каталог моделей ФИКСТУРЫ (SPEC 01M3KE8ZJXFARS6KC441PCDCQV, требование
#: 4): тест, которому нужна «какая-нибудь модель каталога», берёт её
#: отсюда, а не из боевого `models.yaml` репозитория. Состав боевого
#: каталога — крутилка Оператора: он добавляет и снимает записи (28.09 —
#: сразу три записи и одно снятие), и тест, читающий его ради одного лишь
#: идентификатора, краснел бы от такой правки мимо своего предмета
#: (skills/test-authoring.md, «Окружение теста»).
#:
#: Раздел `claude` несёт модель яруса фикстуры (`FIXTURE_TIER_MODEL`):
#: локальный слой фикстуры ведёт на неё все ярусы, и без записи в
#: каталоге разрешение цепочки роли отказало бы ещё до предмета теста.
#: Признаки `cost_from_cli` разделов — те же, что у боевого каталога: по
#: ним `spend.charge_step` выбирает ветку учёта денег.
#:
#: Боевой каталог остаётся предметом проверки там, где он и есть предмет
#: (`tests/test_models.py::CatalogTest`, `tests/test_stack.py::
#: ModelCliVerdictTest::test_catalog_carries_the_incident_entry`) — им
#: этот каталог не подставляется, и `config.MODELS` процессно НЕ
#: подменяется (в отличие от `ROLES`/`MODELS_LOCAL` выше): подмена на
#: весь процесс сняла бы с боевого каталога ровно ту сверку состава,
#: ради которой он литералом и сверяется.
CATALOG_FIXTURE_TEXT = f"""\
# Каталог моделей ФИКСТУРЫ тестов (tests/sandbox.py::
# CATALOG_FIXTURE_TEXT) — не боевой models.yaml пульта.
providers:
  claude:
    cli: claude
    min_cli_version: 1.0.0
    cost_from_cli: true
    models:
      {FIXTURE_TIER_MODEL}:
        min_cli_version: 1.0.0
        status: supported
        list_price_usd_per_mtok:
          input: 5.0
          output: 25.0
          cache_write: 6.25
          cache_read: 0.50
        price_date: 2026-09-20
      {FIXTURE_OTHER_MODEL}:
        min_cli_version: 1.0.0
        status: supported
        list_price_usd_per_mtok:
          input: 1.5
          output: 9.0
          cache_write: 1.75
          cache_read: 0.15
        price_date: 2026-09-20
  codex:
    cli: codex
    min_cli_version: 0.155.1
    cost_from_cli: false
    models:
      {FIXTURE_CODEX_MODEL}:
        min_cli_version: 0.155.1
        status: experimental
        list_price_usd_per_mtok:
          input: 2.0
          output: 12.0
          cache_write: 2.5
          cache_read: 0.20
        price_date: 2026-09-20
"""

#: Слот keychain и общий fallback — те же имена, что у пульта: их читает
#: `roles.token_slots`, а подмена keychain в песочницах идёт по слоту.
FIXTURE_TOKEN_FALLBACK = "artel-token"

#: Записи карты исполнителей фикстуры в порядке файла. Имена ролей и их
#: скилы — сегодняшние: скилы читаются с диска (`brief.skills_text` ищет
#: `skills/<имя>.md`), а имена ролей знает FSM пульта, поэтому выдумывать
#: здесь свои значило бы поменять предмет десяткам сценариев. Крутилки
#: Оператора (`provider:`, `model_tier:`, состав ролей) — наоборот,
#: зафиксированы: ровно от них исход теста и не должен зависеть.
FIXTURE_ROLES = {
    "orchestrator": {"executor": "system",
                     "token_slot": "artel-orchestrator"},
    "analyst": {"executor": "agent", "token_slot": "artel-analyst",
                "skills": ["conventions-core", "escalation-rules",
                           "spec-authoring"],
                "model_tier": FIXTURE_TIER},
    "test_author": {"executor": "agent", "token_slot": "artel-test-author",
                    "skills": ["conventions-core", "escalation-rules",
                               "test-authoring"],
                    "model_tier": FIXTURE_TIER},
    "developer": {"executor": "agent", "token_slot": "artel-developer",
                  "skills": ["conventions-core", "escalation-rules",
                             "coding-standards"],
                  "model_tier": FIXTURE_TIER},
    "reviewer": {"executor": "agent", "token_slot": "artel-reviewer",
                 "skills": ["conventions-core", "escalation-rules",
                            "review-checklist"],
                 "model_tier": FIXTURE_TIER},
    # Аудитор SPEC (SPEC 01M4MQAGRWMWR0GFDM9086P3TD): агентская роль
    # состояния `spec_audit`. Скил `spec-audit` боевой карты здесь не назван:
    # его файл едет приложением PLAN, а песочницы, копирующие `skills/`
    # репозитория, не должны зависеть от того, наложено ли оно.
    "spec_auditor": {"executor": "agent", "token_slot": "artel-spec-auditor",
                     "skills": ["conventions-core", "escalation-rules"],
                     "model_tier": FIXTURE_TIER},
    "verifier": {"executor": "none", "token_slot": "artel-verifier"},
}

RoleMapFixture = namedtuple("RoleMapFixture", "roles_text local_text")


def _fixture_role_block(name: str, fields: dict) -> str:
    """Одна запись раздела `roles:`. Поле со значением `None` не
    печатается — так параметр `roles` СНИМАЕТ поле («ярус не задан» и
    подобные сценарии отказа)."""
    lines = [f"  {name}:\n"]
    for key, value in fields.items():
        if value is None:
            continue
        if isinstance(value, (list, tuple)):
            value = "[" + ", ".join(value) + "]"
        lines.append(f"    {key}: {value}\n")
    return "".join(lines)


def role_map_fixture(roles: dict = None, tiers: dict = None,
                     allow_experimental=()) -> RoleMapFixture:
    """Карта исполнителей и локальный слой моделей ОДНОЙ фикстурой (SPEC
    01M3HP7RQEY0SBYNKQ902QD2CZ, требование 3) — единственный сборщик того
    и другого в `tests/`.

    Ни одно значение не читается из боевых файлов пульта: исход теста,
    предмет которого не карта ролей, не меняется ни при какой допустимой
    правке `provider:`/`model_tier:`/`skills:`/`token_slot:` и ни при
    каком составе ролей в `roles.yaml`.

    - `roles` — `{роль: {поле: значение}}` поверх `FIXTURE_ROLES`:
      значение `None` снимает поле, роль вне фикстуры ДОБАВЛЯЕТСЯ в
      карту (сценарий «в карту пришла ещё одна agent-роль»);
    - `tiers` — `{ярус: модель}` поверх «каждый ярус `models.TIERS` ->
      `FIXTURE_TIER_MODEL`»;
    - `allow_experimental` — модели, которым слой даёт явное разрешение.

    Без `tiers`/`allow_experimental` слой отдаётся ровно тем шаблоном,
    который кладут `init` и `doctor --fix` (`models.local_template_text`):
    это конфигурация настоящего пульта, а не подделка, и повторять её
    здесь литералом значило бы завести вторую крутилку ярусов, которая
    разошлась бы с шаблоном на первой же правке. С `tiers=` модель
    неназванных ярусов берётся из того же шаблона
    (`FIXTURE_TIER_MODEL`) — по тому же доводу.
    """
    entries = {name: dict(fields) for name, fields in FIXTURE_ROLES.items()}
    for name, override in (roles or {}).items():
        entries.setdefault(name, {}).update(override)
    roles_text = (
        "# Карта исполнителей ФИКСТУРЫ тестов (tests/sandbox.py::\n"
        "# role_map_fixture) — не боевой roles.yaml пульта.\n"
        "roles:\n"
        + "".join(_fixture_role_block(name, fields)
                  for name, fields in entries.items())
        + f"token_fallback: {FIXTURE_TOKEN_FALLBACK}\n")
    if not tiers and not allow_experimental:
        return RoleMapFixture(roles_text, models.local_template_text())
    named = dict.fromkeys(models.TIERS, FIXTURE_TIER_MODEL)
    named.update(tiers or {})
    local_text = "tiers:\n" + "".join(f"  {tier}: {model}\n"
                                      for tier, model in named.items())
    if allow_experimental:
        local_text += "allow_experimental:\n" + "".join(
            f"  {model}: true\n" for model in allow_experimental)
    return RoleMapFixture(roles_text, local_text)


def _restore_file(path: Path, text) -> None:
    """Вернуть файлу прежнее содержимое; `text is None` — файла не было,
    значит его и не должно остаться."""
    if text is None:
        path.unlink(missing_ok=True)
    else:
        path.write_text(text, encoding="utf-8")


#: Текст карты исполнителей фикстуры по умолчанию — им же песочница
#: адресует `config.ROLES` на весь процесс (ниже).
SANDBOX_ROLES_TEXT = role_map_fixture().roles_text

# Конфигурация ролей и моделей на ВЕСЬ процесс тестов — тот же приём, что
# `_stub_which` выше (модульная переменная, ставится один раз при
# импорте): песочницы, заводящие свои патчи `config` поимённо
# (`tests/test_invariants.py::FsmTest` с НАСТОЯЩИМ `config.ROOT`), не
# знают ни о локальном слое моделей, ни о карте исполнителей — и
# отказывали бы на шаге роли по состоянию файлов вне их предмета.
#
# Локальный слой уводится сюда ВСЕГДА: `.artel/models.yaml` настоящего
# пульта — рабочая конфигурация Оператора, тестам нечего в ней читать и
# тем более писать. Карта исполнителей — тоже всегда (SPEC
# 01M3HP7RQEY0SBYNKQ902QD2CZ, требование 2): `roles.yaml` — защищённый
# путь, Оператор правит его отдельным MR без прогона этих файлов.
_SANDBOX_CONFIG_DIR = Path(tempfile.mkdtemp(prefix="artel-tests-models-"))
atexit.register(shutil.rmtree, _SANDBOX_CONFIG_DIR, ignore_errors=True)

_SANDBOX_ROLES_PATH = _SANDBOX_CONFIG_DIR / "roles.yaml"
_SANDBOX_ROLES_PATH.write_text(SANDBOX_ROLES_TEXT, encoding="utf-8")
config.ROLES = _SANDBOX_ROLES_PATH

config.MODELS_LOCAL = _SANDBOX_CONFIG_DIR / "models.yaml"
config.MODELS_LOCAL.write_text(role_map_fixture().local_text,
                               encoding="utf-8")
# Место шаблонов байткода интерпретатора (SPEC 01M6ZEMZB8Q1PKRXMJBJSTPR7T,
# требование 2; мандат ANSWER-1) — тоже песочница процесса: и константа
# `config`, и переменная окружения, которую наследуют дочерние `artel.py`
# и вложенные pytest. Место по умолчанию машины тесты не трогают.
config.PYCACHE_TEMPLATES_DIR = str(_SANDBOX_CONFIG_DIR / "pycache-templates")
os.environ[config.PYCACHE_TEMPLATES_ENV] = config.PYCACHE_TEMPLATES_DIR
# Наблюдение неослабления гоняет настоящий pytest на каждом изменённом
# методе перехода `in_dev -> verifying`; существующие тесты гейта считают
# запуски и записи журнала без него (SPEC 01M4NZ5W9ZTKGTW7DGZQGMP2GP,
# требование 7) — тесты наблюдения включают флаг сами.
config.TWO_SIDED_OBSERVATION = False


def capture(fn, *args) -> str:
    buf = io.StringIO()
    with redirect_stdout(buf):
        fn(*args)
    return buf.getvalue()


def event(**fields) -> str:
    """Строка потока `--output-format stream-json` (SPEC
    01M2DC6SQVSANMECXPDZJDP75D, R8): байт-в-байт совпадала в
    `tests/test_agent_log.py` и `tests/test_step_cost.py` — оба теперь
    импортируют её отсюда вместо собственной копии."""
    return json.dumps(fields, ensure_ascii=False) + "\n"


class TimeWithSleep:
    """Заместитель ссылки модуля пульта на `time` (SPEC
    01M443HPZBMJGCHVGV4JQN88RS): подменён только `sleep`, остальное
    читается из настоящего `time` в момент обращения — глобальная подмена
    `time.monotonic`/`time.time` теста видна и через заместитель.

    Подмена `time.sleep` модуля `time` целиком ловит и паузы стандартной
    библиотеки — `subprocess.Popen._wait` опрашивает живой дочерний процесс
    паузами `time.sleep`, и счётчик пауз теста растёт случайно."""

    def __init__(self, sleep):
        self.sleep = sleep

    def __getattr__(self, name):
        return getattr(time, name)


def patch_sleep(module, sleep):
    """Пауза `sleep` только там, где её зовёт `module`: ссылка модуля на
    `time` подменяется `TimeWithSleep` (патчер `mock.patch.object`)."""
    return mock.patch.object(module, "time", TimeWithSleep(sleep))


def patch_retry_pause(pauses: list):
    """Пауза повтора агента (`runner._run_attempts`) без сна (SPEC
    01M48WR0HKZW8KJCBWDZTFC4ZY, ревизия тестов TR-1): длительность каждой
    паузы дописывается в `pauses`, настоящий `time.sleep` не зовётся.

    Неуспешная попытка агента в песочнице иначе ждёт
    `RETRY_BACKOFF_SEC * 2 ** (attempt - 1)` или
    `TRANSIENT_SYSTEM_BACKOFF_SEC` — двенадцать самых медленных тестов
    набора почти целиком спали в этой паузе. Значения `config` не
    трогаются: тест, подменивший сон `runner` сам, видит прежние паузы."""
    return patch_sleep(runner, pauses.append)


# Модули пульта с паузой `time.sleep` — импортируются до обхода
# `sys.modules`, чтобы ленивый импорт внутри команды не оставил модуль с
# настоящей паузой.
_PULT_SLEEP_MODULES = (
    "orchestrator.acceptance", "orchestrator.auto", "orchestrator.doctor.leases",
    "orchestrator.fsm_merge_gate", "orchestrator.liveness",
    "orchestrator.merge_queue", "orchestrator.pause", "orchestrator.runner",
    "orchestrator.watch",
)


def patch_pult_sleep(sleep) -> ExitStack:
    """`patch_sleep` у каждого модуля пульта, чья ссылка `time` — модуль
    `time`: для сценариев, где паузу зовут несколько модулей пульта.

    Подмены наложены уже при вызове; снимает их `close()` возвращённого
    `ExitStack` — `with patch_pult_sleep(f):` или
    `self.addCleanup(patch_pult_sleep(f).close)`.

    Модуль, чья ссылка `time` уже заместитель (умолчание `TmpRootTest` —
    `patch_retry_pause`), подменяется поверх: иначе пауза `runner`
    прошла бы мимо `f`."""
    for name in _PULT_SLEEP_MODULES:
        importlib.import_module(name)
    stack = ExitStack()
    for name, module in sorted(sys.modules.items()):
        module_time = getattr(module, "time", None)
        if ((name == "orchestrator" or name.startswith("orchestrator."))
                and (module_time is time
                     or isinstance(module_time, TimeWithSleep))):
            stack.enter_context(patch_sleep(module, sleep))
    return stack


class PollGate:
    """Пауза цикла опроса пульта под шагами теста (SPEC
    01M4G8MNEPECNX1TCEDW4T4RPX, требование 3): `sleep` — подмена паузы
    модуля (`patch_sleep(module, gate.sleep)`), цикл в своём потоке.

    Цикл после каждой итерации встаёт на паузе и ждёт, пока тест не
    разрешит следующую (`step`); тест ждёт не срок по часам, а событие —
    конец итерации. Под нагрузкой итерация длится сколько угодно, но
    число итераций между проверками теста то же, что задумано: «не
    дождались за N итераций» вместо «не дождались за N секунд».

    `finish` — поток цикла завершился (зовётся из его `finally`): шаг теста
    больше не ждёт. `release` — пауза больше не держит цикл (уборка
    теста: цикл должен дойти до своей проверки остановки)."""

    def __init__(self):
        self._cond = threading.Condition()
        self.polls = 0
        self._passes = 0
        self._parked = False
        self._released = False
        self._finished = False

    def sleep(self, _seconds) -> None:
        with self._cond:
            self.polls += 1
            self._parked = True
            self._cond.notify_all()
            while not self._released and self._passes == 0:
                self._cond.wait()
            if self._passes:
                self._passes -= 1
            self._parked = False

    def step(self, count: int = 1) -> bool:
        """`count` итераций цикла сверх уже начатой; `False` — цикл
        завершился раньше. Возврат — когда цикл стоит на паузе: его
        вывод до следующего `step` не меняется."""
        with self._cond:
            for _ in range(count):
                while not (self._parked or self._finished):
                    self._cond.wait()
                if self._finished:
                    return False
                target = self.polls + 1
                self._passes += 1
                self._cond.notify_all()
                while not (self._finished
                           or (self._parked and self.polls >= target)):
                    self._cond.wait()
                if self.polls < target:
                    return False
        return True

    def finish(self) -> None:
        with self._cond:
            self._finished = True
            self._cond.notify_all()

    def release(self) -> None:
        with self._cond:
            self._released = True
            self._cond.notify_all()


def wait_processes_gone(pids, alive, polls: int = 100,
                        pause: float = 0.1) -> bool:
    """Ждёт завершения процессов `pids` (`alive(pid)` — жив ли): не больше
    `polls` проверок с паузой `pause`. Уборка тестов, чьи процессы
    отпускаются файлом-стопом: события их смерти, на которое можно ждать,
    у чужих (не дочерних) процессов нет — остаётся пауза, и она здесь, в
    помощнике песочницы (SPEC 01M4G8MNEPECNX1TCEDW4T4RPX, требование 1)."""
    for _ in range(polls):
        if not any(alive(pid) for pid in pids):
            return True
        time.sleep(pause)
    return not any(alive(pid) for pid in pids)


# Системный временный каталог процесса прогона — снимок при импорте
# песочницы, до подмен `tempfile.tempdir` отдельными тестами.
_SYSTEM_TEMP = Path(tempfile.gettempdir()).resolve()


class TempfileInTestRoot:
    """Заместитель ссылки `orchestrator.doctor.orphans` на `tempfile` (SPEC
    01M4G8MNEPECNX1TCEDW4T4RPX, требование 5): уборка сирот, запущенная
    тестом, обходит не системный временный каталог процесса, а свой
    каталог теста.

    Системный каталог общий для всех процессов xdist: `doctor --fix` одного
    теста удалял там каталоги `artel-canary-*` канарейки, которую в тот же
    момент заводил тест другого процесса («canary: origin-заглушка не
    создана: could not lock config file»). Тест, сам уведший
    `tempfile.tempdir` в свой корень, видит его как есть."""

    def __init__(self, testcase: unittest.TestCase):
        self._testcase = testcase
        self._root = None

    def gettempdir(self) -> str:
        current = tempfile.gettempdir()
        if Path(current).resolve() != _SYSTEM_TEMP:
            return current
        if self._root is None:
            self._root = Path(tempfile.mkdtemp(prefix="artel-test-orphans-"))
            self._testcase.addCleanup(shutil.rmtree, self._root, True)
        return str(self._root)

    def __getattr__(self, name):
        return getattr(tempfile, name)


def isolate_orphan_sweep(testcase: unittest.TestCase) -> None:
    """Уборка сирот `doctor` в тесте `testcase` — в его собственном
    временном каталоге (`TempfileInTestRoot`) до конца теста."""
    orphans = importlib.import_module("orchestrator.doctor.orphans")
    patcher = mock.patch.object(orphans, "tempfile", TempfileInTestRoot(testcase))
    patcher.start()
    testcase.addCleanup(patcher.stop)


def isolate_prune_temp(testcase: unittest.TestCase) -> None:
    """Временные каталоги-сироты `prune` в тесте `testcase` — в его
    собственном временном каталоге (`TempfileInTestRoot`) до конца теста:
    `prune --execute` теста не удаляет каталоги живых процессов машины
    (SPEC 01M8WG325FWBP9V8XV1RG0BG15, требование 7)."""
    prune = importlib.import_module("orchestrator.prune")
    patcher = mock.patch.object(prune, "tempfile", TempfileInTestRoot(testcase))
    patcher.start()
    testcase.addCleanup(patcher.stop)


def fake_keychain_token(slot: str) -> str:
    """Подмена `keychain.token` песочницы (SPEC 01M545EDTHS47HSB59AKC1EZ9C,
    требование 9, AC-16): тестовый токен, производный от имени слота, без
    запуска `security` — ни один тест не читает настоящую связку ключей."""
    return f"test-token-{slot}"


# Транспорт адаптера GitLab до подмен тестами — снимок при импорте песочницы.
_GITLAB_TRANSPORT = gitlab_adapter.transport


def refused_gitlab_transport(method, url, headers, body, timeout):
    """Транспорт `gitlab_adapter` песочницы (SPEC 01M5WCXBR9K8CN586W1AP3ZN6Q,
    требование 5): в сеть не ходит, отвечает отказом соединения — адаптер
    превращает его в именованную причину «сеть недоступна»."""
    raise urllib.error.URLError(ConnectionRefusedError(
        errno.ECONNREFUSED, "песочница тестов: живой HTTP к GitLab запрещён"))


def isolate_keychain_and_role(testcase: unittest.TestCase) -> None:
    """Слот связки ключей — `fake_keychain_token`; признак процесса роли
    (`runner.in_role_environment`) снят: `ARTEL_ROLE` убран, `HOME`, равный
    дому роли, заменён временным каталогом теста (SPEC
    01M545EDTHS47HSB59AKC1EZ9C, требование 9). Тест, которому нужен процесс
    роли, выставляет признак сам. Зовётся после подмены путей `config`:
    дом роли — `config.ROLE_HOME` песочницы.

    Транспорт `gitlab_adapter` — `refused_gitlab_transport` (SPEC
    01M5WCXBR9K8CN586W1AP3ZN6Q, требование 5): токен песочницы непуст, и
    без подмены запрос адаптера ушёл бы в сеть. Транспорт, который тест
    подменил раньше песочницы (фикстура, запрошенная до неё), не
    перекрывается; подмена теста после песочницы перекрывает её сама."""
    patcher = mock.patch.object(keychain, "token", fake_keychain_token)
    patcher.start()
    testcase.addCleanup(patcher.stop)
    if gitlab_adapter.transport is _GITLAB_TRANSPORT:
        transport = mock.patch.object(gitlab_adapter, "transport",
                                      refused_gitlab_transport)
        transport.start()
        testcase.addCleanup(transport.stop)
    env = mock.patch.dict(os.environ)
    env.start()
    testcase.addCleanup(env.stop)
    os.environ.pop(config.ARTEL_ROLE_ENV, None)
    if runner.in_role_environment():
        home = tempfile.mkdtemp(prefix="artel-operator-home-")
        testcase.addCleanup(shutil.rmtree, home, ignore_errors=True)
        os.environ["HOME"] = home


class TmpDirTest(unittest.TestCase):
    """Временный каталог без песочницы `config` — только `self.tdir`
    (SPEC 01M2DC6SQVSANMECXPDZJDP75D, R8): тело `setUp` байт-в-байт
    повторялось в `tests/test_acceptance_collect.py`,
    `tests/test_acceptance_tests_flow.py` (дважды) и
    `tests/test_id_format_guard.py`."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tdir = Path(tmp.name)


def isolate_pult_db(testcase: unittest.TestCase) -> Path:
    """`config.DB` теста — путь во временном каталоге (файла нет) до конца
    теста (SPEC 01M4FYTB8QWJNHYCP35K8QC4E3, требование 3): без подмены тест
    читает `.artel/state.db` корня дерева прогона — 09.10 пустой файл там
    дважды подряд красил одни и те же тесты приёмки."""
    tmp = tempfile.TemporaryDirectory()
    testcase.addCleanup(tmp.cleanup)
    db = Path(tmp.name) / ".artel" / "state.db"
    patcher = mock.patch.object(config, "DB", db)
    patcher.start()
    testcase.addCleanup(patcher.stop)
    return db


class TmpPlanPathTest(unittest.TestCase):
    """Временный каталог + путь будущего `PLAN.md` в нём, файл ещё не
    создан (SPEC 01M2DC6SQVSANMECXPDZJDP75D, R8): тело `setUp` байт-в-байт
    повторялось в `tests/test_guard_schema.py` и
    `tests/test_yaml_parsing.py`."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "PLAN.md"


def resilient_tmp_cleanup(tmp: tempfile.TemporaryDirectory) -> None:
    """Устойчивая уборка временной git-песочницы (SPEC T083, требование 1).

    `tmp.cleanup()` на некоторых CI-раннерах изредка падает `OSError:
    [Errno 39] Directory not empty` при удалении `.git` — гонка ФС между
    записью git-объекта и `rmtree` того же каталога уже ПОСЛЕ того, как
    сценарий теста отработал (ран post-merge T038, 26.08 — раннер Linux,
    где `ENOTEMPTY == 39`; на macOS то же условие ОС отдаёт `errno.
    ENOTEMPTY == 66` — сверяемся с обоими числами, не только с локальным
    `errno.ENOTEMPTY`). Повтор `cleanup()` почти всегда проходит:
    `TemporaryDirectory.cleanup()` заново зовёт `rmtree`, пока каталог
    физически существует. Финальный `shutil.rmtree(ignore_errors=True)` —
    страховка на случай, если гонка не улеглась за отведённые попытки, не
    маскировка другой причины: `OSError` с иным `errno` пробрасывается
    сразу, без глотания."""
    retryable = {39, errno.ENOTEMPTY}
    for _ in range(2):
        try:
            tmp.cleanup()
            return
        except OSError as exc:
            if exc.errno not in retryable:
                raise
    shutil.rmtree(tmp.name, ignore_errors=True)


def seed_developer_brief_fixtures(root: Path) -> None:
    """Синтетические `docs/codebase-map.md`/`CLAUDE.md` в `root` (T028):
    бриф роли developer/analyst (`orchestrator/brief.py`) читает оба из
    `config.ROOT` — без них шаг падает ENOENT ещё до сценария, который
    песочница проверяет. Тот же приём, что уже был у `tests/test_doctor.py`
    `_DoctorTmpRootTest.setUp` до этой задачи (SPEC T049 добавила
    сканирование `config.ROOT` холодным стартом и туда, где раньше он
    оставался непропатченным реальным деревом пульта, — остальные
    песочницы, гоняющие `cmd_run` роли developer/analyst, этот же
    минимум теперь заводят себе явно, а не получают его случайно от
    реального ROOT)."""
    (root / "docs").mkdir(parents=True, exist_ok=True)
    (root / "docs" / "codebase-map.md").write_text(
        "---\nbuilt_at_sha: 0000000000000000000000000000000000000000\n"
        "---\n\n# Карта\n", encoding="utf-8")
    (root / "CLAUDE.md").write_text("# Конвенции\n", encoding="utf-8")


def sync_spec_from_worktree(task_id: str) -> None:
    """Кладёт SPEC.md задачи на диск `config.TASKS/<id>/` (легаси-путь
    чтения брифа разработчика в лёгких песочницах без настоящего git).

    A7 (generic-путь заведения, AC-5): `cmd_new` коммитит SPEC.md в
    АРТЕФАКТНУЮ ВЕТКУ пульта плотницки (`artifact_branch.commit_files`),
    не на диск и не в worktree — в лёгкой песочнице (`fake_git`/`SpyRun`
    без реального git) эта плотницкая запись ничего не пишет по-настоящему
    (нет `.git` дерева, которое реально принять коммит), так что
    содержимого ветки взять неоткуда. `brief._developer_spec_text` (через
    `artifact_source.resolve`, `foreign=True` теперь для ЛЮБОГО target)
    без диска падает `FileNotFoundError`/именованным отказом — здесь
    кладётся тот же шаблон, который РЕАЛЬНО закоммитил бы `cmd_new`
    (`templates/SPEC.md` с подстановкой `TASK_ID`), в паре с патчем
    `gitcmd.show`/`gitcmd.ls_tree_files` на `disk_backed_show`/
    `disk_backed_ls_tree_files` (см. их докстринги) — вместе они делают
    диск `config.TASKS` источником истины для чтения FSM/брифа в этих
    песочницах, тем же приёмом, что уже несёт `tests.test_invariants.
    FsmTest`/`tests.test_auto_cycle.AutoCycleTest`.
    """
    template = (config.TEMPLATES / "SPEC.md").read_text(encoding="utf-8")
    text = template.replace("TASK_ID", task_id)
    dest_dir = config.TASKS / task_id
    dest_dir.mkdir(parents=True, exist_ok=True)
    (dest_dir / "SPEC.md").write_text(text, encoding="utf-8")


def capture_new_task_id(fn, *args) -> tuple:
    """(текст stdout, возвращённое значение) — `capture()` отбрасывает
    возврат вызываемого; тестам, читавшим id задачи из `catalog.cmd_new`
    буквальным `"T001"` (SPEC T094, требование 2: id — ULID, не
    предсказуемая строка), нужен и печатаемый текст, и сам id."""
    buf = io.StringIO()
    with redirect_stdout(buf):
        result = fn(*args)
    return buf.getvalue(), result


def _tasks_relative_path(rel: str):
    """`config.TASKS / <rel без ведущего "tasks/">` — НЕ `config.ROOT /
    rel`: `config.ROOT` в `tests.test_invariants.FsmTest` временно
    подменяется НА ВРЕМЯ САМОГО вызова `fsm.cmd_approve` (`approve_with_
    isolated_root`, изоляция генерации карты/RETRO от реального дерева
    пульта) — `disk_backed_show`, вычисляющий путь от `config.ROOT` в
    момент чтения, получил бы чужой синтетический каталог без tasks/<id>/
    вовсе. `config.TASKS` — независимый атрибут `orchestrator/config.py`
    (посчитан один раз при импорте, `ROOT / "tasks"`), которого эта
    подмена не касается — стабильный путь для всей жизни процесса."""
    from orchestrator import config
    from pathlib import PurePosixPath
    parts = PurePosixPath(rel).parts
    assert parts and parts[0] == "tasks", f"неожиданный rel: {rel!r}"
    return config.TASKS.joinpath(*parts[1:])


def disk_backed_show(branch: str, rel: str, *, repo=None) -> tuple:
    """Замена `gitcmd.show` (A7 + tasks/01M1K7KP0D8ZKRM9KTE75DCCYR): `rel`
    либо `tasks/<id>/<файл>` (артефакт задачи — соглашение `fsm.py`/
    `brief.py`/`fsm_advance.py`, `artifact_source.resolve` теперь всегда
    `foreign=True`), либо `skills/<файл>.md`/`CLAUDE.md` (правило системы,
    читается с ГОЛОВЫ `main` — `brief.skills_text`/`brief.
    _main_branch_text`, AC-1/AC-2). Без этой подмены оба чтения ушли бы в
    `gitcmd.git`, заглушенный в этих песочницах (генерику или вовсе не
    исполняемый). Ветка (`branch`) не участвует: песочницы, которые сюда
    попадают, ведут ровно ОДИН источник истины на каждый вид `rel` — диск
    `config.TASKS` для артефактов задачи (`_tasks_relative_path`), диск
    `config.ROOT` для правил системы (тот же корень, где песочница уже
    сеет `skills/`/`CLAUDE.md`, см. `seed_developer_brief_fixtures`) —
    git branch не заводят. `repo` (клон внешнего проекта, где живёт ссылка
    документов его задач, ADR-0021 п.3) не участвует по той же причине."""
    path = _tasks_relative_path(rel) if rel.startswith("tasks/") \
        else config.ROOT / rel
    try:
        return path.read_text(encoding="utf-8"), ""
    except FileNotFoundError:
        return None, "файла нет на диске"
    except UnicodeDecodeError as exc:
        # Тот же приём деградации, что и настоящий `gitcmd.show`: файл с
        # непрочитанными байтами — именованный отказ, не трейсбек.
        return None, f"не прочитан: {exc}"
    except OSError as exc:
        return None, str(exc)


def disk_backed_ls_tree_files(branch: str, rel_dir: str, *,
                              repo=None) -> list | None:
    """Замена `gitcmd.ls_tree_files` — тот же приём, что `disk_backed_show`
    выше: список файлов `config.TASKS/...` с диска, ветка и `repo` не
    участвуют.

    `rel_dir` — не обязательно каталог: настоящий `git ls-tree -- <path>`
    принимает и файловый pathspec (существующие вызывающие места, напр.
    `fsm_advance.spec_writing`, зовут его так же для проверки наличия
    ОДНОГО файла, `tasks/<id>/QUESTIONS.md`) — файл возвращает список из
    одного элемента, каталог — список файлов под ним, ничего из двух не
    существует — пустой список (не `None`: тот вырожденный случай «git не
    ответил», не «пусто»)."""
    path = _tasks_relative_path(rel_dir)
    if path.is_file():
        return [rel_dir]
    if not path.is_dir():
        return []
    return sorted(
        f"{rel_dir.rstrip('/')}/{p.relative_to(path).as_posix()}"
        for p in path.rglob("*") if p.is_file())


def fake_git_for(responses: dict) -> callable:
    """Параметризуемая заглушка `gitcmd.git`: подкоманда (первый позиционный
    аргумент вызова) ищется в `responses` и отвечает фиксированным
    `(returncode, stdout, stderr)`; всё остальное — чисто (rc=0, пустой
    вывод), без git-идентичности и отказа `rev-parse --verify`, которые
    несёт `fake_git` (эти сценарии — сверка свежести карты/её регенерация
    в tests/test_brief.py — идентичности и веток не касаются)."""
    def fake(*args: str) -> subprocess.CompletedProcess:
        args = strip_dash_c(args)
        if args and args[0] in responses:
            rc, out, err = responses[args[0]]
            return subprocess.CompletedProcess(list(args), rc, out, err)
        return subprocess.CompletedProcess(list(args), 0, "", "")
    return fake


class FakeStream:
    """Пайп процесса: отдаёт заготовленные строки, помнит своё закрытие."""

    def __init__(self, lines):
        self.lines = iter(lines)
        self.closed = False

    def __iter__(self):
        return self

    def __next__(self) -> str:
        return next(self.lines)

    def close(self) -> None:
        self.closed = True


class FakeProc:
    """Процесс агента: отдаёт заготовленные строки, wait() — сразу rc."""

    def __init__(self, lines, returncode: int = 0):
        self.stdout = FakeStream(lines)
        self.returncode = returncode

    def wait(self, timeout=None) -> int:
        return self.returncode


_REAL_RUN = subprocess.run
_REAL_POPEN = subprocess.Popen

# Сетевые git-подкоманды (SPEC 01M1QHQ277PQQA894X97RVEX9Y, требование 1) —
# единственные, которые реально обращаются наружу; остальные (init/add/
# commit/status/remote/fsck/...) работают только с локальным репозиторием.
_NETWORK_GIT_SUBCOMMANDS = ("fetch", "push", "ls-remote", "clone")
# Хосты, которые НЕ считаются сетью для http(s)-адреса — точное сравнение
# всей хост-части, не префикс (`127.0.0.1.evil.example` — DNS-имя, не
# loopback, несмотря на общий префикс с исключённым `127.0.0.1`).
_LOCAL_LOOPBACK_HOSTS = ("localhost", "127.0.0.1")


def _is_local_git_address(address: str) -> bool:
    """Локальный адрес — `file://`, абсолютный путь или голое имя
    настроенного remote'а (например `origin`: git резолвит его САМ из
    локального конфига репозитория, здесь это не URL и не адрес вовсе —
    так адресуют локальные bare-фикстуры T048/T053, AC-2). Сеть — только
    `http(s)://` с хостом, отличным от `localhost`/`127.0.0.1`.

    Решает по ФОРМЕ адреса (текстовый префикс/хост), не резолвит его:
    AC-9 требует отказа быстрее секунды и без обращения к резолверу даже
    при подменённом `socket.getaddrinfo`."""
    if address.startswith("file://") or address.startswith("/"):
        return True
    if address.startswith("http://") or address.startswith("https://"):
        from urllib.parse import urlsplit
        return urlsplit(address).hostname in _LOCAL_LOOPBACK_HOSTS
    return True


def _network_git_command_denial(cmd, want_text: bool):
    """`CompletedProcess` именованного отказа (SPEC 01M1QHQ277PQQA894X97RVEX9Y,
    AC-1), если `cmd` — сетевая git-команда (`fetch`/`push`/`ls-remote`/
    `clone`, сквозь ведущие `-C <путь>` — тот же пропуск, что `SpyRun.
    git_subcommands`) с адресом, который не является локальным путём;
    `None` — команда не сетевая, адрес не найден или локален (AC-2:
    перехватывать нечего, вызывающий код зовёт настоящий git как раньше)."""
    if not cmd or cmd[0] != "git":
        return None
    i = 1
    while i + 1 < len(cmd) and cmd[i] == "-C":
        i += 2
    if i >= len(cmd) or cmd[i] not in _NETWORK_GIT_SUBCOMMANDS:
        return None
    subcommand = cmd[i]
    address = next((a for a in cmd[i + 1:] if not a.startswith("-")), None)
    if address is None or _is_local_git_address(address):
        return None
    message = f"сеть в тестах запрещена: {subcommand} {address}"
    empty = "" if want_text else b""
    stderr = message if want_text else message.encode()
    return subprocess.CompletedProcess(list(cmd), 1, empty, stderr)


def network_guarded_real_run(cmd, *args, **kwargs) -> subprocess.CompletedProcess:
    """Настоящий `subprocess.run`, но с именованным отказом сетевых
    git-команд (см. `_network_git_command_denial`) — единая точка для
    песочниц, которым нужен НАСТОЯЩИЙ git целиком (не фейковые плотницкие
    примитивы `SpyRun`), но не сеть: `tests/test_git_fixation.py::
    _GitFixationTmpRootTest` патчит этой функцией `gitcmd.subprocess.run`
    вместо сырого модульного `subprocess.run` (SPEC
    01M1QHQ277PQQA894X97RVEX9Y, «Контекст»: без неё DNS-адрес фикстуры
    target'а там уходил в реальный fetch и висел на резолвере)."""
    want_text = bool(kwargs.get("text") or kwargs.get("universal_newlines")
                     or kwargs.get("encoding"))
    denial = _network_git_command_denial(cmd, want_text)
    if denial is not None:
        return denial
    return _REAL_RUN(cmd, *args, **kwargs)


def is_claude_call(argv) -> bool:
    """`argv` — вызов CLI роли, а не `git`/`python3` в том же моке: сверка
    по БАЗОВОМУ имени argv[0] (SPEC 01M2XJKV84SQ9VEVR0VNVKDNGJ,
    «Материалы»): шаг роли зовёт CLI абсолютным путём из резолва манифеста
    (`runner.role_cmd()`), а `stack._probe_tool`/`doctor.cli_version` —
    по-прежнему литералом `claude`; сам путь зависит от машины прогона
    (homebrew, npm-global, стаб `_stub_which`), и сверка по нему падала бы
    по причине вне предмета проверки."""
    if not argv or isinstance(argv, (str, bytes)):
        return False
    return Path(str(argv[0])).name == "claude"


def claude_only_run(claude_stdout: str, claude_returncode: int = 0):
    """`subprocess.run` side_effect: отвечает только на `claude ...`, остальное
    (например, `git config --get ...` внутри `gitcmd.git` — тот же общий
    модуль `subprocess`) уходит в настоящий `subprocess.run`: подмена
    атрибута `subprocess.run` глобальна на модуль."""
    def run(args, **kwargs):
        if is_claude_call(args):
            return subprocess.CompletedProcess(args, claude_returncode,
                                               claude_stdout, "")
        return _REAL_RUN(args, **kwargs)
    return run


def claude_only_popen(fake_proc):
    """Аналог `claude_only_run` для `subprocess.Popen`/`runner.spawn_agent`."""
    def popen(cmd, *args, **kwargs):
        if is_claude_call(cmd):
            return fake_proc
        return _REAL_POPEN(cmd, *args, **kwargs)
    return popen


def _ts_ago(seconds: float) -> str:
    """Метка времени heartbeat lease `seconds` секунд назад, в формате,
    который читает `orchestrator.liveness` (SPEC T089: формат heartbeat
    lease знали по отдельности 4 копии этой функции)."""
    return (datetime.now(timezone.utc) - timedelta(seconds=seconds)).strftime(
        "%Y-%m-%d %H:%M:%SZ")


def _dead_pid() -> int:
    """Гарантированно мёртвый pid: дочерний процесс, дождавшийся своего
    завершения."""
    proc = subprocess.Popen([sys.executable, "-c", "pass"],
                            stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL)
    proc.wait()
    return proc.pid


def _alive_foreign_pid(testcase) -> int:
    """Pid дочернего процесса, живой на момент вызова и гарантированно
    отличный от `os.getpid()` вызывающего теста (SPEC
    01M2B6JWGS9HMR9XZJBASXVNSY, требование 1) — обратный случай
    `_dead_pid()` выше. Завершается в cleanup теста."""
    proc = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(30)"])

    def _cleanup():
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait(timeout=5)

    testcase.addCleanup(_cleanup)
    return proc.pid


def alias_docs_ref_to_branch(root: Path, task_id: str) -> str:
    """Ссылка документов задачи `refs/artifacts/<id>` (ADR-0021 п.3) —
    символической ссылкой на обычную ветку `artifact/<id в нижнем
    регистре>`, заведённую на голове ссылки (если та уже есть). Для
    сценариев, которые ведут документы задачи чекаутом и `git commit`, как
    прежнюю ветку документов: пульт читает и пишет `refs/artifacts/<id>`,
    а `update-ref` по символической ссылке двигает её цель — обе стороны
    видят одну и ту же историю. Возвращает имя ветки."""
    branch = f"artifact/{task_id.lower()}"
    ref = f"refs/artifacts/{task_id}"

    def git(*args: str) -> subprocess.CompletedProcess:
        return subprocess.run(["git", *args], cwd=root, capture_output=True,
                              text=True)

    head = git("rev-parse", "--verify", "--quiet", ref).stdout.strip()
    if head:
        git("branch", "-f", branch, head)
    res = git("symbolic-ref", ref, f"refs/heads/{branch}")
    if res.returncode != 0:
        raise RuntimeError(f"symbolic-ref {ref}: {res.stderr}")
    return branch


_PROJECT_TARGET_ENTRY = """  {name}:
    forge: github
    url: file:///nonexistent/{name}
    base: {base}
    token_slot: {name}-token
    no_paths: []
    project_skills: []
    merge_gate: operator
"""

# Профиль тестов артели — значения записи `artel` боевого targets.yaml
# (SPEC 01M45FJVGQT1K0P8HDEXZX6HS7, требование 1): без него проверки тестов
# задачи артели отказывают (требование 4), и песочница, которой предмет —
# не профиль, получала бы отказ вместо своего сценария.
ARTEL_TEST_PROFILE = """    test_profile:
      command: [python3, -m, pytest]
      long_lived_dir: tests
      long_lived_name: test_<id>_<name>.py
      weakening_scope: [tests/**/*.py]
      mutation_claim_scope: [tests/test_*.py]
      report: junit-xml
      install: []
"""

# Адрес-заглушка записи артели песочницы: `clone_artel_from_origin`
# заменяет его настоящим `origin`.
_ARTEL_PLACEHOLDER_URL = "file:///nonexistent/{name}"


def seed_artel_targets() -> None:
    """`config.TARGETS` песочницы с записью артели и её профилем тестов —
    если файла ещё нет. Сценарий, которому нужна своя декларация,
    переписывает файл целиком; `make_project_repo` дописывает к ней
    запись внешнего проекта."""
    if config.TARGETS.exists():
        return
    config.TARGETS.parent.mkdir(parents=True, exist_ok=True)
    config.TARGETS.write_text(
        "targets:\n" + artel_target_entry(), encoding="utf-8")


def artel_target_entry(name: str = config.DEFAULT_TARGET,
                       base: str = config.MAIN_BRANCH,
                       url: str | None = None) -> str:
    """Запись артели с `test_profile` для `targets.yaml` песочницы."""
    entry = _PROJECT_TARGET_ENTRY.format(name=name, base=base)
    if url is not None:
        entry = entry.replace(_ARTEL_PLACEHOLDER_URL.format(name=name), url)
    return entry + ARTEL_TEST_PROFILE


def init_bare_origin(path: str | Path, git=None) -> None:
    """Создать bare-origin с HEAD на ветке артели, независимо от git config."""
    args = ("init", "-q", "--bare", "-b", config.MAIN_BRANCH, str(path))
    if git is None:
        _REAL_RUN(["git", *args], check=True, capture_output=True)
    else:
        git(*args)


@contextlib.contextmanager
def declared_without_profile(target: str):
    """Сценарий без песочницы путей: `config.TARGETS` на время блока —
    временный файл с одной записью проекта `target` без профиля тестов
    (контекст разрешён, профиля нет — SPEC 01M45FJVGQT1K0P8HDEXZX6HS7,
    требование 3). Запись о пропуске проверки (`project_profile.
    journal_skip`) подменена: у такого сценария нет БД; блок отдаёт
    подмену, чтобы сценарий мог её сверить."""
    from orchestrator import project_profile
    with tempfile.TemporaryDirectory(prefix="artel-targets-") as tmp:
        path = Path(tmp) / "targets.yaml"
        path.write_text("targets:\n" + _PROJECT_TARGET_ENTRY.format(
            name=target, base=config.MAIN_BRANCH), encoding="utf-8")
        with mock.patch.object(config, "TARGETS", path), \
                mock.patch.object(project_profile, "journal_skip") as skip:
            yield skip


@contextlib.contextmanager
def declared_artel_profile():
    """Сценарий без песочницы путей: `config.TARGETS` на время блока —
    временный файл с записью артели и её профилем тестов, а не боевой
    файл пульта (SPEC 01M45FJVGQT1K0P8HDEXZX6HS7, требование 4: без
    профиля проверки тестов задачи артели отказывают)."""
    with tempfile.TemporaryDirectory(prefix="artel-targets-") as tmp:
        path = Path(tmp) / "targets.yaml"
        path.write_text("targets:\n" + _PROJECT_TARGET_ENTRY.format(
            name=config.DEFAULT_TARGET, base=config.MAIN_BRANCH)
            + ARTEL_TEST_PROFILE, encoding="utf-8")
        with mock.patch.object(config, "TARGETS", path):
            yield


def declare_target(target: str) -> None:
    """Запись проекта `target` (без профиля тестов) в `config.TARGETS`
    песочницы, если её там нет, — без клона: контекст проекта разрешается
    (SPEC 01M45FJVGQT1K0P8HDEXZX6HS7, требование 5 — проверки тестов
    отказывают проекту с неразрешённым контекстом)."""
    try:
        text = config.TARGETS.read_text(encoding="utf-8")
    except FileNotFoundError:
        text = ""
    if f"\n  {target}:" in "\n" + text:
        return
    if "targets:" not in text:
        text = "targets:\n" + text
    config.TARGETS.write_text(
        text.rstrip("\n") + "\n" + _PROJECT_TARGET_ENTRY.format(
            name=target, base=config.MAIN_BRANCH), encoding="utf-8")


# Адрес записи внешнего проекта песочницы: https-вида с владельцем и именем —
# `ci.gh` выводит из него `GH_REPO` и отказывает адресу иного вида (SPEC
# 01M55V7WB94C9BZXTXTTH83YWV, требование 1). Хост — localhost (инвариант 35);
# git песочницы ходит не по нему, а в bare-репозиторий (`route_url_to_bare`
# либо `origin` клона, заведённый путём).
PROJECT_URL = "https://localhost/artel-tests/{name}"


def route_url_to_bare(test: unittest.TestCase, url: str, bare: Path) -> None:
    """git песочницы на время теста `test` ходит по `url` в `bare` —
    правилом `url.<bare>.insteadOf <url>` в окружении процесса
    (`GIT_CONFIG_COUNT`), без сети и без правки конфигурации git
    Оператора."""
    try:
        count = int(os.environ.get("GIT_CONFIG_COUNT") or 0)
    except ValueError:
        count = 0
    patcher = mock.patch.dict(os.environ, {
        f"GIT_CONFIG_KEY_{count}": f"url.{bare}.insteadOf",
        f"GIT_CONFIG_VALUE_{count}": url,
        "GIT_CONFIG_COUNT": str(count + 1),
    })
    patcher.start()
    test.addCleanup(patcher.stop)


def make_project_repo(target: str, origin: bool = True) -> Path:
    """Клон внешнего проекта `target` по адресу `repo_context`
    (`config.PROJECTS/<target>/repo`, ADR-0021 п.1, этап 2; до него —
    общий `workspace/`) — настоящий git с первым
    коммитом на базовой ветке и, если `origin`, своим bare-`origin` рядом
    (`config.PROJECTS/<target>/origin.git`): ссылка документов задачи
    внешнего проекта живёт в git самого проекта (ADR-0021 п.3). Запись
    target'а дописывается в `config.TARGETS`, если её там нет. Git — мимо
    подмен `subprocess.run` песочницы. Возвращает путь клона."""
    try:
        text = config.TARGETS.read_text(encoding="utf-8")
    except FileNotFoundError:
        text = ""
    if f"\n  {target}:" not in "\n" + text:
        if "targets:" not in text:
            text = "targets:\n" + text
        entry = _PROJECT_TARGET_ENTRY.format(
            name=target, base=config.MAIN_BRANCH).replace(
            _ARTEL_PLACEHOLDER_URL.format(name=target),
            PROJECT_URL.format(name=target))
        config.TARGETS.write_text(text.rstrip("\n") + "\n" + entry,
                                  encoding="utf-8")
    project = config.PROJECTS / target / "repo"
    bare = config.PROJECTS / target / "origin.git" if origin else None
    template = _project_stand_template(project, bare)
    project.mkdir(parents=True, exist_ok=True)
    if template is None:
        _init_project_stand(project, bare, _real_git_in(project))
        return project
    shutil.copytree(template.clone, project, dirs_exist_ok=True,
                    ignore=shutil.ignore_patterns("*.lock"))
    if bare is not None:
        shutil.copytree(template.bare, bare,
                        ignore=shutil.ignore_patterns("*.lock"))
        _replace_config_url(project / ".git" / "config", template.url_line,
                            bare)
    return project


def _real_git_in(cwd: Path):
    """git в `cwd` мимо подмен `subprocess.run` песочницы; отказ —
    `CalledProcessError`."""
    def git(*args: str) -> None:
        _REAL_RUN(["git", *args], cwd=cwd, check=True, capture_output=True)
    return git


def _init_project_stand(project: Path, bare: Path | None, git) -> None:
    """Рецепт стенда `make_project_repo` — один на прежний путь и на шаблон
    (SPEC 01M8WMQPD5MA0KSA4B7MV2QRZM, требование 1)."""
    git("init", "-q", "-b", config.MAIN_BRANCH)
    git("config", "user.email", "artel@example.invalid")
    git("config", "user.name", "artel tests")
    git("commit", "-q", "--allow-empty", "-m", "init")
    if bare is not None:
        init_bare_origin(bare, git)
        git("remote", "add", "origin", str(bare))
        # База ветки задачи — `origin/<база>` клона (ADR-0021 п.1, этап 2:
        # рабочая копия задачи заводится от свежего origin).
        git("push", "-q", "origin", config.MAIN_BRANCH)


# Шаблоны стендов (SPEC 01M8WMQPD5MA0KSA4B7MV2QRZM): стенд строится настоящим
# git один раз на процесс и ключ окружения в `_SANDBOX_CONFIG_DIR`, а
# помощники песочниц отдают копию. Содержимое стенда зависит от окружения
# (`GIT_*`, `TZ`, глобальные настройки git), поэтому шаблон — по ключу; там,
# где копия могла бы разойтись с настоящим git (хуки, `include`, особые знаки
# пути в конфигурации), помощник идёт прежним путём.
_ProjectStandTemplate = namedtuple("_ProjectStandTemplate",
                                   "clone bare url_line")
_SyncedOriginTemplate = namedtuple("_SyncedOriginTemplate",
                                   "bare config_suffix url_line")
_PROJECT_STAND_TEMPLATES: dict = {}
_GITIGNORE_TEMPLATES: dict = {}
_SYNCED_ORIGIN_TEMPLATES: dict = {}
# Глубина вложенных `no_stand_templates()`; больше нуля — прежний путь.
_STAND_TEMPLATES_OFF = 0

# Знаки, которые git экранирует или берёт в кавычки в значении настройки:
# строку `url = <путь>` копии тогда не собрать подстановкой пути.
_CONFIG_SPECIAL_CHARS = ('"', "\\", ";", "#", "\n")


def _plain_config_value(value: str) -> bool:
    return (not any(char in value for char in _CONFIG_SPECIAL_CHARS)
            and value == value.strip())


def _global_git_config_texts() -> list | None:
    """Содержимое файлов глобальных настроек git по порядку (`None` на месте
    отсутствующего файла); `None` вместо списка — файл есть, но не прочитан.
    Путь домашнего каталога в результат не входит: песочница роли
    подменяет `HOME` свежим каталогом на каждый тест."""
    explicit = os.environ.get("GIT_CONFIG_GLOBAL")
    if explicit is not None:
        paths = [Path(explicit)]
    else:
        home = Path(os.path.expanduser("~"))
        xdg = os.environ.get("XDG_CONFIG_HOME")
        paths = [home / ".gitconfig",
                 (Path(xdg) if xdg else home / ".config") / "git" / "config"]
    texts = []
    for path in paths:
        try:
            texts.append(path.read_bytes())
        except (FileNotFoundError, NotADirectoryError):
            texts.append(None)
        except OSError:
            return None
    return texts


def _stand_env_key() -> tuple | None:
    """Ключ шаблона стенда в окружении момента вызова; `None` — шаблон
    неприменим (глобальные настройки не прочитаны или тянут `include`)."""
    if _STAND_TEMPLATES_OFF:
        return None
    texts = _global_git_config_texts()
    if texts is None or any(b"[include" in text.lower()
                            for text in texts if text is not None):
        return None
    env = tuple(sorted((name, value) for name, value in os.environ.items()
                       if name.startswith("GIT_") or name == "TZ"))
    return (config.MAIN_BRANCH, env, tuple(texts))


def _template_dir(prefix: str) -> Path:
    return Path(tempfile.mkdtemp(prefix=prefix, dir=_SANDBOX_CONFIG_DIR))


def _url_line(path: Path) -> bytes:
    return os.fsencode(f"\turl = {path}\n")


def _replace_config_url(config_path: Path, url_line: bytes,
                        path: Path) -> None:
    text = config_path.read_bytes()
    config_path.write_bytes(text.replace(url_line, _url_line(path)))


def _project_stand_template(project: Path, bare: Path | None):
    """Шаблон стенда `make_project_repo` для этих путей либо `None` —
    прежний путь."""
    try:
        if project.exists() and any(project.iterdir()):
            return None
    except OSError:
        return None
    if bare is not None and (os.path.lexists(bare)
                             or not _plain_config_value(str(bare))):
        return None
    key = _stand_env_key()
    if key is None:
        return None
    cache_key = (key, bare is not None)
    if cache_key not in _PROJECT_STAND_TEMPLATES:
        _PROJECT_STAND_TEMPLATES[cache_key] = _build_project_stand_template(
            with_origin=bare is not None)
    return _PROJECT_STAND_TEMPLATES[cache_key]


def _build_project_stand_template(with_origin: bool):
    home = _template_dir("project-stand-")
    clone = home / "repo"
    clone.mkdir()
    bare = home / "origin.git" if with_origin else None
    try:
        _init_project_stand(clone, bare, _real_git_in(clone))
    except (subprocess.CalledProcessError, OSError):
        return None
    if bare is None:
        return _ProjectStandTemplate(clone, None, None)
    url_line = _url_line(bare)
    try:
        written = (clone / ".git" / "config").read_bytes()
    except OSError:
        return None
    if written.count(url_line) != 1:
        return None
    return _ProjectStandTemplate(clone, bare, url_line)


@contextlib.contextmanager
def no_stand_templates():
    """На время блока `make_project_repo`, `RealGitSandbox.
    add_synced_origin` и `GitignoreCommittedRealGitSandbox` строят стенд
    прежним путём настоящим git — инструмент проверки шаблонов, сцены
    тестов его не зовут."""
    global _STAND_TEMPLATES_OFF
    _STAND_TEMPLATES_OFF += 1
    try:
        yield
    finally:
        _STAND_TEMPLATES_OFF -= 1


@contextlib.contextmanager
def count_git_launches():
    """Список argv каждого запуска процесса с исполняемым файлом `git` на
    время блока. Подменён конструктор исходного класса `Popen`, а не атрибут
    `subprocess.Popen`: так видны `subprocess.run`, `_REAL_RUN`,
    `_REAL_POPEN` и любая сохранённая ссылка на класс."""
    calls = []
    original = _REAL_POPEN.__init__

    def init(self, args, *rest, **kwargs):
        if isinstance(args, (str, bytes, os.PathLike)):
            argv = os.fsdecode(args).split() if not isinstance(
                args, os.PathLike) else [os.fsdecode(args)]
        else:
            argv = [os.fsdecode(arg) for arg in args]
        if argv and os.path.basename(argv[0]) == "git":
            calls.append(argv)
        original(self, args, *rest, **kwargs)

    with mock.patch.object(_REAL_POPEN, "__init__", init):
        yield calls


def stand_git(repo: Path, *args: str) -> str:
    """git в репозитории стенда мимо подмен песочницы; ненулевой код —
    исключение с текстом ошибки git."""
    res = _REAL_RUN(["git", *args], cwd=repo, capture_output=True,
                    encoding="utf-8", errors="replace")
    if res.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} в {repo}: {res.stderr}")
    return res.stdout


def stand_state(stand: dict) -> dict:
    """Состояние стенда без sha, дат, журналов ссылок и формы хранения
    (SPEC 01M8WMQPD5MA0KSA4B7MV2QRZM, «Состояние стенда»): `stand` — метки
    (`"clone"`, `"bare"`) и пути репозиториев. Коммиты всех репозиториев
    нумеруются общим порядком первого появления, пути репозиториев стенда в
    настройках заменены метками."""
    numbers = {}

    def number(sha: str) -> int:
        return numbers.setdefault(sha, len(numbers))

    masks = []
    for label, repo in stand.items():
        masks += [(str(repo), f"<{label}>"),
                  (str(Path(repo).resolve()), f"<{label}>")]
    masks.sort(key=lambda mask: len(mask[0]), reverse=True)

    def masked(text: str) -> str:
        for path, label in masks:
            text = text.replace(path, label)
        return text

    def git(repo: Path, *args: str) -> str:
        return stand_git(repo, "--no-optional-locks", *args)

    state = {}
    for label in sorted(stand):
        repo = Path(stand[label])
        head = _REAL_RUN(["git", "symbolic-ref", "-q", "HEAD"], cwd=repo,
                         capture_output=True, text=True)
        bare = git(repo, "rev-parse", "--is-bare-repository").strip()
        refs = {}
        for line in sorted(git(repo, "for-each-ref",
                               "--format=%(refname) %(objectname)"
                               ).splitlines()):
            name, sha = line.rsplit(" ", 1)
            tip = number(sha)
            chain = []
            log = git(repo, "log", "--topo-order",
                      "--format=%H%x00%T%x00%an%x00%ae%x00%cn%x00%ce%x00%s"
                      "%x00%P", sha, "--")
            for entry in log.splitlines():
                commit, tree, *people, subject, parents = entry.split("\x00")
                chain.append((number(commit), tree, *people, subject,
                              len(parents.split())))
            refs[name] = (tip, chain)
        entry = {
            "head": head.stdout.strip() if head.returncode == 0 else None,
            "bare": bare,
            "refs": refs,
            "config": [masked(line) for line in git(
                repo, "config", "--local", "--list").splitlines()],
        }
        if bare != "true":
            entry["status"] = git(repo, "status", "--porcelain",
                                  "--ignored").splitlines()
            files = {}
            listed = git(repo, "ls-files", "-z", "--cached", "--others",
                         "--exclude-standard")
            for rel in sorted(set(filter(None, listed.split("\x00")))):
                path = repo / rel
                if path.is_symlink():
                    files[rel] = ("symlink", os.readlink(path))
                elif path.is_file():
                    files[rel] = path.read_bytes()
                else:
                    files[rel] = "dir" if path.exists() else None
            entry["files"] = files
        state[label] = entry
    return state


# Ссылки, которых в лёгких песочницах нет: ветки (`gitcmd.branch_exists`) и
# ссылки документов задач `refs/artifacts/<id>` (ADR-0021 п.3) — тот же
# вопрос «есть ли ссылка» задаёт тот же примитив (`gitcmd.qualified_ref`).
_ABSENT_REF_PREFIXES = ("refs/heads/", "refs/artifacts/")


def strip_dash_c(args) -> tuple:
    """Аргументы git-вызова без ведущих пар `-C <путь>`: с этапа 2 ADR-0021
    (SPEC 01M42PENCS26D0656X8FR7DFA7, требование 4) пульт адресует git
    задачи клону проекта явно (`gitcmd.in_repo` -> `git("-C", клон, …)`), и
    заглушки, разбирающие подкоманду первым позиционным аргументом,
    смотрят сквозь эту пару — тот же пропуск, что у
    `SpyRun.git_subcommands`."""
    args = tuple(args)
    while len(args) >= 2 and args[0] == "-C":
        args = args[2:]
    return args


class SpyRun:
    """Подмена `subprocess.run`: команда запоминается; исход зависит от
    `passthrough_unknown`.

    По умолчанию (`passthrough_unknown=False`, байт-в-байт прежнее
    поведение) фейкует ЛЮБУЮ команду фиксированным успехом, кроме
    отдельно распознанных плотницких примитивов ниже — так её использует
    `tests/test_invariants.py::FsmTest`/`tests/test_auto_cycle.py`
    (`config.ROOT` там НАСТОЯЩИЙ, не временный каталог: реальный
    `subprocess.run` там недопустим ни для одной команды, не только для
    плотницких).

    `passthrough_unknown=True` (`TmpRootTest.setUp` ниже) фейкует ТОЛЬКО
    плотницкие git-примитивы артефактной ветки (`artifact_branch.
    write_commit`/`commit_files`) — им нужен git-репозиторий, которого в
    лёгкой песочнице `TmpRootTest` нет (`self.root` — обычный временный
    каталог, не git-репо, пока тест сам его не завёл `git init`). Всё
    остальное (`init`, `add`/`commit`, `status`, `remote`, `fsck`,
    `push`, ...) уходит в НАСТОЯЩИЙ `subprocess.run` — безопасно именно
    потому, что `TmpRootTest.self.root` ВСЕГДА временный каталог, никогда
    реальное дерево пульта: код, оперирующий РЕАЛЬНО заведённым по ходу
    теста репозиторием (`projects.cmd_target_init` и подобные), обязан
    видеть настоящий исход, а не молчаливую заглушку — иначе, например,
    dirty-детект `git status --porcelain` не отличил бы правку от чистого
    дерева (находка A7: `tasks/01M1H224X5A8W159MKF1Q24R5Y/acceptance_tests/
    test_ac2_doctor_generic_checks.py`/`test_ac3_recovery_check_scope.py`
    заводят репозиторий `projects.cmd_target_init` и коммитят в него
    по-настоящему — бланкетный фейк «успех на всё» их ложно зеленил).

    Передача в настоящий `subprocess.run` идёт через
    `network_guarded_real_run` (SPEC 01M1QHQ277PQQA894X97RVEX9Y,
    требование 1): сетевая git-команда (`fetch`/`push`/`ls-remote`/
    `clone`) с адресом не-`file://`/не-абсолютным путём получает
    мгновенный именованный отказ вместо обращения к реальной сети.
    """

    def __init__(self, passthrough_unknown: bool = False):
        self.calls: list = []
        self.passthrough_unknown = passthrough_unknown

    # sha-плейсхолдер для плотницких git-команд ниже — 40 hex-символов,
    # синтаксически валидный sha (git его не проверяет, "не исполняется").
    _FAKE_SHA = "f" * 40
    # Плотницкие примитивы `artifact_branch.write_commit`/`commit_files` —
    # единственное, что здесь фейкуется; `hash-object`/`write-tree`/
    # `commit-tree` несут sha в stdout, `update-index`/`update-ref`/
    # `read-tree` — пустой успех.
    _PLUMBING_SHA = ("hash-object", "write-tree", "commit-tree")
    _PLUMBING_OK = ("update-index", "update-ref", "read-tree")

    def __call__(self, cmd, *args, **kwargs) -> subprocess.CompletedProcess:
        self.calls.append(list(cmd))
        real_cmd = cmd
        # Распознавание — сквозь ведущие `-C <клон>` (`strip_dash_c`): git
        # задачи идёт в клон проекта явным репозиторием.
        if len(cmd) >= 2 and cmd[0] == "git":
            cmd = ["git", *strip_dash_c(cmd[1:])]
        # Тип stdout/stderr — как у настоящего `subprocess.run`: `bytes`,
        # если вызывающий код не просил текст (`text`/`universal_newlines`/
        # `encoding`) — иначе код вроде `artifact_branch.write_commit`
        # (плотницкая запись, `hash-object` без `text=True` — бинарные
        # артефакты, AC-12) получал бы `str` и падал на `.decode()`.
        want_text = bool(kwargs.get("text") or kwargs.get("universal_newlines")
                         or kwargs.get("encoding"))
        empty = "" if want_text else b""
        # `rev-parse --verify --quiet refs/heads/*` (`gitcmd.branch_exists`)
        # — отдельно, с отказом (SPEC T048, тот же приём, что и `fake_git`
        # выше): `cmd_new` решает, заводить ли задачу, по ответу этого
        # вызова — отвечай он успехом на всё подряд, `cmd_new` увидел бы
        # любую ветку уже существующей.
        if (len(cmd) >= 4 and cmd[1] == "rev-parse" and cmd[2] == "--verify"
                and cmd[-1].startswith(_ABSENT_REF_PREFIXES)):
            return subprocess.CompletedProcess(list(cmd), 1, empty, empty)
        # `rev-parse --verify refs/artel/fetch/<pid>-<uuid>` (приватная
        # ссылка `gitcmd.fetch_ref_sha`, SPEC 01M2ARQGY51B99YNP9PY806AN1 —
        # до этой задачи здесь стоял `rev-parse --verify --quiet
        # FETCH_HEAD`, SPEC 01M297HFSKV3GVZJ9YF20FZEZE, тот же довод) —
        # успех с тем же фейковым sha, что и плотницкие примитивы ниже:
        # без этого `workspace.ensure`, заводящий НОВУЮ ветку задачи,
        # видел бы отказ fetch на КАЖДОМ вызове под этим спаем (никакого
        # настоящего `origin` здесь нет) и отказывался бы заводить
        # worktree там, где раньше заводил всегда.
        if (len(cmd) >= 3 and cmd[1] == "rev-parse"
                and cmd[-1].startswith("refs/artel/fetch/")):
            sha = self._FAKE_SHA if want_text else self._FAKE_SHA.encode()
            return subprocess.CompletedProcess(list(cmd), 0, sha, empty)
        # `hash-object`/`write-tree`/`commit-tree` — плотницкая запись
        # артефактной ветки (`artifact_branch.write_commit`, A7 generic-путь
        # `catalog.cmd_new`, AC-5) читает их stdout как sha и трактует
        # пустой ответ как «git не ответил» (`sys.exit`) — отвечать пустышкой
        # тут значило бы ложно проваливать КАЖДЫЙ `cmd_new` под этим спаем.
        if len(cmd) >= 2 and cmd[1] in self._PLUMBING_SHA:
            sha = self._FAKE_SHA if want_text else self._FAKE_SHA.encode()
            return subprocess.CompletedProcess(list(cmd), 0, sha, empty)
        if len(cmd) >= 2 and cmd[1] in self._PLUMBING_OK:
            return subprocess.CompletedProcess(list(cmd), 0, empty, empty)
        if self.passthrough_unknown:
            return network_guarded_real_run(real_cmd, *args, **kwargs)
        if len(cmd) >= 2 and cmd[1] == "clone":
            self._fake_clone_dir(real_cmd)
        return subprocess.CompletedProcess(list(cmd), 0, empty, empty)

    @staticmethod
    def _fake_clone_dir(cmd: list) -> None:
        """Фейковый `git [-C <каталог>] clone … <url> <имя>` оставляет на
        диске каталог клона с `.git` (ADR-0021 п.1, этап 2; SPEC
        01M42PENCS26D0656X8FR7DFA7): пульт считает клон проекта заведённым
        по `.git` в его каталоге (`artifact_branch.repo_for_target`), а git
        здесь не исполняется — без каталога ссылка документов задачи не
        заводилась бы ни в одном `cmd_new` под этим спаем."""
        if len(cmd) < 4 or cmd[1] != "-C":
            return  # без явного каталога — не угадывать, куда писать
        name = [a for a in cmd[3:] if not a.startswith("-")][-1]
        (Path(cmd[2]) / name / ".git").mkdir(parents=True, exist_ok=True)

    def git_subcommands(self) -> list:
        """Подкоманды git по порядку: ['checkout', 'pull', 'merge', ...] —
        сквозь ведущие `-C <путь>` (Stage0, плотницкий merge в scratch-
        worktree, `gitcmd.in_repo`/`in_repo`: `git -C <scratch> merge
        ...`) — без пропуска пар `-C` первый элемент был бы всегда `-C`,
        а не настоящей подкомандой, и `assertIn`/`assertNotIn("merge",
        ...)` проверяли бы не то, что называют."""
        result = []
        for c in self.calls:
            if len(c) < 2 or c[0] != "git":
                continue
            i = 1
            while i + 1 < len(c) and c[i] == "-C":
                i += 2
            if i < len(c):
                result.append(c[i])
        return result


def fake_git(*args: str) -> subprocess.CompletedProcess:
    """Подмена `gitcmd.git`: git-идентичность роли, без обращения к репозиторию.

    Нужна, потому что подмена `subprocess.Popen` глобальна: настоящий
    `gitcmd.git` (его зовёт `runner.role_env` за авторством коммита шага)
    ушёл бы через неё в фейковый процесс.

    `rev-parse --verify --quiet refs/heads/<ветка>` (`gitcmd.branch_exists`)
    — отдельно, с отказом (SPEC T048): `cmd_new` с этой задачи сам решает,
    заводить ли задачу, по ответу этого вызова (AC-3, требование 1) — если
    отвечать успехом на любой git-вызов, как раньше, `cmd_new` увидел бы
    ЛЮБУЮ ветку как уже существующую и отказывал бы всегда. В лёгких
    песочницах реальных веток нет ни одной — ответ «нет» тут не заглушка
    ради прохождения теста, а корректная симуляция вырожденного случая.

    `show <ветка>:<путь>` (`gitcmd.show`) — тоже отдельно (tasks/
    01M1K7KP0D8ZKRM9KTE75DCCYR, AC-1/AC-2): скилы/CLAUDE.md с этой задачи
    читаются через него с головы `main`, а не с диска напрямую. В лёгких
    песочницах настоящих коммитов нет ни одного — ответом служит диск
    `config.ROOT/<путь>`, который эти же песочницы уже наполняют реальными
    фикстурами (`seed_developer_brief_fixtures`, `shutil.copytree(...,
    "skills")`) как раз для этого чтения; файла на диске нет — тот же
    отказ, что дал бы `git show` на несуществующий путь.

    `rev-parse --verify refs/artel/fetch/<pid>-<uuid>` (приватная ссылка
    `gitcmd.fetch_ref_sha`, SPEC 01M2ARQGY51B99YNP9PY806AN1 — до этой
    задачи здесь стоял `rev-parse --verify --quiet FETCH_HEAD`, SPEC
    01M297HFSKV3GVZJ9YF20FZEZE, тот же довод) — успех с фейковым sha: без
    него `workspace.ensure`, заводящий НОВУЮ ветку задачи, видел бы отказ
    `git fetch origin <MAIN_BRANCH>` под этой заглушкой (настоящего
    origin здесь нет, а `fetch`/`update-ref` сами по себе уже отвечают
    успехом дефолтной веткой ниже) и отказывался бы заводить worktree
    там, где раньше заводил всегда.
    """
    args = strip_dash_c(args)
    if (len(args) >= 3 and args[0] == "rev-parse" and args[1] == "--verify"
            and args[-1].startswith(_ABSENT_REF_PREFIXES)):
        return subprocess.CompletedProcess(list(args), 1, "", "")
    if (len(args) >= 3 and args[0] == "rev-parse"
            and args[-1].startswith("refs/artel/fetch/")):
        return subprocess.CompletedProcess(list(args), 0, "f" * 40 + "\n", "")
    if len(args) == 2 and args[0] == "show" and ":" in args[1]:
        _, _, rel = args[1].partition(":")
        try:
            content = (config.ROOT / rel).read_text(encoding="utf-8")
        except OSError:
            return subprocess.CompletedProcess(
                list(args), 128, "",
                f"fatal: path '{rel}' does not exist in '{args[1]}'")
        return subprocess.CompletedProcess(list(args), 0, content, "")
    identity = {"user.name": "Роль Артели", "user.email": "role@artel.invalid"}
    value = identity.get(args[-1], "") if args[:2] == ("config", "--get") else ""
    return subprocess.CompletedProcess(list(args), 0, f"{value}\n", "")


def seed_artel_clone_stub() -> Path:
    """Пустой git-репозиторий на месте клона артели песочницы
    (`config.PROJECTS/artel/repo`) — настоящим `git init`, мимо подмен
    `subprocess.run` (`_REAL_RUN`)."""
    clone = config.PROJECTS / config.DEFAULT_TARGET / "repo"
    clone.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(_clone_stub_template(), clone,
                    ignore=shutil.ignore_patterns("*.lock"))
    return clone


@functools.cache
def _clone_stub_template() -> Path:
    template = _SANDBOX_CONFIG_DIR / "clone-stub-template"
    template.mkdir()
    _REAL_RUN(["git", "init", "-q", "-b", config.MAIN_BRANCH, str(template)],
              check=True, capture_output=True)
    for key, value in (("gc.auto", "0"), ("maintenance.auto", "false")):
        _REAL_RUN(["git", "config", "--local", key, value], cwd=template,
                  check=True, capture_output=True)
    return template


@functools.cache
def _real_git_template() -> Path:
    template = _SANDBOX_CONFIG_DIR / "real-git-template"
    template.mkdir()

    def git(*args: str) -> None:
        _REAL_RUN(["git", *args], cwd=template, check=True,
                  capture_output=True)

    git("init", "-q", "-b", config.MAIN_BRANCH)
    git("config", "--local", "gc.auto", "0")
    git("config", "--local", "maintenance.auto", "false")
    git("config", "user.email", "artel@example.invalid")
    git("config", "user.name", "artel tests")
    # БД/WAL подклассов не должны попадать в их последующие `git add -A`.
    (template / ".gitignore").write_text(".artel/\n", encoding="utf-8")
    (template / "marker.txt").write_text("main\n", encoding="utf-8")
    git("add", "-A")
    git("commit", "-q", "-m", "init")
    return template


def link_artel_clone_to_root(root: Path) -> Path:
    """Клон артели песочницы — сам её репозиторий `root` (символьная
    ссылка `config.PROJECTS/artel/repo` -> `root`): легаси-сценарии
    песочницы на настоящем git, написанные до этапа 2 ADR-0021 (SPEC
    01M42PENCS26D0656X8FR7DFA7), держат ветки задач и ссылки документов
    в git самой песочницы и сверяют их там же — для них «клон» и
    «главная копия» один репозиторий. Песочницы, проверяющие область
    проекта как таковую, клон не связывают (`RealGitSandbox.
    ARTEL_CLONE_IS_ROOT`)."""
    clone = config.PROJECTS / config.DEFAULT_TARGET / "repo"
    clone.parent.mkdir(parents=True, exist_ok=True)
    if clone.is_dir() and not clone.is_symlink():
        # Пустой клон-заглушка `TmpRootTest.setUp` (`seed_artel_clone_stub`)
        # — песочница, заведшая git в корне позже, заменяет его ссылкой.
        shutil.rmtree(clone)
    if not clone.exists():
        clone.symlink_to(root, target_is_directory=True)
    return clone


def clone_artel_from_origin(origin) -> Path:
    """Настоящий клон артели песочницы из её bare `origin` — как его заводит
    `init` (ADR-0021 п.1, этап 2; SPEC 01M42PENCS26D0656X8FR7DFA7,
    требование 1): запись артели в `config.TARGETS` с `url` = `origin`,
    прежняя ссылка-клон на корень (`link_artel_clone_to_root`) или пустая
    заглушка снимаются. Для сценариев, где клон и главная копия — разные
    репозитории: коммит команды Оператора идёт в клон, HEAD главной копии
    не двигается, а push «чужой правки» из главной копии не обновляет
    `origin/main`, известный клону."""
    from orchestrator import workspace
    clone = config.PROJECTS / config.DEFAULT_TARGET / "repo"
    if clone.is_symlink():
        clone.unlink()
    elif clone.is_dir():
        shutil.rmtree(clone)
    try:
        text = config.TARGETS.read_text(encoding="utf-8")
    except FileNotFoundError:
        text = ""
    placeholder = _ARTEL_PLACEHOLDER_URL.format(name=config.DEFAULT_TARGET)
    if f"\n  {config.DEFAULT_TARGET}:" not in "\n" + text:
        if "targets:" not in text:
            text = "targets:\n" + text
        entry = _PROJECT_TARGET_ENTRY.format(
            name=config.DEFAULT_TARGET, base=config.MAIN_BRANCH).replace(
            placeholder, str(origin))
        config.TARGETS.write_text(text.rstrip("\n") + "\n" + entry,
                                  encoding="utf-8")
    elif placeholder in text:
        # Запись артели, посеянная песочницей (`seed_artel_targets`), — с
        # адресом-заглушкой: клону нужен настоящий `origin`.
        config.TARGETS.write_text(text.replace(placeholder, str(origin)),
                                  encoding="utf-8")
    path, error = workspace.ensure_clone(config.DEFAULT_TARGET)
    if error is not None:
        raise AssertionError(f"клон артели песочницы не заведён: {error}")
    for key, value in (("user.email", "artel@example.invalid"),
                       ("user.name", "artel tests")):
        _REAL_RUN(["git", "-C", str(path), "config", key, value],
                  capture_output=True, text=True)
    return path


class TmpRootTest(unittest.TestCase):
    """Общая песочница: пути `config` — во временном каталоге.

    `PATCHED_ATTRS` — параметризуемый набор патчей (SPEC T037,
    требование 1); по умолчанию — все десять путей `config` (AC-2).

    Пауза повтора агента по умолчанию не спит (`patch_retry_pause`):
    длительности пауз — в `self.retry_pauses`. `REAL_RETRY_PAUSE = True` —
    явный отказ от подмены для теста, которому нужна настоящая пауза
    (SPEC 01M48WR0HKZW8KJCBWDZTFC4ZY, требование 2); своя подмена сна
    `runner` в теле теста ложится поверх умолчания и тоже видит прежние
    длительности.

    Уборка сирот `doctor --fix` идёт во временном каталоге теста, не в
    системном (`isolate_orphan_sweep`, SPEC 01M4G8MNEPECNX1TCEDW4T4RPX,
    требование 5).
    """

    PATCHED_ATTRS = ALL_CONFIG_ATTRS
    REAL_RETRY_PAUSE = False

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(resilient_tmp_cleanup, tmp)
        self.root = Path(tmp.name)

        self.retry_pauses = []
        if not self.REAL_RETRY_PAUSE:
            pause_patcher = patch_retry_pause(self.retry_pauses)
            pause_patcher.start()
            self.addCleanup(pause_patcher.stop)

        isolate_orphan_sweep(self)
        isolate_prune_temp(self)

        for attr in self.PATCHED_ATTRS:
            patcher = mock.patch.object(config, attr, self._patched_path(attr))
            patcher.start()
            self.addCleanup(patcher.stop)
        isolate_keychain_and_role(self)

        # Клон артели (ADR-0021 п.1, этап 2; SPEC 01M42PENCS26D0656X8FR7DFA7):
        # с этапа 2 ветки, рабочие копии и ссылки документов задач артели
        # живут в `.artel/projects/artel/repo`, и `new` без клона отказывает.
        # Лёгкой песочнице, у которой корень — не git-репозиторий, клон —
        # пустой настоящий репозиторий: плотницкая запись ссылки документов
        # идёт через `SpyRun` как прежде, прочие git-вызовы видят «пустой
        # репозиторий без origin» — тот же класс исхода, что раньше давал
        # корень-не-репозиторий. Только при подменённых `ROOT` и `PROJECTS`:
        # иначе `PROJECTS` — боевой каталог пульта.
        if {"ROOT", "PROJECTS"} <= set(self.PATCHED_ATTRS):
            seed_artel_clone_stub()
        # Запись артели с профилем тестов (SPEC 01M45FJVGQT1K0P8HDEXZX6HS7,
        # требование 4: без профиля артели проверки тестов отказывают) —
        # только при подменённом `TARGETS`: иначе это боевой файл пульта.
        if "TARGETS" in self.PATCHED_ATTRS:
            seed_artel_targets()

        # `runner.role_env` сверяет `.artel/venv` через `stack.check_stack()`
        # (см. комментарий у `_stub_check_stack` выше) — без этого патча
        # ЛЮБОЙ путь этой песочницы, доходящий до `role_env()` (напрямую
        # или через `cmd_run`/`live_smoke`/`auto`), отказывал бы `OSError`:
        # временный `self.root` не несёт согласованного `.artel/venv`.
        stack_patcher = mock.patch.object(stack, "check_stack",
                                          _stub_check_stack)
        stack_patcher.start()
        self.addCleanup(stack_patcher.stop)

        # Локальный слой моделей (SPEC 01M3009Y9AGGY6ZCFA7H1HJ1TD,
        # требования 6-7) — тот же класс, что `_stub_check_stack` выше:
        # без него ЛЮБОЙ путь песочницы, доходящий до шага роли,
        # отказывал бы «ярус роли не разрешён» ещё до своего предмета.
        # Кладётся из общей фикстуры (SPEC 01M3HP7RQEY0SBYNKQ902QD2CZ,
        # требование 3), которая по умолчанию отдаёт тот же шаблон, что и
        # `init`, а не подделку — иначе песочница проверяла бы
        # конфигурацию, которой у Оператора нет. Сценарий «файла НЕТ»
        # (его кладёт `init`/`doctor --fix`) тест получает, удалив файл
        # после `setUp` — см. `tests/test_models_doctor.py`.
        self.use_role_map()

        # `catalog.cmd_new` (A7, generic-путь, AC-5) для ЛЮБОГО target,
        # включая self/артель, коммитит артефакты плотницки
        # (`artifact_branch.write_commit`) — та функция зовёт
        # `subprocess.run` НАПРЯМУЮ, минуя `gitcmd.git` и любой его мок
        # (`fake_git` и подобные патчат другой атрибут). Без этого патча
        # КАЖДЫЙ `cmd_new` в песочнице без настоящего git-репозитория в
        # `self.root` падает `sys.exit` («git не ответил») ещё до
        # сценария, который тест проверяет — `SpyRun` отвечает
        # правдоподобным sha на `hash-object`/`write-tree`/`commit-tree`
        # (не роняет коммит) и корректно типизирует stdout под `text=`
        # вызывающего кода. Подклассы, которым нужен собственный мок
        # `subprocess.run` (полный контроль над git-вызовами), патчат
        # `gitcmd.subprocess.run` поверх после `super().setUp()` — снятие
        # патчей идёт в LIFO-порядке штатным `addCleanup`.
        # `passthrough_unknown=True` — безопасно именно здесь: `self.root`
        # (и, если он в `PATCHED_ATTRS`, `config.ROOT`) ВСЕГДА временный
        # каталог этой песочницы, никогда реальное дерево пульта — в
        # отличие от `tests/test_invariants.py::FsmTest`/`tests/
        # test_auto_cycle.py`, которые заводят `SpyRun()` сами, с
        # НАСТОЯЩИМ `config.ROOT`, и поэтому обязаны получать классический
        # (полностью фейковый) `SpyRun` — дефолт конструктора без флага.
        self.git_spy = SpyRun(passthrough_unknown=True)
        spy_patcher = mock.patch.object(gitcmd.subprocess, "run", self.git_spy)
        spy_patcher.start()
        self.addCleanup(spy_patcher.stop)

    def use_role_map(self, **overrides) -> RoleMapFixture:
        """Карта исполнителей и локальный слой моделей сценария — из общей
        фикстуры (`role_map_fixture`, её параметры и есть `overrides`).

        Оба файла кладутся в `.artel/` песочницы, рядом с БД: запись в
        корень `self.root` попадала бы в `git add -A`/`git status
        --porcelain` тех подклассов, которые заводят в нём настоящий
        репозиторий.

        Ни карта, ни слой не утекают в соседние тесты процесса: патч
        `config.ROLES` снимается штатным `addCleanup`, а прежнее
        СОДЕРЖИМОЕ локального слоя возвращается на место тем же
        `addCleanup`. Возврат слоя обязателен не для классов с полным
        `PATCHED_ATTRS` (у них `config.MODELS_LOCAL` свой, в tmp-корне), а
        для тех, кто этот путь не патчит вовсе (`tests/test_doctor.py::
        _RoleHomeReferenceTmpRootTest`): у них слой — файл ФИКСТУРЫ
        ПРОЦЕССА, и вызов с `tiers=`/`allow_experimental=` без отката
        переконфигурировал бы ярусы всем последующим тестам прогона
        (REVIEW.md итерации 1, R1-F3).
        """
        fixture = role_map_fixture(**overrides)
        local = Path(config.MODELS_LOCAL)
        local.parent.mkdir(parents=True, exist_ok=True)
        before = local.read_text(encoding="utf-8") if local.is_file() else None
        self.addCleanup(_restore_file, local, before)
        local.write_text(fixture.local_text, encoding="utf-8")
        roles_path = local.parent / "roles-fixture.yaml"
        roles_path.write_text(fixture.roles_text, encoding="utf-8")
        patcher = mock.patch.object(config, "ROLES", roles_path)
        patcher.start()
        self.addCleanup(patcher.stop)
        return fixture

    def use_catalog_fixture(self, text: str = None) -> Path:
        """Каталог моделей сценария — фикстура (`CATALOG_FIXTURE_TEXT`), а
        не боевой `models.yaml` репозитория (SPEC
        01M3KE8ZJXFARS6KC441PCDCQV, требование 4).

        Зовётся тестом ЯВНО и только там, где предмет проверки — не состав
        боевого каталога: `config.MODELS` в `ALL_CONFIG_ATTRS` намеренно
        не входит, и процессной подмены этого пути у песочницы нет (см.
        комментарий к `CATALOG_FIXTURE_TEXT`). Патч снимается штатным
        `addCleanup`, так что в соседние тесты процесса каталог не течёт.

        Файл кладётся в `.artel/` песочницы, рядом с локальным слоем: в
        корне `self.root` он попадал бы в `git add -A`/`git status
        --porcelain` подклассов с настоящим репозиторием.
        """
        path = self.root / ".artel" / "models-fixture.yaml"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(CATALOG_FIXTURE_TEXT if text is None else text,
                        encoding="utf-8")
        patcher = mock.patch.object(config, "MODELS", path)
        patcher.start()
        self.addCleanup(patcher.stop)
        return path

    def _patched_path(self, attr: str) -> Path:
        return {
            "ROOT": self.root,
            "DB": self.root / ".artel" / "state.db",
            "TASKS": self.root / "tasks",
            "LOGS": self.root / ".artel" / "logs",
            "PROJECTS": self.root / ".artel" / "projects",
            "TARGETS": self.root / "targets.yaml",
            "ROLE_HOME": self.root / ".artel" / "home",
            "ROLE_CONFIG_DIR": self.root / ".artel" / "home" / ".claude",
            "BACKUP_MARKER": self.root / ".artel" / "backup-marker",
            "WORKTREES": self.root / ".artel" / "worktrees",
            "MODELS_LOCAL": self.root / ".artel" / "models.yaml",
        }[attr]

    def capture(self, fn, *args) -> str:
        return capture(fn, *args)


_REPO_ROOT = Path(__file__).resolve().parent.parent


class InitializedTmpRootTest(TmpRootTest):
    """`TmpRootTest` + `catalog.cmd_init` — каталог и БД проинициализированы
    (SPEC 01M2DC6SQVSANMECXPDZJDP75D, R8): тело `setUp` байт-в-байт
    повторялось в `tests/test_doctor.py` (`BranchFreshnessCheckTest`,
    `TaskCounterCheckTest`) и `tests/test_prune.py` (три класса)."""

    def setUp(self):
        super().setUp()
        capture(catalog.cmd_init)


class TaskSeededTmpRootTest(InitializedTmpRootTest):
    """`InitializedTmpRootTest` + одна заведённая задача `self.TASK` (SPEC
    01M2DC6SQVSANMECXPDZJDP75D, R8): тело `setUp` байт-в-байт повторялось
    в 13 классах (`tests/test_detached_cycle.py` ×4,
    `tests/test_doctor.py`, `tests/test_lease.py` ×6,
    `tests/test_parallel_limit.py`, `tests/test_zone_lock.py`) и, с
    точностью до обращения к `TASK` модульной константой вместо
    `self.TASK` (тот же литерал `"T001"`, дефолт этого класса), ещё в
    `tests/test_catalog_status_log.py` (×2) и
    `tests/test_store_journal.py`."""

    TASK = "T001"

    def setUp(self):
        super().setUp()
        store.insert_task(store.db(), self.TASK, "Задача", "in_dev",
                          "task/t001-zadacha", config.DEFAULT_TARGET, 25.0)


class BudgetSeededTmpRootTest(InitializedTmpRootTest):
    """Как `TaskSeededTmpRootTest`, но бюджет — `config.DEFAULT_BUDGET_USD`,
    не литерал (SPEC 01M2DC6SQVSANMECXPDZJDP75D, R8): тело `setUp`
    байт-в-байт повторялось в `tests/test_catalog_wave_breaker_status.py`,
    `tests/test_pause.py`, `tests/test_release.py`."""

    TASK = "T001"

    def setUp(self):
        super().setUp()
        store.insert_task(store.db(), self.TASK, "Задача", "in_dev",
                          "task/t001-zadacha", config.DEFAULT_TARGET,
                          config.DEFAULT_BUDGET_USD)


class SchemaTmpRootTest(TmpRootTest):
    """`TmpRootTest` + схема БД, без заведённой задачи (SPEC
    01M2DC6SQVSANMECXPDZJDP75D, R8): тело `setUp` байт-в-байт повторялось
    в 8 классах (`tests/test_alerts_wave_breaker.py`,
    `tests/test_diff_not_collected_alerts.py` ×2,
    `tests/test_doctor_wave_breaker.py`, `tests/test_notes.py`,
    `tests/test_runner_wave_breaker.py`, `tests/test_stall_alerts.py`
    ×2)."""

    def setUp(self):
        super().setUp()
        store.create_schema(store.db())


class _ConnSetupMixin:
    """`self.conn = store.db()` после `super().setUp()` (SPEC
    01M2DC6SQVSANMECXPDZJDP75D, R8): то же самое тело `setUp` нужно и
    `SchemaConnTmpRootTest` (цепочка без git), и `ConnRealGitSandbox`
    (цепочка с настоящим git) — двум РАЗНЫМ родословным `TmpRootTest`, не
    только его прямым потомкам; кооперативный `super()` в примеси
    подставляет нужного родителя каждого потомка через MRO."""

    def setUp(self):
        super().setUp()
        self.conn = store.db()


class SchemaConnTmpRootTest(_ConnSetupMixin, SchemaTmpRootTest):
    """`SchemaTmpRootTest` + соединение `self.conn` (SPEC
    01M2DC6SQVSANMECXPDZJDP75D, R8): тело `setUp` байт-в-байт повторялось
    в 5 классах (`tests/test_auto_escalated_return_rework_gate.py`,
    `tests/test_fsm_review_rework_gate.py`,
    `tests/test_fsm_review_rework_sha_gate.py`,
    `tests/test_program_spend_reseed.py`,
    `tests/test_spent_estimate_store.py`)."""


class SchemaSeededTmpRootTest(TmpRootTest):
    """`TmpRootTest` + схема БД + одна заведённая задача, БЕЗ
    `cmd_init` (SPEC 01M2DC6SQVSANMECXPDZJDP75D, R8) — отличие от
    `TaskSeededTmpRootTest` в первой строке тела (`create_schema`, не
    `cmd_init`): тело `setUp` байт-в-байт повторялось (с точностью до
    `self.TASK`/модульной константы `TASK`, тот же литерал `"T001"`,
    дефолт этого класса) в `tests/test_budget_live_lease_and_escalation.py`
    (×2), `tests/test_cas_set_state.py`, `tests/test_stall_alerts.py`."""

    TASK = "T001"

    def setUp(self):
        super().setUp()
        store.create_schema(store.db())
        store.insert_task(store.db(), self.TASK, "Задача", "in_dev",
                          "task/t001-zadacha", config.DEFAULT_TARGET, 25.0)


class TaskIdSchemaConnTmpRootTest(TmpRootTest):
    """`TmpRootTest` + схема БД + соединение + `self.task_id = "T001"` —
    задача НЕ заводится в `tasks` (SPEC 01M2DC6SQVSANMECXPDZJDP75D, R8):
    тело `setUp` байт-в-байт повторялось в
    `tests/test_mutation_claim_gate.py::MutationClaimGateGitFailureTest`
    и
    `tests/test_protected_paths_gate.py::ZonesGateProtectedPathPriorityTest`."""

    def setUp(self):
        super().setUp()
        store.create_schema(store.db())
        self.conn = store.db()
        self.task_id = "T001"


class DeveloperBriefTmpRootTest(TmpRootTest):
    """`TmpRootTest` + `templates/`/`skills/` реального репозитория +
    фикстуры брифа разработчика (SPEC 01M2DC6SQVSANMECXPDZJDP75D, R8):
    тело `setUp` байт-в-байт повторялось в `tests/test_agent_failure.py`,
    `tests/test_agent_log.py`, `tests/test_step_cost.py` — их локальные
    `_*TmpRootTest` (и общее для всех троих подмножество `PATCHED_ATTRS`
    — семь путей без `PROJECTS`/`TARGETS`/`BACKUP_MARKER`, ни один тест
    этих трёх файлов их не касается) заменены наследованием от этого
    класса целиком."""

    def setUp(self):
        super().setUp()
        shutil.copytree(_REPO_ROOT / "templates", self.root / "templates")
        shutil.copytree(_REPO_ROOT / "skills", self.root / "skills")
        seed_developer_brief_fixtures(self.root)


class RealGitSandbox(TmpRootTest):
    """`self.root` — свежий git-репозиторий с веткой main и одним коммитом.

    Общая часть двух копий (SPEC T089): предмет проверки у обоих исходных
    файлов — поведение относительно НАСТОЯЩЕГО git-репозитория, заглушкой
    (`fake_git`) это не изобразить. Файл-специфичную надстройку (методы
    `head`/`write_and_commit` или атрибуты `TASK`/`self.branch` и
    `commit_on_branch`) несёт локальный подкласс в каждом тестовом файле —
    здесь только то, что было byte-identical в обеих копиях.
    """

    # Клон артели — сам репозиторий песочницы (`link_artel_clone_to_root`).
    # `False` — сценарий ведёт область проекта сам: клон заводит пульт
    # (`init`/`new`) по `url` записи `targets.yaml`. Песочница области
    # проекта задачи 01M42PENCS26D0656X8FR7DFA7 (`ProjectAreaSandbox`,
    # долгоживущий файл — правке не подлежит) узнаётся по своему методу
    # `project_clone`.
    ARTEL_CLONE_IS_ROOT = True

    def setUp(self):
        # `super().setUp()` не зовётся — своего `setUp` целиком заменяет
        # `TmpRootTest.setUp` (нужен свой порядок: git-репозиторий раньше
        # патчей `ALL_CONFIG_ATTRS`).
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(resilient_tmp_cleanup, tmp)
        self.root = Path(tmp.name).resolve()

        shutil.copytree(_real_git_template(), self.root, dirs_exist_ok=True,
                        ignore=shutil.ignore_patterns("*.lock"))
        for attr in ALL_CONFIG_ATTRS:
            path = self._patched_path(attr)
            if attr == "TARGETS":
                # Декларация проектов — под игнорируемым `.artel/`, не в
                # дереве репозитория песочницы: посеянная запись артели
                # (`seed_artel_targets`, SPEC 01M45FJVGQT1K0P8HDEXZX6HS7)
                # иначе лежала бы неотслеживаемым файлом в `git status`.
                # Имя файла — не `targets.yaml`: `root/.artel/targets.yaml` —
                # адрес локального слоя (`targets.local_path()`, SPEC
                # 01M5SCGSQN0AT0B07H7M9803RA) песочниц с `TARGETS` в `root/`,
                # и посеянная запись артели читалась бы там как запись
                # локального слоя (ANSWER-3 задачи, п. 1).
                path = self.root / ".artel" / "repo-targets.yaml"
            patcher = mock.patch.object(config, attr, path)
            patcher.start()
            self.addCleanup(patcher.stop)
        isolate_prune_temp(self)
        isolate_keychain_and_role(self)

        # Схема БД (SPEC T090, `store.migrate`: «БД ещё не создана — схему
        # ставит init») — `CREATE TABLE IF NOT EXISTS` идемпотентна, так что
        # подклассы, зовущие `catalog.cmd_init` сами (посев счётчиков/
        # ролей/программного расхода — то, что схемой не является), делают
        # это поверх без конфликта. Без строки ниже любой прямой
        # `store.insert_task`/`catalog.cmd_new` до собственного `cmd_init`
        # подкласса падает `sqlite3.OperationalError: no such table: tasks`
        # (см. tasks/T094/acceptance_tests/_sandbox.py:
        # ExternalTargetGitSandbox — заводит внешний target напрямую через
        # store, не через cmd_init).
        store.create_schema(store.db())
        if self.ARTEL_CLONE_IS_ROOT and not hasattr(self, "project_clone"):
            link_artel_clone_to_root(self.root)
        # Запись артели с профилем тестов — тем же приёмом, что
        # `TmpRootTest.setUp` (SPEC 01M45FJVGQT1K0P8HDEXZX6HS7, требование 4).
        seed_artel_targets()

    def git(self, *args: str) -> str:
        res = subprocess.run(["git", *args], cwd=self.root,
                             capture_output=True, text=True)
        self.assertEqual(res.returncode, 0, f"git {' '.join(args)}: {res.stderr}")
        return res.stdout

    def checkout(self, branch: str, create: bool = False) -> None:
        args = ["checkout", "-q"]
        if create:
            args.append("-b")
        args.append(branch)
        self.git(*args)

    def add_synced_origin(self) -> Path:
        """Bare `origin`, синхронный с `config.MAIN_BRANCH` на момент
        вызова (SPEC 01M297HFSKV3GVZJ9YF20FZEZE, требование 1) — не
        автоматически в `setUp`, опционально: `workspace.ensure`,
        заводящий НОВУЮ ветку задачи, с этой задачи делает `git fetch
        origin <MAIN_BRANCH>` и именованно отказывается заводить ветку,
        если он не удался (AC-3) — подклассам, вызывающим `ensure()`
        напрямую против этой песочницы (не через `fake_git`/`SpyRun`),
        нужен настоящий origin. Подклассы, уже заводящие свой origin
        (артефактная синхронизация и т.п.), эту утилиту не зовут — второй
        `remote add origin` на тот же репозиторий отказал бы."""
        origin = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, origin, ignore_errors=True)
        git_dir = self.root / ".git"
        found = _synced_origin_template(git_dir, origin)
        if found is None:
            _push_synced_origin(origin, self.git)
            return origin
        template, head = found
        shutil.copytree(template.bare, origin, dirs_exist_ok=True,
                        ignore=shutil.ignore_patterns("*.lock"))
        with open(git_dir / "config", "ab") as local:
            local.write(template.config_suffix.replace(template.url_line,
                                                       _url_line(origin)))
        tracking = git_dir / "refs" / "remotes" / "origin" / config.MAIN_BRANCH
        tracking.parent.mkdir(parents=True, exist_ok=True)
        tracking.write_text(f"{head}\n", encoding="ascii")
        return origin


class ConnRealGitSandbox(_ConnSetupMixin, RealGitSandbox):
    """`RealGitSandbox` + соединение `self.conn` (SPEC
    01M2DC6SQVSANMECXPDZJDP75D, R8): тело `setUp` байт-в-байт повторялось
    в `tests/test_canary.py::MergesSinceLastGreenRunTest`,
    `tests/test_dry_run.py`, `tests/test_pin.py` (×2) — общее тело с
    `SchemaConnTmpRootTest` вынесено в `_ConnSetupMixin` выше (не
    прямой предок, но то же самое тело `setUp`)."""


class SyncedOriginConnSandbox(RealGitSandbox):
    """`RealGitSandbox` + соединение `self.conn` + синхронный origin
    (`add_synced_origin` выше) (SPEC 01M2DC6SQVSANMECXPDZJDP75D, R8):
    тело `setUp` байт-в-байт повторялось в
    `tests/test_doctor.py::CanaryTriggerCheckTest` и
    `tests/test_pin.py::PinUpdateRefusalMessageTest`."""

    def setUp(self):
        super().setUp()
        self.conn = store.db()
        self.add_synced_origin()


class OriginRealGitSandbox(RealGitSandbox):
    """`RealGitSandbox` + bare `origin`, готовый к явному вызову
    `add_origin()` — НЕ в `setUp`: часть сценариев (например
    `PushWithoutOriginTest`) умышленно заводится без origin (SPEC
    01M2DC6SQVSANMECXPDZJDP75D, R8) — метод `add_origin` байт-в-байт
    повторялся в
    `tests/test_artifact_branch_push.py::PushJournalSandbox` и
    `tests/test_doctor_artifact_branch_sync.py::ArtifactBranchSyncSandbox`."""

    def add_origin(self) -> str:
        self.bare = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.bare, ignore_errors=True)
        init_bare_origin(self.bare, self.git)
        self.git("remote", "add", "origin", self.bare)
        return self.bare


class AutoOriginSandbox(OriginRealGitSandbox):
    """`OriginRealGitSandbox`, но origin заводится сразу в `setUp` (SPEC
    01M2DC6SQVSANMECXPDZJDP75D, R8): тело `setUp` байт-в-байт повторялось
    в `tests/test_artifact_branch_push.py::PushSuccessTest` и
    `tests/test_doctor_artifact_branch_sync.py::ArtifactBranchSyncSandbox`
    — второй класс наследует этот класс напрямую, первый примешивает его
    поверх `PushJournalSandbox` кооперативным `super()` (только у ЭТОГО
    сценария среди наследников `PushJournalSandbox` origin нужен сразу;
    `PushWithoutOriginTest`/`PushNonFastForwardTest` — нет или с другой
    последовательностью, поэтому не сюда)."""

    def setUp(self):
        super().setUp()
        self.add_origin()


GITIGNORE_TEXT = "__pycache__/\n*.pyc\n*.log\ndropme/\n.artel/\n"


class GitignoreCommittedRealGitSandbox(RealGitSandbox):
    """`RealGitSandbox` + закоммиченный `.gitignore` пульта (SPEC
    01M2DC6SQVSANMECXPDZJDP75D, R8): тело `setUp` и константа
    `GITIGNORE_TEXT` байт-в-байт повторялись в
    `tests/test_doctor_fix_ignored_artifacts.py` и
    `tests/test_gitcmd_check_ignore.py`."""

    def setUp(self):
        super().setUp()
        template = _gitignore_template()
        if template is None:
            _commit_gitignore(self.root, self.git)
            return
        # Только замена `.git` целиком: копия поверх оставила бы в нём
        # объекты и ссылки корня, которых у шаблона нет.
        shutil.rmtree(self.root / ".git")
        shutil.copytree(template / ".git", self.root / ".git",
                        ignore=shutil.ignore_patterns("*.lock"))
        shutil.copy2(template / ".gitignore", self.root / ".gitignore")


def _commit_gitignore(root: Path, git) -> None:
    """Рецепт коммита `.gitignore` — один на прежний путь и на шаблон."""
    (root / ".gitignore").write_text(GITIGNORE_TEXT, encoding="utf-8")
    git("add", ".gitignore")
    git("commit", "-q", "-m", "gitignore")


def _gitignore_template() -> Path | None:
    """Шаблон корня `GitignoreCommittedRealGitSandbox` для окружения момента
    вызова либо `None` — прежний путь."""
    key = _stand_env_key()
    if key is None:
        return None
    if key not in _GITIGNORE_TEMPLATES:
        home = _template_dir("gitignore-")
        try:
            shutil.copytree(_real_git_template(), home, dirs_exist_ok=True,
                            ignore=shutil.ignore_patterns("*.lock"))
            _commit_gitignore(home, _real_git_in(home))
        except (subprocess.CalledProcessError, OSError):
            home = None
        _GITIGNORE_TEMPLATES[key] = home
    return _GITIGNORE_TEMPLATES[key]


def _loose_ref(git_dir: Path, ref: str) -> str | None:
    """sha отдельного файла ссылки без запуска git; `None` — файла нет или
    он не прочитан."""
    try:
        sha = (git_dir / ref).read_text(encoding="ascii").strip()
    except (OSError, UnicodeDecodeError):
        return None
    return sha if sha and all(c in "0123456789abcdef" for c in sha) else None


def _push_synced_origin(origin: Path, git) -> None:
    """Рецепт синхронного origin `add_synced_origin` — один на прежний путь
    и на шаблон."""
    init_bare_origin(origin, git)
    git("remote", "add", "origin", str(origin))
    git("push", "-q", "origin", f"{config.MAIN_BRANCH}:{config.MAIN_BRANCH}")


# Настройки, при которых `remote add`/`push` делают больше, чем записи копии:
# хуки, чужой `remote "origin"`, подключаемые файлы, иное хранилище ссылок.
_LOCAL_CONFIG_FALLBACK = (b"refstorage", b'[remote "origin"', b"[remote.origin",
                          b"[include", b"hookspath")
_GLOBAL_CONFIG_FALLBACK = (b"hookspath", b"templatedir", b'[remote "origin"',
                           b"[include")
_ENV_FALLBACK = ("GIT_CONFIG_PARAMETERS", "GIT_CONFIG_COUNT",
                 "GIT_TEMPLATE_DIR")
_PUSH_HOOKS = ("pre-push", "reference-transaction")


def _synced_origin_template(git_dir: Path, origin: Path):
    """(шаблон, HEAD) для копии origin `add_synced_origin` либо `None` —
    прежний путь. Состояние репозитория песочницы читается файлами `.git`,
    без запуска git."""
    key = _stand_env_key()
    if key is None or any(name in os.environ for name in _ENV_FALLBACK):
        return None
    if not _plain_config_value(str(origin)):
        return None
    texts = _global_git_config_texts()
    if texts is None or any(marker in text.lower()
                            for text in texts if text is not None
                            for marker in _GLOBAL_CONFIG_FALLBACK):
        return None
    main = config.MAIN_BRANCH
    try:
        head_ref = (git_dir / "HEAD").read_text(encoding="utf-8")
        local = (git_dir / "config").read_bytes().lower()
    except (OSError, UnicodeDecodeError):
        return None
    if head_ref != f"ref: refs/heads/{main}\n":
        return None
    if any(marker in local for marker in _LOCAL_CONFIG_FALLBACK):
        return None
    for name in _PUSH_HOOKS:
        hook = git_dir / "hooks" / name
        if hook.is_file() and os.access(hook, os.X_OK):
            return None
    head = _loose_ref(git_dir, f"refs/heads/{main}")
    if head is None:
        return None
    source = _real_git_template()
    if _loose_ref(source / ".git", f"refs/heads/{main}") != head:
        source = next((template for template in _GITIGNORE_TEMPLATES.values()
                       if template is not None and _loose_ref(
                           template / ".git", f"refs/heads/{main}") == head),
                      None)
    if source is None:
        return None
    cache_key = (key, head)
    if cache_key not in _SYNCED_ORIGIN_TEMPLATES:
        _SYNCED_ORIGIN_TEMPLATES[cache_key] = _build_synced_origin_template(
            source, head)
    template = _SYNCED_ORIGIN_TEMPLATES[cache_key]
    return None if template is None else (template, head)


def _build_synced_origin_template(source: Path, head: str):
    home = _template_dir("synced-origin-")
    work = home / "work"
    bare = home / "origin.git"
    try:
        shutil.copytree(source, work, ignore=shutil.ignore_patterns("*.lock"))
        bare.mkdir()
        before = (work / ".git" / "config").read_bytes()
        _push_synced_origin(bare, _real_git_in(work))
        after = (work / ".git" / "config").read_bytes()
    except (subprocess.CalledProcessError, OSError):
        return None
    suffix = after[len(before):]
    url_line = _url_line(bare)
    tracking = _loose_ref(work / ".git",
                          f"refs/remotes/origin/{config.MAIN_BRANCH}")
    if (not after.startswith(before) or suffix.count(url_line) != 1
            or tracking != head):
        return None
    return _SyncedOriginTemplate(bare, suffix, url_line)


def assert_acceptance_run_called(acc_run, tdir: Path, code_root: Path) -> None:
    """`acc_run` (мок `acceptance.run`) обязан быть позван РОВНО с этим
    `tdir` (первый позиционный аргумент) и этим `cwd` (именованный —
    `code_root` переименован в `cwd` задачей SPEC
    01M1R5B33CC7E6BZK085XV3ZCX, AC-11) — оба сверяются отдельно, не
    связкой (SPEC 01M1TKP45EM16ZMJGQKNZA5T7J, требование 1, AC-4): узел
    материализации планки (SPEC 01M1RNZ6V7TTTTYAHBMF8JBQQS) не имеет
    права спутать рабочий каталог кода задачи с временным каталогом ни
    по одному из двух аргументов."""
    acc_run.assert_called_once()
    called_tdir = acc_run.call_args[0][0]
    called_cwd = acc_run.call_args.kwargs.get("cwd")
    assert called_tdir == tdir, (
        f"acceptance.run вызван с tdir={called_tdir!r}, ожидался {tdir!r}")
    assert called_cwd == code_root, (
        f"acceptance.run вызван с cwd={called_cwd!r}, ожидался "
        f"cwd={code_root!r}")


_PLAN_READY_TEMPLATE = """---
task: {task}
type: plan
author_role: developer
status: ready
schema_version: 1
---

# PLAN: сценарий лёгкой песочницы переходов

## Подход

## Шаги

## Покрытие требований

## Влияние на систему
"""

_ACCEPTANCE_PLANK_SPEC_TEMPLATE = """---
task: {task}
type: spec
author_role: analyst
status: ready
schema_version: 2
---

# SPEC: планка

## Критерии приёмки

AC-1. ...
"""

_ACCEPTANCE_PLANK_STUB_TEST = """import unittest


class StubTest(unittest.TestCase):

    def test_stub(self):
        pass
"""


class LightTransitionSandbox(TmpRootTest):
    """Эталонная лёгкая песочница переходов FSM (SPEC
    01M1TKP45EM16ZMJGQKNZA5T7J, требование 1) — три копии одного и того же
    набора патчей/помощников устаревали одинаково («карта и подтяжка»
    01M1RA0R9A, «причина конфликта подтяжки» 01M1REVMB5, «свежесть ветки»
    01M1NBWP): здесь общий источник, локальный `_sandbox.py`/тестовый файл
    планки несёт только тонкую надстройку сценария (`skills/
    test-authoring.md`).

    Поверх `TmpRootTest` (десять путей `config`, `stack.check_stack`,
    плотницкий `SpyRun(passthrough_unknown=True)` на `gitcmd.subprocess.
    run` — довольно и для плотницких вызовов `catalog.cmd_new` здесь,
    настоящего `gitcmd.git`-трафика в этой песочнице нет ни одного:
    `gitcmd.git` подменён целиком, см. ниже) добавляет:

    - git-идентичность без реального репозитория (`gitcmd.git` ->
      `fake_git`);
    - диск как источник артефактов задачи (`gitcmd.show`/`gitcmd.
      ls_tree_files` -> `disk_backed_show`/`disk_backed_ls_tree_files` —
      `artifact_source.resolve` теперь всегда `foreign=True`, читает
      через эту пару);
    - рабочее дерево задачи как временный подкаталог, не боевой `git
      worktree add` (`workspace.ensure` -> `(self.wt_path, None)`);
    - заведомо не вырожденный origin (`fsm._origin_main_sha` -> константный
      sha) — сценарий «ветка не отстала» подключается через `gitcmd.
      commits_behind`, замокан отдельно каждым тестом, не здесь;
    - белый список безобидных `gitcmd.in_repo` (AC-3) с точкой расширения
      `self.in_repo_handlers` — список хуков `(repo, *args) ->
      CompletedProcess | None`, проверяемых ДО дефолтного ответа: не
      подошёл ни один хук — дефолт делегирует в уже подменённый
      `gitcmd.git("-C", str(repo), *args)` (`fake_git`, тот же приём, что
      настоящий необмокнутый `gitcmd.in_repo`), безусловный успех на
      `checkout`/`commit`/`add`/`reset`/`diff --cached`/`status
      --porcelain` — и на любой другой вызов, которого сценарий не
      предвидел, той же деградацией, что и у остального `gitcmd` (не
      падает «неожиданный вызов» на новом безобидном примитиве, класс
      дефекта из «Контекста» SPEC).
    """

    TASK_TITLE = "Лёгкая песочница переходов"

    def setUp(self):
        super().setUp()

        git_patcher = mock.patch.object(gitcmd, "git", fake_git)
        git_patcher.start()
        self.addCleanup(git_patcher.stop)

        origin_sha_patcher = mock.patch.object(
            fsm, "_origin_main_sha", return_value="deadbeefcafefeed")
        origin_sha_patcher.start()
        self.addCleanup(origin_sha_patcher.stop)

        show_patcher = mock.patch.object(gitcmd, "show", disk_backed_show)
        show_patcher.start()
        self.addCleanup(show_patcher.stop)
        ls_patcher = mock.patch.object(gitcmd, "ls_tree_files",
                                       disk_backed_ls_tree_files)
        ls_patcher.start()
        self.addCleanup(ls_patcher.stop)

        self.wt_path = self.root / "wt"
        wt_patcher = mock.patch.object(
            workspace, "ensure", lambda task_id, branch: (self.wt_path, None))
        wt_patcher.start()
        self.addCleanup(wt_patcher.stop)

        self.in_repo_handlers: list = []
        in_repo_patcher = mock.patch.object(
            gitcmd, "in_repo", side_effect=self._in_repo_side_effect)
        in_repo_patcher.start()
        self.addCleanup(in_repo_patcher.stop)

        self.capture(catalog.cmd_init)
        _, self.TASK = capture_new_task_id(catalog.cmd_new, self.TASK_TITLE)
        self.tdir = config.TASKS / self.TASK
        self.branch = self.task_row()["branch"]

    def _in_repo_side_effect(self, repo, *args) -> subprocess.CompletedProcess:
        for handler in self.in_repo_handlers:
            result = handler(repo, *args)
            if result is not None:
                return result
        return gitcmd.git("-C", str(repo), *args)

    def task_row(self):
        return store.db().execute(
            "SELECT * FROM tasks WHERE id=?", (self.TASK,)).fetchone()

    def state(self) -> str:
        return self.task_row()["state"]

    def set_state(self, state: str) -> None:
        conn = store.db()
        conn.execute("UPDATE tasks SET state=? WHERE id=?", (state, self.TASK))
        conn.commit()

    def write_plan_ready(self) -> None:
        self.tdir.mkdir(parents=True, exist_ok=True)
        (self.tdir / "PLAN.md").write_text(
            _PLAN_READY_TEMPLATE.format(task=self.TASK), encoding="utf-8")

    def write_acceptance_plank(self) -> None:
        """Кладёт `acceptance_tests/` c `SPEC.md` `schema_version: 2` без
        `skip_tests` + непустой `acceptance_tests/` (минимум один
        stub-тест) — обязаны быть на диске ДО перехода (`disk_backed_show`/
        `disk_backed_ls_tree_files` читают ИМЕННО диск, не настоящий git),
        иначе материализация планки (`acceptance.materialize_from_branch`)
        ничего не найдёт и переход уйдёт по вырожденной ветке «планка не
        найдена в источнике», минуя `acceptance.run` вовсе."""
        self.tdir.mkdir(parents=True, exist_ok=True)
        (self.tdir / "SPEC.md").write_text(
            _ACCEPTANCE_PLANK_SPEC_TEMPLATE.format(task=self.TASK),
            encoding="utf-8")
        tests_dir = self.tdir / "acceptance_tests"
        tests_dir.mkdir(parents=True, exist_ok=True)
        (tests_dir / "test_stub.py").write_text(
            _ACCEPTANCE_PLANK_STUB_TEST, encoding="utf-8")

    def advance_from_in_dev(self) -> str:
        self.write_plan_ready()
        self.set_state("in_dev")
        return self.capture(fsm.cmd_advance, self.TASK)


# --- Отпечаток состояния песочницы (SPEC 01M6XHM9QHEGDQ6FRA5Y8G12AQ)

# Файлы каталога песочницы, которые меняет само чтение: sqlite в режиме WAL
# оставляет `-wal`/`-shm`, обращение к БД может создать файл БД. Таблицы БД
# отпечаток снимает отдельно. Перечень закрыт (требование 3).
_SNAPSHOT_SKIPPED_SUFFIXES = (".db", ".db-wal", ".db-shm", ".db-journal")
_SNAPSHOT_SKIPPED_ENV = ("PYTEST_CURRENT_TEST",)
# Окружение git отпечатка: чтение не пишет индекс (`git status` и прочие
# «необязательные» записи), переменные адреса репозитория процесса не
# уводят `-C` в чужой каталог.
_SNAPSHOT_GIT_ENV_DROP = ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE",
                          "GIT_OBJECT_DIRECTORY", "GIT_COMMON_DIR")
_MISSING = object()


def _snapshot_git(repo: str, *args: str) -> str | None:
    env = {k: v for k, v in os.environ.items()
           if k not in _SNAPSHOT_GIT_ENV_DROP}
    env["GIT_OPTIONAL_LOCKS"] = "0"
    res = _REAL_RUN(["git", "-C", repo, *args], capture_output=True, env=env)
    if res.returncode != 0:
        return None
    return res.stdout.decode("utf-8", "surrogateescape")


def _sql_name(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


def _snapshot_db() -> dict | None:
    path = Path(config.DB)
    if not path.is_file():
        return None
    conn = store.db_readonly(path, rows=False)
    try:
        tables = [row[0] for row in conn.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table' "
            "ORDER BY name")]
        part = {}
        for table in tables:
            info = conn.execute(
                f"PRAGMA table_info({_sql_name(table)})").fetchall()
            key = sorted((row[5], row[1]) for row in info if row[5])
            order = (", ".join(_sql_name(name) for _, name in key)
                     if key else "rowid")
            part[table] = conn.execute(
                f"SELECT * FROM {_sql_name(table)} ORDER BY {order}").fetchall()
        return part
    finally:
        conn.close()


def _snapshot_entry(path: str):
    """(вид, размер, содержимое) файла; символьная ссылка не разыменовывается."""
    try:
        st = os.lstat(path)
    except FileNotFoundError:
        return None
    if os.path.islink(path):
        return ("link", st.st_size, os.readlink(path))
    if os.path.isdir(path):
        return ("dir", 0, None)
    with open(path, "rb") as fh:
        return ("file", st.st_size, fh.read())


def _is_bare_repo(path: str, dirnames: list, filenames: list) -> bool:
    return ("HEAD" in filenames and "objects" in dirnames
            and "refs" in dirnames and os.path.basename(path) != ".git")


def _snapshot_tree(root: Path) -> tuple[dict, set]:
    """Файлы каталога `root` без служебных каталогов git и файлов БД, и
    настоящие пути найденных в нём репозиториев. Символьные ссылки — файлы
    с содержимым-целью: обход по ним не идёт (`repo -> root`)."""
    files, repos = {}, set()
    for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
        if ".git" in dirnames or ".git" in filenames \
                or _is_bare_repo(dirpath, dirnames, filenames):
            repos.add(os.path.realpath(dirpath))
        dirnames[:] = sorted(name for name in dirnames if name != ".git")
        links = [name for name in dirnames
                 if os.path.islink(os.path.join(dirpath, name))]
        for name in sorted(filenames + links):
            if name == ".git" or name.endswith(_SNAPSHOT_SKIPPED_SUFFIXES):
                continue
            path = os.path.join(dirpath, name)
            files[Path(path).relative_to(root).as_posix()] = \
                _snapshot_entry(path)
    return files, repos


def _local_remote_paths(repo: str) -> list[str]:
    """Настоящие пути репозиториев, на которые указывают локальные адреса
    (путь или `file://`) удалённых репозитория `repo`."""
    out = _snapshot_git(repo, "config", "--get-regexp",
                        r"^remote\..*\.url$") or ""
    paths = []
    for line in out.splitlines():
        _, _, url = line.partition(" ")
        if url.startswith("file://"):
            path = urllib.parse.unquote(urllib.parse.urlparse(url).path)
        elif "://" in url or (not os.path.isabs(url) and ":" in url):
            continue
        else:
            path = os.path.join(repo, url)
        if os.path.isdir(path):
            paths.append(os.path.realpath(path))
    return paths


def _snapshot_repo(repo: str) -> dict:
    refs = {}
    for line in (_snapshot_git(repo, "for-each-ref",
                               "--format=%(refname)%00%(objectname)")
                 or "").splitlines():
        name, _, sha = line.partition("\0")
        refs[name] = sha
    head = _snapshot_git(repo, "symbolic-ref", "-q", "HEAD")
    if head is None:
        head = _snapshot_git(repo, "rev-parse", "--verify", "-q", "HEAD")
    part = {"refs": refs, "head": head, "index": None, "worktree": {}}
    if (_snapshot_git(repo, "rev-parse", "--is-bare-repository")
            or "").strip() == "true":
        return part
    # Индекс — записями `ls-files -s`, не байтами файла: `git status`
    # переписывает устаревший индекс, не меняя ни одной записи.
    index = _snapshot_git(repo, "ls-files", "-s", "-z")
    part["index"] = index
    for entry in sorted({item.partition("\t")[2]
                         for item in (index or "").split("\0") if item}):
        part["worktree"][entry] = _snapshot_entry(os.path.join(repo, entry))
    return part


def _snapshot_processes() -> list:
    """Живые дочерние процессы процесса теста: [(pid, команда)]. Сам `ps`
    исключён по своему pid; зомби — уже завершённые процессы — не живые.
    `ps` — полным путём: в `PATH` шага роли `/bin` нет."""
    ps = "/bin/ps" if os.path.exists("/bin/ps") else (_REAL_WHICH("ps") or "ps")
    proc = _REAL_POPEN([ps, "-A", "-ww", "-o", "pid=,ppid=,stat=,command="],
                       stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                       text=True, errors="replace")
    out, _ = proc.communicate(timeout=60)
    me, children = os.getpid(), []
    for line in out.splitlines():
        fields = line.split(None, 3)
        if len(fields) < 3 or not (fields[0].isdigit() and fields[1].isdigit()):
            continue
        pid, ppid, stat = int(fields[0]), int(fields[1]), fields[2]
        if ppid != me or pid == proc.pid or stat.startswith("Z"):
            continue
        children.append((pid, fields[3] if len(fields) > 3 else ""))
    return sorted(children)


def shared_state_snapshot(sb) -> dict:
    """Отпечаток общего состояния песочницы `sb` (SPEC
    01M6XHM9QHEGDQ6FRA5Y8G12AQ, требования 2-5, 8): словарь частей — таблицы
    БД пульта (`None` — файла БД нет; открытие `mode=ro` файл не создаёт),
    репозитории git по настоящему пути (под корнем и по локальным адресам
    их удалённых), файлы каталога песочницы, окружение процесса, текущий
    каталог, атрибуты `config` из `PATCHED_ATTRS`, дочерние процессы.
    Команды — настоящим запуском (`_REAL_RUN`/`_REAL_POPEN`), мимо подмен
    `subprocess.run` песочницы. Сам отпечаток состояния не меняет."""
    files, found = _snapshot_tree(Path(sb.root))
    queue, repos = sorted(found), {}
    while queue:
        repo = queue.pop(0)
        if repo in repos:
            continue
        repos[repo] = _snapshot_repo(repo)
        queue.extend(_local_remote_paths(repo))
    return {
        "db": _snapshot_db(),
        "repos": repos,
        "files": files,
        "env": {name: value for name, value in os.environ.items()
                if name not in _SNAPSHOT_SKIPPED_ENV},
        "cwd": os.getcwd(),
        "config": {name: getattr(config, name, _MISSING)
                   for name in type(sb).PATCHED_ATTRS},
        "processes": _snapshot_processes(),
    }


def _changed_keys(before: dict, after: dict) -> list:
    return [key for key in sorted(set(before) | set(after), key=str)
            if before.get(key, _MISSING) != after.get(key, _MISSING)]


def _shared_state_changes(before: dict, after: dict) -> list[str]:
    """Названия изменившихся частей отпечатка (требование 6)."""
    changes = []
    if before["db"] != after["db"]:
        tables = _changed_keys(before["db"] or {}, after["db"] or {})
        changes += [f"таблица {name}" for name in tables] or ["БД пульта"]
    empty = {"refs": {}, "head": None, "index": None, "worktree": {}}
    for repo in _changed_keys(before["repos"], after["repos"]):
        old = before["repos"].get(repo, empty)
        new = after["repos"].get(repo, empty)
        changes += [f"ссылка {name} репозитория {repo}"
                    for name in _changed_keys(old["refs"], new["refs"])]
        if old["head"] != new["head"]:
            changes.append(f"HEAD репозитория {repo}")
        if old["index"] != new["index"]:
            changes.append(f"индекс репозитория {repo}")
        changes += [f"рабочее дерево репозитория {repo}: {path}"
                    for path in _changed_keys(old["worktree"], new["worktree"])]
    changes += [f"файл {path}"
                for path in _changed_keys(before["files"], after["files"])]
    changes += [f"переменная окружения {name}"
                for name in _changed_keys(before["env"], after["env"])]
    changes += [f"атрибут config.{name}"
                for name in _changed_keys(before["config"], after["config"])]
    if before["cwd"] != after["cwd"]:
        changes.append("текущий каталог")
    changes += [f"процесс {pid} {command}" for pid, command in
                sorted(set(before["processes"]) ^ set(after["processes"]))]
    return changes

