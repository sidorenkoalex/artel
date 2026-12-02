"""Миссии developer, reviewer и spec_auditor у артели и у внешнего проекта — байт в байт прежние (AC-5).

Группа: разовый
Зелёный с рождения: эталоны сняты с кода базы (`orchestrator/role_prompt.py`, ветки developer, ревьювера и `_spec_auditor_mission`), на нём миссии и есть эталон; тест краснеет, только если правка задачи заденет чужую миссию.

Миссия собирается публичным `role_prompt.mission_brief_package` по строке
задачи из БД песочницы (фикстура `tmp_root`); брифы ролей и ревью-пакет
подменены пустыми. Сравнивается часть миссии до абзаца о команде
`knowledge` (`startswith(эталон + "\\n\\n")`), как `old_mission` в
`tests/test_01m5enwtdd8np9smpfx3jn08j9_author_mission.py`. verifier в
перечень не входит: своей ветки в `mission_brief_package` у него нет.
Идентификаторы задач и ветки — из `random`, зерно печатается и входит в
текст провала.
"""
import random
from unittest import mock

import pytest

from orchestrator import brief, config, review, role_prompt, store
from tests.sandbox import artel_target_entry, make_project_repo

CROCKFORD = "0123456789ABCDEFGHJKMNPQRSTVWXYZ"
LETTERS = "abcdefghijkmnpqrstuvwxyz"

SLED_ENTRY = """  {name}:
    forge: github
    url: file:///nonexistent/{name}
    base: {base}
    token_slot: {name}-token
    no_paths: []
    project_skills: []
    merge_gate: operator
    test_profile:
      command: [python3, -m, pytest]
      long_lived_dir: backend/tests
      long_lived_name: test_<id>_<name>.py
      weakening_scope: [backend/tests/**/*.py]
      mutation_claim_scope: [backend/tests/test_*.py]
      report: junit-xml
      install: []
"""

TEMPLATE_NOTE = ("Если вместо шаблона в брифе стоит пометка «шаблон "
                 "templates/<имя> не прочитан», прочитай этот файл "
                 "templates/<имя> с диска сам.")


@pytest.fixture
def seed():
    value = random.randrange(1 << 30)
    print(f"зерно: {value}")
    return value


@pytest.fixture
def world(tmp_root, seed):
    """Песочница: БД, артель и внешний проект с `test_profile` и клоном,
    брифы подменены пустыми; ничего не утверждает."""
    patchers = (
        mock.patch.object(brief, "developer_brief", return_value=""),
        mock.patch.object(brief, "spec_auditor_brief", return_value=""),
        mock.patch.object(brief, "step_notes_block", return_value=""),
        mock.patch.object(review, "review_package", return_value=""),
        mock.patch.object(review, "previous_verdict_sha", return_value=""))
    for patcher in patchers:
        patcher.start()
    rng = random.Random(seed)
    store.create_schema(store.db())
    sled = "s" + "".join(rng.choice(LETTERS) for _ in range(6))
    config.TARGETS.write_text(
        "targets:\n" + artel_target_entry()
        + SLED_ENTRY.format(name=sled, base=config.MAIN_BRANCH),
        encoding="utf-8")
    make_project_repo(sled, origin=False)
    yield {"rng": rng, "seed": seed, "conn": store.db(), "sled": sled}
    for patcher in reversed(patchers):
        patcher.stop()


def pult() -> str:
    return f"python3 {config.ROOT / 'orchestrator' / 'artel.py'}"


def developer(task_id: str, branch: str, t, artel: bool) -> str:
    ref = f"tasks/{task_id}"
    low = task_id.lower()
    if artel:
        brief_line = (
            "SPEC задачи, карта кодовой базы, конвенции проекта и шаблон "
            "templates/PLAN.md — целиком в БРИФЕ РОЛИ ниже, отдельно их "
            "читать не нужно.")
        directory, star = "tests", f"tests/test_{low}_*.py"
        guard = "scripts/guard.py"
    else:
        brief_line = (
            "SPEC задачи, конвенции проекта (файл пульта conventions.md, "
            "разобранный при Операторе) и шаблон templates/PLAN.md — "
            "целиком в БРИФЕ РОЛИ ниже, отдельно их читать не нужно; "
            "правила работы роли — в скилах пульта (СКИЛЫ РОЛИ ниже).")
        directory = "backend/tests"
        star = f"backend/tests/test_{low}_*.py"
        guard = f"командой пульта `{pult()} guard {task_id}`"
    pult_path = config.ROOT / "orchestrator" / "artel.py"
    suite = (
        f"Полный набор тестов гоняют CI и гейт приёмки — в шаге разработчика "
        f"новый полный прогон не запускай (`suite-run` без флагов роли "
        f"developer отказывает). Тесты затронутых модулей — `python3 -m "
        f"pytest tests/<файлы> …` в переднем плане; повтор только упавших — "
        f"`python3 {pult_path} suite-run {task_id} --failed` (работает только "
        f"после прогона Оператора или ревьювера: перечень упавших пишет "
        f"только `suite-run`), отчёт идущего прогона — `python3 {pult_path} "
        f"suite-run {task_id} --wait <минуты, не больше "
        f"{config.SUITE_RUN_MAX_WAIT_MIN}>`. Файлы tests/ в обход сторожа не "
        f"перечисляй и набор на пачки своими сценариями не дели.")
    return (
        f"Роль: разработчик. Задача {task_id}, ветка {branch} — "
        f"уже выписана в этом рабочем каталоге (собственный worktree "
        f"задачи). {brief_line}\n"
        f"{TEMPLATE_NOTE}\n"
        f"1) Изучи бриф.\n"
        f"2) Напиши {ref}/PLAN.md по шаблону PLAN из брифа.\n"
        f"3) Реализуй по плану + юнит-тесты. Если есть {ref}/REVIEW.md "
        f"со статусом changes_requested — сначала закрой замечания. Если "
        f"есть {ref}/acceptance_tests/ — они залочены (tasks/T023): "
        f"код чинится под них, их правка — эскалация, не правка."
        f" Долгоживущие файлы задачи в {directory}/ ({star}) "
        f"зафиксированы так же, как приёмочные тесты, — перечнем сумм под "
        f"тем же локом: их не правь, расхождение с ними эскалируй.\n"
        f"4) Прогони {guard} на своих "
        f"артефактах, поставь "
        f"PLAN.md status: ready. НЕ мержи. Коммитить код самому не "
        f"обязательно: код, оставленный в worktree незакоммиченным, по "
        f"итогам шага коммитит пульт в ветку задачи. tasks/<id>/ "
        f"коммитить не нужно — автокоммит оркестратора сам перенесёт "
        f"PLAN.md в артефактную ветку.\n"
        f"{suite}")


def reviewer(task_id: str, branch: str, t, artel: bool) -> str:
    ref = f"tasks/{task_id}"
    iteration = t["reviewed_iter"] + 1
    if artel:
        checks = ("Права не сужены: тесты, guard и другие исполняемые "
                  "проверки запускай, когда они доказывают или опровергают "
                  "замечание.")
    else:
        checks = (f"Исполняемые проверки доступны только командами пульта: "
                  f"`{pult()} guard {task_id} [<файл>]` — структура "
                  f"артефактов, `{pult()} plank-run {task_id} [<файл>]` — "
                  f"планка и долгоживущие файлы задачи; запускай их, когда "
                  f"они доказывают или опровергают замечание.")
    full_suite = (
        "Полный набор тестов в шаге ревью не запускай — ни командой пульта "
        "`suite-run`, ни `pytest` или `unittest` по всему `tests/`: его "
        "гоняют CI и гейты пульта (приёмка и мерж). В шаге — планка задачи "
        "и тесты файлов задачи.")
    return (
        f"Роль: ревьювер. Задача {task_id}, ветка {branch}. Свежий "
        f"контекст: всё нужное для ревью уже собрано в РЕВЬЮ-ПАКЕТЕ ниже "
        f"(SPEC, PLAN, прошлый REVIEW, форма вердикта, список изменённых "
        f"файлов, diff). "
        f"Работай от пакета, а не от обхода репозитория.\n"
        f"Файлы сверх пакета читай точечно и только когда без них не "
        f"проверить конкретное замечание; причину чтения называй в самом "
        f"замечании. {checks} "
        f"{full_suite}\n"
        f"Проведи обе фазы review-checklist (гейт плана + ревью MR) и "
        f"заполни {ref}/REVIEW.md по форме из пакета "
        f"(iteration: {iteration}). Код НЕ правь. Коммитить "
        f"REVIEW.md не нужно — автокоммит оркестратора сам перенесёт "
        f"его в артефактную ветку.")


def spec_auditor(task_id: str, branch: str, t, artel: bool) -> str:
    ref = f"tasks/{task_id}"
    sha = "(не записан — эскалируй)"
    depth = ("полный разбор — каждый из разделов «ТЗ и SPEC», «Факты "
             "против кода», «Проверяемость критериев», «Зоны», «Матрица "
             "неослабления», «Пути обхода гейтов» по существу, с "
             "проверкой по коду")
    context = "карта кодовой базы" if artel else "конвенции проекта"
    guard = ("scripts/guard.py" if artel
             else f"командой пульта `{pult()} guard {task_id} SPEC-AUDIT.md`")
    return (
        f"Роль: аудитор SPEC. Задача {task_id}, ветка {branch}. Ты — "
        f"независимая проверка SPEC аналитика до гейта SPEC: ТЗ, SPEC, ответы "
        f"Оператора, {context} и шаблон "
        f"templates/SPEC-AUDIT.md — в БРИФЕ РОЛИ ниже, код — в "
        f"рабочем каталоге.\n"
        f"{TEMPLATE_NOTE}\n"
        f"Проверяемая версия: sha содержимого {ref}/SPEC.md в ссылке "
        f"документов — {sha}.\n"
        f"Сработавшие сигналы глубины: нет.\n"
        f"Глубина: {depth}.\n"
        f"1) Заполни {ref}/SPEC-AUDIT.md по шаблону "
        f"SPEC-AUDIT.md из брифа: в «Вердикте» — перечень отклонений "
        f"со ссылками файл:строка; поля frontmatter — verdict (pass | "
        f"concerns | fail), signals (сигналы выше дословно) и spec_sha: "
        f"{sha}; status: ready.\n"
        f"2) Без ответа Оператора вердикт не вынести — status: escalate и "
        f"раздел «Эскалация» (skills/escalation-rules.md).\n"
        f"3) SPEC.md, ТЗ и код не правь: правка SPEC за визит аудита делает "
        f"вердикт недействительным. Прогони "
        f"{guard} на своём файле. "
        f"tasks/<id>/ коммитить не нужно — автокоммит оркестратора сам "
        f"перенесёт SPEC-AUDIT.md в артефактную ветку.")


EXPECTED = {"developer": ("in_dev", developer),
            "reviewer": ("review", reviewer),
            "spec_auditor": ("spec_audit", spec_auditor)}


@pytest.mark.parametrize("kind", ["artel", "test_profile"])
@pytest.mark.parametrize("role", ["developer", "reviewer", "spec_auditor"])
def test_ac5_other_role_missions_unchanged(world, role, kind):
    """Миссия developer, reviewer или spec_auditor у артели и у внешнего проекта до абзаца `knowledge` — эталон кода базы.

    Сценарий: у двух свежих задач проекта (артель либо запись с
    `test_profile`) в состоянии роли миссия начинается ровно с эталона,
    снятого с кода базы, и сразу за ним идёт пустая строка абзаца о
    команде `knowledge`.

    Ловит мутацию: правка задела чужую миссию — фраза о `budget_usd` или
    о стиле pytest попала в общий кусок текста, `artel` перепутан при
    передаче в новую функцию и сменил ветку `brief_line`/`guard` у
    разработчика или аудитора.
    """
    rng, seed, conn = world["rng"], world["seed"], world["conn"]
    target = config.DEFAULT_TARGET if kind == "artel" else world["sled"]
    state, build = EXPECTED[role]
    for _ in range(2):
        task_id = "01" + "".join(rng.choice(CROCKFORD) for _ in range(24))
        branch = (f"task/{task_id.lower()}-"
                  + "".join(rng.choice(LETTERS) for _ in range(6)))
        store.insert_task(conn, task_id, "Учебная задача", state, branch,
                          target, config.DEFAULT_BUDGET_USD)
        t = store.get_task(conn, task_id)
        mission, _brief, _package = role_prompt.mission_brief_package(
            conn, task_id, t, role, "/tmp/cwd-ac5")
        expected = build(task_id, branch, t, kind == "artel")
        assert mission.startswith(expected + "\n\n"), (
            f"зерно: {seed}; роль {role}, проект {kind}; ожидалось начало:\n"
            f"{expected}\n\nмиссия:\n{mission}")
