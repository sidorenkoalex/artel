"""Тесты команды `auto` — цикла до ближайшего гейта (см. tasks/T014/SPEC.md).

Реального CLI здесь нет: `cmd_run` подменяется заготовленным исходом шага,
поэтому проверяется именно цикл — условие выхода, лимит шагов, подсказки
Оператору и журнал, а не механика прогона агента (она своя у `cmd_run`:
tests/test_agent_log.py, tests/test_agent_failure.py, tests/test_step_cost.py).
Исключение — отказ по бюджету: там `cmd_run` настоящая, потому что предмет
теста в том, как auto реагирует на её отказ, а не на его имитацию.

НЕОСЛАБЛЯЕМЫЕ ТЕСТЫ (ADR-0002, принцип целостности): `AutoNeverPassesAGateTest`
кодирует инвариант «auto не проходит ручной гейт и не имеет пути мимо него»
(docs/design.md §4, tasks/T014/SPEC.md, требование 3). Ослабить, заскипать
или удалить его может только Оператор отдельным ADR; перечень «инвариант →
тест → откуда» — docs/invariants.md.
"""
import os
import shutil
import signal
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from orchestrator import (agent_log, alerts, auto, brief, budget,  # noqa: E402
                          catalog, ci, config, fsm, gitcmd, github_adapter,
                          pause, runner, store, zone_lock)
from orchestrator.advance_gates import zones  # noqa: E402
from tests.sandbox import (seed_artel_clone_stub,  # noqa: E402
                           seed_artel_targets)
from tests.sandbox import (SpyRun, TimeWithSleep, capture,  # noqa: E402
                           capture_new_task_id, disk_backed_ls_tree_files,
                           disk_backed_show, fake_git)

# Дефолтная CI-фикстура песочницы этого файла (SPEC T086): с этой задачи
# `verifying` больше не безусловная остановка `auto` — он опрашивает CI
# циклом (`orchestrator/auto.py`). Без мока `ci.verifying_status` любой
# тест этого файла, дошедший до `verifying` (а `FSM_STATES`-свипы делают
# это намеренно), поймал бы настоящий `VERIFYING_NONE` (fake_git отвечает
# отказом на `rev-parse --verify`, requirement AC-1 T048) — тот НЕ
# стоп-условие, и `_advance_verifying_poll` заснула бы взаправду на
# `config.VERIFYING_POLL_INTERVAL_SEC` навсегда. Красный — не зелёный:
# он воспроизводит СТАРОЕ поведение «стоп сразу, без цикла» (задача
# остаётся в verifying, агент не звался), которое большинство тестов
# этого файла уже ожидают по не связанной с CI причине; тесты, которым
# нужен другой исход, переопределяют мок сами.
_DEFAULT_VERIFYING_NOTE = "CI коммита aaaaaaaa не зелёный: guard=failure"


def _default_verifying_status(branch: str, repo=None) -> tuple[str, str]:
    return ci.VERIFYING_RED, _DEFAULT_VERIFYING_NOTE

REPO_ROOT = Path(__file__).resolve().parent.parent

# Настоящая `cmd_run`, снятая до подмены: тесту отказа по бюджету нужна она,
# а не фейк — предмет проверки в том, как auto реагирует на реальный отказ.
REAL_CMD_RUN = runner.cmd_run

# Все состояния FSM Фазы 0 — тот же список, что в tests/test_invariants.py:
# реестра состояний в коде нет, а свипы этого модуля должны идти по всем.
# `spec_audit` — аудит SPEC (SPEC 01M4MQAGRWMWR0GFDM9086P3TD, требование 20).
# `awaiting_human` — ожидание людей проекта (SPEC 01M5XZ9Z68V75VXF5Z66C708T4,
# требование 22).
FSM_STATES = ("spec_writing", "spec_audit", "spec_gate", "in_dev", "verifying",
              "review", "acceptance", "merge_gate", "awaiting_human", "done",
              "escalated", "killed")

# Заготовки валидны по guard: с T017 он вызывается на каждом переходе
# `advance`, и артефакт без обязательных секций цикл дальше не пускает.
PLAN_MD = """---
task: {task}
type: plan
author_role: developer
status: {status}
schema_version: 1
---

# PLAN: цикл auto

## Подход

## Шаги

## Покрытие требований

## Влияние на систему
"""

REVIEW_MD = """---
task: {task}
type: review
author_role: reviewer
status: {status}
iteration: {iteration}
schema_version: 1
---

# REVIEW: цикл auto

## Соответствие SPEC

## Замечания

## Вердикт

## Проверено исполнением
`python3 -m unittest discover -s tests` — зелёный.
"""


class FakeRun:
    """Подмена `cmd_run`: вместо агента — заготовленные исходы шагов.

    Каждый вызов берёт следующее действие сценария: так тест описывает, что
    агент «сделал» на шаге — дописал артефакт, уронил задачу в escalated или
    ничего. Кончился сценарий — шаг холостой, и это законный исход: агент,
    не доведший PLAN до ready, оставляет задачу там же, где она была.

    Свой потолок вызовов (`arm`) — не дубль лимита цикла, а способ его
    пришпилить: холостой шаг состояние не двигает, поэтому цикл без рабочего
    `AUTO_MAX_STEPS` крутился бы вечно, и тест лимита не падал бы, а висел —
    в CI это шесть часов молчания вместо красного прогона.

    Журналирует `agent run finished` под именем роли, активной на момент
    вызова (SPEC «регрессия №13» 01M1RHFRQ2C0P4A57XJJ1WZV8N) — тем же
    action/actor, что и настоящий `orchestrator/runner.py::_cmd_run`
    (успешное завершение шага, `rc=0`): гейт возврата в состояние роли
    (`orchestrator/auto.py::_role_step_since_state_entry`) ищет именно эту
    запись, и без неё холостые шаги этого фейка выглядели бы для гейта так,
    будто роль никогда не отрабатывала. Только если элемент сценария САМ
    ещё не журналировал такую запись (`agent_step` в `tasks/
    01M1RHFRQ2C0P4A57XJJ1WZV8N/acceptance_tests/_sandbox.py` делает это
    сам, под ролью, прочитанной ДО своего же эффекта, — второй, наш,
    журнал задвоил бы запись). Роль здесь тоже читается ДО эффекта
    сценария, не после: эффект может сам сменить состояние задачи
    (например, эскалировать её) — запись обязана называть роль ШАГА,
    который «только что отработал».
    """

    def __init__(self):
        self.script: list = []
        self.calls: list[str] = []
        self.limit: int | None = None

    def arm(self, steps: int) -> None:
        """Разрешает ещё `steps` вызовов — столько, сколько цикл вправе сделать."""
        self.limit = len(self.calls) + steps

    def __call__(self, task_id: str, session_id: str | None = None) -> None:
        if self.limit is not None and len(self.calls) >= self.limit:
            raise AssertionError(
                f"цикл не остановился: шагов больше {config.AUTO_MAX_STEPS}")
        self.calls.append(task_id)
        conn = store.db()
        role = runner.step_role(store.get_task(conn, task_id))
        journaled_before = len(store.task_steps(conn, task_id))
        if self.script:
            self.script.pop(0)()
        already = any(row["action"] == "agent run finished"
                     for row in store.task_steps(conn, task_id)[journaled_before:])
        if not already:
            store.journal(conn, task_id, role, "agent run finished",
                          "rc=0, тестовая заглушка цикла auto")


class SpyCommand:
    """Шпион вместо команды Оператора: вызов запоминается, тело не исполняется."""

    def __init__(self):
        self.calls: list[tuple] = []

    def __call__(self, *args, **kwargs) -> None:
        self.calls.append(args)


PRE_A4_SPEC_MD = """---
task: {task}
type: spec
author_role: analyst
status: approved
schema_version: 1
---

# SPEC: цикл auto
"""


class AutoCycleTest(unittest.TestCase):
    """Песочница цикла: БД и артефакты во временном каталоге, агент подменён."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        # `ROOT` тоже уводится (SPEC T049: холодный старт сканирует его для
        # посева счётчика — непропатченный ROOT читал бы реальное дерево
        # пульта); `templates/` копируется рядом, `cmd_new` продолжает
        # читать настоящий `templates/SPEC.md`, только уже из песочницы.
        shutil.copytree(REPO_ROOT / "templates", root / "templates")

        for attr, value in (("DB", root / ".artel" / "state.db"),
                            ("TASKS", root / "tasks"),
                            ("LOGS", root / ".artel" / "logs"),
                            ("ROOT", root),
                            ("PROJECTS", root / ".artel" / "projects"),
                            ("TARGETS", root / "targets.yaml"),
                            # Курируемый слой ролей (T019): каталог заводит
                            # запуск шага — пусть заводит в песочнице, а не
                            # в .artel/ репозитория.
                            ("ROLE_HOME", root / ".artel" / "home"),
                            ("ROLE_CONFIG_DIR",
                             root / ".artel" / "home" / ".claude"),
                            ("BACKUP_MARKER", root / ".artel" / "backup-marker"),
                            # `cmd_new` (SPEC T048) пишет TZ.md/SPEC.md в
                            # worktree — пусть тоже в песочницу, не в
                            # `.artel/worktrees/` репозитория.
                            ("WORKTREES", root / ".artel" / "worktrees")):
            self.patch_object(config, attr, value)
        # Модульные флаги останова цикла: SIGTERM, пойманный в другом тесте
        # того же процесса, не должен читаться здесь как «команда stop».
        self.patch_object(auto, "_stop_requested", False)
        self.patch_object(auto, "_zone_wait_sleeping", False)
        # Клон артели (ADR-0021 п.1, этап 2): ветка и рабочая копия задачи
        # живут в нём, `new` без клона отказывает — пустой настоящий
        # репозиторий песочницы.
        seed_artel_clone_stub()
        # Запись артели с профилем тестов (SPEC 01M45FJVGQT1K0P8HDEXZX6HS7,
        # требование 4): без профиля проверки тестов задачи артели отказывают.
        seed_artel_targets()

        # git настоящему репозиторию в этих тестах не нужен: цикл его не
        # зовёт, а команды внутри него (ревью-пакет, merge) либо подменены,
        # либо не должны случиться — и это проверяется по списку вызовов.
        self.patch_object(gitcmd, "git", fake_git)
        self.git_spy = SpyRun()
        self.patch_object(gitcmd.subprocess, "run", self.git_spy)

        # A7: `artifact_source.resolve` теперь ВСЕГДА возвращает
        # `foreign=True` — FSM читает SPEC/PLAN/REVIEW через `gitcmd.show`/
        # `gitcmd.ls_tree_files`, заглушенный выше `fake_git` вернул бы
        # пустышку вместо содержимого, которое кладёт на диск `write_plan`/
        # `write_review` (тот же класс дефекта, что и в `tests/
        # test_invariants.py::FsmTest`) — эта песочница ведёт ровно один
        # источник истины (диск `self.tdir`), настоящий git не заводится
        # (докстринг класса: «git настоящему репозиторию не нужен»).
        self.patch_object(gitcmd, "show", disk_backed_show)
        self.patch_object(gitcmd, "ls_tree_files", disk_backed_ls_tree_files)

        # SPEC T086: дефолтный CI красный (см. комментарий над модулем) —
        # тесты, которым нужен другой исход в verifying, патчат
        # `ci.verifying_status` заново поверх этого дефолта.
        self.patch_object(ci, "verifying_status", _default_verifying_status)

        self.agent = FakeRun()
        self.patch_object(runner, "cmd_run", self.agent)

        self.capture(catalog.cmd_init)
        _, self.TASK = capture_new_task_id(catalog.cmd_new, "Цикл auto")
        self.tdir = config.TASKS / self.TASK
        # С SPEC T048 `cmd_new` пишет артефакты в worktree, не на диск
        # main — тесты этого файла кладут PLAN.md/REVIEW.md/... напрямую
        # на диск (симуляция ветко-корректного fallback), каталог для них
        # заводит сам файл, не `cmd_new`.
        self.tdir.mkdir(parents=True, exist_ok=True)
        # SPEC до A4 (`schema_version: 1`) — планки не требует: прогон
        # приёмки в рабочей копии задачи читает SPEC, когда планки нет
        # (SPEC 01M45FJVGQT1K0P8HDEXZX6HS7, требование 6). Тест, которому
        # нужен свой SPEC, переписывает файл.
        (self.tdir / "SPEC.md").write_text(
            PRE_A4_SPEC_MD.format(task=self.TASK), encoding="utf-8")

    # ------------------------------------------------------------ утилиты

    def patch_object(self, target, attr: str, value) -> None:
        patcher = mock.patch.object(target, attr, value)
        patcher.start()
        self.addCleanup(patcher.stop)

    capture = staticmethod(capture)

    def auto(self) -> str:
        # Столько шагов цикл вправе сделать за вызов; шаг сверх этого — не
        # «долгий прогон», а неостановленный цикл, и тест обязан упасть сразу.
        self.agent.arm(config.AUTO_MAX_STEPS)
        return self.capture(auto.cmd_auto, self.TASK)

    def task_row(self) -> sqlite3.Row:
        return store.db().execute(
            "SELECT * FROM tasks WHERE id=?", (self.TASK,)).fetchone()

    def state(self) -> str:
        return self.task_row()["state"]

    def set_state(self, state: str, **fields) -> None:
        """Ставит состояние (и, если нужно, счётчики) в обход переходов."""
        conn = store.db()
        conn.execute("UPDATE tasks SET state=? WHERE id=?", (state, self.TASK))
        for column, value in fields.items():
            conn.execute(f"UPDATE tasks SET {column}=? WHERE id=?",
                         (value, self.TASK))
        conn.commit()

    def write_plan(self, status: str) -> None:
        (self.tdir / "PLAN.md").write_text(
            PLAN_MD.format(task=self.TASK, status=status), encoding="utf-8")

    def write_review(self, status: str, iteration: int) -> None:
        (self.tdir / "REVIEW.md").write_text(
            REVIEW_MD.format(task=self.TASK, status=status, iteration=iteration),
            encoding="utf-8")

    def journal_rows(self) -> list[tuple[str, str, str]]:
        return [(r["actor"], r["action"], r["detail"]) for r in store.db().execute(
            "SELECT actor, action, detail FROM steps WHERE task_id=? ORDER BY id",
            (self.TASK,))]

    def journal_detail(self, action: str) -> str:
        """Detail единственной записи журнала с таким action."""
        details = [d for _, a, d in self.journal_rows() if a == action]
        self.assertEqual(len(details), 1, f"записей «{action}»: {len(details)}")
        return details[0]


class AutoStopsWhereTheOperatorIsNeededTest(AutoCycleTest):
    """Требования 1, 2: цикл идёт по агентским состояниям и встаёт перед человеком."""

    def test_every_state_outside_state_role_stops_the_cycle(self):
        """Ни в одном неагентском состоянии цикл не делает шага."""
        for state in FSM_STATES:
            if state in config.STATE_ROLE:
                continue
            with self.subTest(состояние=state):
                self.set_state(state)
                self.agent.calls.clear()

                out = self.auto()

                self.assertEqual(self.agent.calls, [], f"из {state} запущен агент")
                self.assertEqual(self.state(), state)
                self.assertIn("auto остановлен", out)
                self.assertIn(f"состояние: {state}", out)

    def test_stop_names_the_reason_and_the_next_command(self):
        """Требование 2: итог, причина и следующая команда Оператора."""
        expected = {
            "spec_gate": "approve",
            "acceptance": "approve",
            "merge_gate": "approve",
            "escalated": "log",
            "spec_writing": "advance",
        }
        for state, command in expected.items():
            with self.subTest(состояние=state):
                self.set_state(state)

                out = self.auto()

                reason, _ = config.AUTO_STOP[state]
                self.assertIn(reason, out)
                self.assertIn("дальше:", out)
                self.assertIn(f"artel.py {command} {self.TASK}", out)

    def test_verifying_stop_names_reject_on_red_ci(self):
        """SPEC T086, требование 2/AC-4: `verifying` больше не берёт свою
        подсказку из `config.AUTO_STOP` (её там больше нет, см.
        `test_stop_table_covers_every_state_outside_state_role`) — на
        красном CI (дефолт песочницы этого файла) цикл называет reject."""
        self.set_state("verifying")

        out = self.auto()

        reason, _ = config.AUTO_STOP_VERIFYING_RED
        self.assertIn(reason, out)
        self.assertIn("дальше:", out)
        self.assertIn(f"artel.py reject {self.TASK}", out)

    def test_stop_table_covers_every_state_outside_state_role(self):
        """Полнота таблицы подсказок: состояние без строки — остановка без
        совета. Исключение — `verifying` (SPEC T086): та больше не
        безусловная остановка, у неё своя логика в `auto.py`, не запись в
        этом словаре (см. `AUTO_STOP_VERIFYING_RED`)."""
        self.assertEqual(set(config.AUTO_STOP),
                         set(FSM_STATES) - set(config.STATE_ROLE) - {"verifying"})

    def test_terminal_states_ask_for_nothing(self):
        for state in ("done", "killed"):
            with self.subTest(состояние=state):
                self.set_state(state)

                out = self.auto()

                self.assertIn("ничего не требуется", out)

    def test_cycle_runs_the_task_from_dev_to_verifying(self):
        """Критерий приёмки 1: от in_dev до verifying без ручных run и advance.

        ADR-0015 переставила `verifying` перед `review` (было — между
        `review` и `acceptance`, SPEC T079): PLAN уже `ready` с самого
        начала — предварительный advance проходит все семь переехавших
        рубежей `in_dev -> verifying` (роли не нужны) одним свободным
        переходом, роль `developer` не запускается вовсе. `verifying` не
        агентское состояние (нет роли, ждёт CI). С SPEC T086 auto не
        просто останавливается на входе в него — сам опрашивает CI циклом
        (`orchestrator/auto.py`); дефолт CI-фикстуры этого файла красный
        (см. комментарий у модуля), так что опрос стопорит цикл сразу же,
        не успев дойти до `review` (script для реценьювера не звучит) —
        только подсказка теперь называет `reject`, не общий текст
        `AUTO_STOP` (та запись для `verifying` удалена, см.
        `test_stop_table_covers_every_state_outside_state_role`).
        """
        self.write_plan("ready")
        self.set_state("in_dev")
        self.agent.script = [lambda: None, lambda: self.write_review("approved", 1)]

        out = self.auto()

        self.assertEqual(self.state(), "verifying")
        self.assertEqual(len(self.agent.calls), 0)
        self.assertIn(config.AUTO_STOP_VERIFYING_RED[0], out)

    def test_cycle_runs_the_task_from_dev_to_acceptance_when_ci_is_green(self):
        """SPEC T086, требование 1/AC-3: verifying достигнутый ИЗНУТРИ
        цикла (не только как стартовое состояние вызова) тоже не
        останавливает auto — зелёный CI уводит дальше, тем же вызовом.

        Регресс на риск конкретно этой реализации: специальная ветка
        `_cmd_auto` для `state == "verifying"` держится ОТДЕЛЬНЫМ
        дизъюнктом условия цикла (`role is not None or state ==
        "verifying"`), а не проверкой на входе в функцию — упусти это,
        и опрос сработал бы только когда verifying был стартовым
        состоянием, но не когда до него дошли через review.

        Ловит мутацию: дизъюнкт `state == "verifying"` убран из условия цикла
        `_cmd_auto` — verifying, достигнутый изнутри цикла, останавливает auto,
        и задача остаётся в `verifying`, не дойдя до `acceptance`.
        """
        self.patch_object(ci, "verifying_status",
                          lambda branch, repo=None: (ci.VERIFYING_GREEN,
                                          "CI коммита aaaaaaaa зелёный (2 проверок)"))
        self.write_plan("ready")
        self.set_state("in_dev")
        self.agent.script = [lambda: None, lambda: self.write_review("approved", 1)]

        out = self.auto()

        self.assertEqual(self.state(), "acceptance")
        self.assertEqual(len(self.agent.calls), 2)
        self.assertIn("приёмка — решение Оператора", out)

    def test_origin_push_check_runs_once_not_twice_on_the_way_to_acceptance(self):
        """Регресс REVIEW.md 01M1TQ0TRCZPRZX22C4084NCPB, итерация 1,
        замечание R1-F1 (blocker): сверка головы на origin
        (`github_adapter.ensure_head_in_origin`) — один из семи рубежей,
        переехавших с `in_dev -> review` на `in_dev -> verifying`
        (ADR-0015, требование 1) — должна звониться РОВНО один раз за
        весь проход `in_dev -> verifying -> review(approved) ->
        acceptance`, а не ещё раз на approved-ветке `review()`.

        Ловит мутацию: рубеж оставлен на старом месте (в `review()`)
        одновременно с новым (в `in_dev()`) — `call_count` вырос бы до 2.
        """
        spy = mock.MagicMock(wraps=github_adapter.ensure_head_in_origin)
        self.patch_object(github_adapter, "ensure_head_in_origin", spy)
        self.patch_object(ci, "verifying_status",
                          lambda branch, repo=None: (ci.VERIFYING_GREEN,
                                          "CI коммита aaaaaaaa зелёный (2 проверок)"))
        self.write_plan("ready")
        self.set_state("in_dev")
        self.agent.script = [lambda: None, lambda: self.write_review("approved", 1)]

        self.auto()

        self.assertEqual(self.state(), "acceptance")
        self.assertEqual(spy.call_count, 1,
                         "сверка головы на origin вызвана не ровно один раз")

    def test_review_iterations_are_passed_without_the_operator(self):
        """Замечания ревью — тоже агентские шаги: цикл их отрабатывает сам.

        CI зелёный мокается явно (SPEC T086 дефолт песочницы — красный):
        ADR-0015 поставила `verifying` перед `review` — без зелёного CI
        цикл встал бы на первом же входе в `verifying`, ни разу не дойдя
        до реценьювера, а предмет теста — именно повтор итерации ревью,
        не опрос CI.

        Ловит мутацию: вердикт `changes_requested` останавливает цикл на
        Операторе вместо возврата в `in_dev` к шагу developer — задача не
        доходит до `acceptance` за четыре агентских шага.
        """
        _registered_task_fixture(self)
        self.patch_object(ci, "verifying_status",
                          lambda branch, repo=None: (ci.VERIFYING_GREEN,
                                          "CI коммита aaaaaaaa зелёный (2 проверок)"))
        self.write_plan("ready")
        self.set_state("in_dev")
        self.agent.script = [
            lambda: None,                                    # разработчик
            lambda: self.write_review("changes_requested", 1),  # ревьювер: доработать
            lambda: None,                                    # разработчик
            lambda: self.write_review("approved", 2),        # ревьювер: принято
        ]

        self.auto()

        self.assertEqual(self.state(), "acceptance")
        self.assertEqual(len(self.agent.calls), 4)
        self.assertEqual(self.task_row()["review_iters"], 1)

    def test_fresh_task_first_developer_step_still_runs(self):
        """Регресс SPEC 01M1R8B3ZKXQT0Z0G6QQQDV906: PLAN.md ещё НЕ
        написан вовсе (свежая задача, developer ни разу не запускался) —
        предварительный `advance` из `in_dev` читает его с ветки-
        источника (`fsm._read_branch_text_or_refuse`) и журналирует
        «переход отклонён: дерево не на ветке задачи» (файла там нет).
        Это ТОТ ЖЕ класс, что и «PLAN.md не ready» (роль ещё не
        закончила), не «другой класс» требования 4 — иначе стоп-кран
        T038 остановил бы цикл на второй итерации ПЕРВОГО же вызова
        `auto` любой новой задачи, ни разу не дав developer'у написать
        план.

        ADR-0015: после того как developer напишет PLAN (единственный
        реальный вызов агента), предварительный advance следующей
        итерации проходит все переехавшие на `in_dev -> verifying`
        рубежи одним свободным переходом — `review` эта задача больше
        не посещает по пути, реценьювер не запускается (второй элемент
        `script` не звучит)."""
        self.set_state("in_dev")
        self.agent.script = [lambda: self.write_plan("ready"),
                             lambda: self.write_review("approved", 1)]

        self.auto()

        self.assertEqual(self.state(), "verifying")
        self.assertEqual(len(self.agent.calls), 1)

    def test_escalation_by_the_ceiling_names_budget(self):
        """Требование 2: у эскалации по потолку следующая команда — budget.

        approve здесь увёл бы Оператора по кругу: задача вернулась бы в работу,
        а следующий run снова отказался бы стартовать по тому же потолку.

        PLAN НЕ ready с самого начала (ADR-0015): `ready` увёл бы задачу
        свободным переходом в `verifying`, минуя саму роль developer, чей
        шаг и роняет бюджет — предмет теста именно в отказе ВНУТРИ шага.
        """
        self.set_state("in_dev", budget_usd=25.0, spent_usd=0.0)
        # Так задачу роняет enforce_budget: шаг стоил больше остатка потолка.
        self.agent.script = [lambda: self.set_state("escalated", spent_usd=26.0)]

        out = self.auto()

        self.assertEqual(self.state(), "escalated")
        self.assertIn(f"дальше: подними потолок: artel.py budget {self.TASK}", out)
        self.assertNotIn(f"artel.py approve {self.TASK}", out)

    def test_escalation_with_the_ceiling_intact_names_approve(self):
        """Вторая ветка: потолок цел (упал агент) — разбор через log и approve.

        PLAN НЕ ready с самого начала — тот же довод, что и у
        `test_escalation_by_the_ceiling_names_budget` (ADR-0015)."""
        self.set_state("in_dev", budget_usd=25.0, spent_usd=1.0)
        self.agent.script = [lambda: self.set_state("escalated")]

        out = self.auto()

        self.assertEqual(self.state(), "escalated")
        self.assertIn(f"artel.py approve {self.TASK}", out)
        self.assertNotIn(f"artel.py budget {self.TASK}", out)

    def test_escalation_inside_the_step_stops_the_cycle_before_advance(self):
        """Упавший агент уводит задачу в escalated — двигать её нечем и незачем.

        SPEC 01M1R8B3ZKXQT0Z0G6QQQDV906: `advance` теперь вызывается ДО
        шага роли (предварительно, требование 1) — единственный вызов
        `advance` этого сценария приходится именно на эту, предваряющую,
        точку (PLAN.md ещё не ready, класс требования 3 — роль всё равно
        запускается); после эскалации ВНУТРИ самого `cmd_run` роли у
        `escalated` уже нет, и цикл выходит, не долетая до ВТОРОГО вызова
        `advance`.
        """
        self.write_plan("ready")
        self.set_state("in_dev")
        self.agent.script = [lambda: self.set_state("escalated")]
        advance = SpyCommand()
        self.patch_object(fsm, "cmd_advance", advance)

        out = self.auto()

        self.assertEqual(self.state(), "escalated")
        self.assertEqual(len(advance.calls), 1,
                         "advance обязан вызваться один раз — предварительно, "
                         "до эскалации, не повторно уже из escalated")
        self.assertIn("эскалация — нужен Оператор", out)


class FakeAdvance:
    """Подмена `fsm.cmd_advance`: сценарий журналирует заданный текст
    `action` (или ничего) и всегда возвращает `False` — тот же по
    характеру исход, что и у настоящего отказа `advance`, отличного от
    отказа guard'ом (SPEC T038, требование 3: guard возвращает `True`,
    сюда не долетает).
    """

    def __init__(self):
        self.script: list = []
        self.calls = 0

    def __call__(self, task_id: str, session_id: str | None = None) -> bool:
        self.calls += 1
        action = self.script.pop(0) if self.script else None
        if action is not None:
            store.journal(store.db(), task_id, "fsm", action,
                          "деталь тестового отказа")
        return False


class AutoStopsOnRepeatedAdvanceRefusalTest(AutoCycleTest):
    """SPEC T038: стоп-кран по двум подряд отказам `advance` с тем же
    текстом `action` — инцидент T035 (11 повторов одного детерминированного
    отказа сожгли ~$9)."""

    def setUp(self):
        super().setUp()
        # Порог холостых шагов (SPEC 01M1KCSTBYF1CRJBSY4P6VYQEA, требование
        # 2, `config.AUTO_STALL_STEPS_LIMIT`, дефолт 5) — отдельный,
        # ортогональный этому классу стоп-триггер: несколько тестов ниже
        # намеренно гоняют цикл до `AUTO_MAX_STEPS` (30) НЕ журналируя
        # переход (проверяют, что стоп-кран требования 1 — сравнение
        # КЛАССОВ подряд — их не остановит раньше), и порог холостых
        # сработал бы первым, если его не поднять выше числового потолка
        # (у требования 2 свои тесты в приёмке этой задачи).
        self.patch_object(config, "AUTO_STALL_STEPS_LIMIT",
                          config.AUTO_MAX_STEPS + 1)
        self.write_plan("ready")
        self.set_state("in_dev")
        self.advance = FakeAdvance()
        self.patch_object(fsm, "cmd_advance", self.advance)

    def test_ac1_identical_refusal_twice_in_a_row_stops_the_cycle(self):
        """AC-1: остановка на отказе, задача — там же, где была перед
        ним; причина и подсказка — в выводе. «Рабочая копия артефактов
        грязная» — класс «чинит Оператор» (SPEC 01M446WEVJXARR5CDED8RE9CCR,
        AC-3): остановка на первом же отказе.

        Ловит мутацию: класс «чинит Оператор» получает холостой шаг до
        второго такого же отказа — `advance` вызвался бы дважды."""
        text = "переход отклонён: рабочая копия артефактов грязная"
        self.advance.script = [text, text]

        out = self.auto()

        self.assertEqual(self.advance.calls, 1,
                         "цикл не остановился на первом отказе «чинит Оператор»")
        self.assertEqual(self.state(), "in_dev")
        self.assertIn("auto остановлен", out)
        self.assertIn(text, out)
        self.assertIn(f"почини причину и повтори artel.py advance {self.TASK}",
                      out)

    def test_ac1_stop_is_journalled_with_the_reused_refusal_text(self):
        """Требование 2: причина остановки в журнале — текст, уже
        записанный `fsm`, не пересказ своими словами."""
        text = "переход отклонён: лок приёмочных тестов"
        self.advance.script = [text, text]

        self.auto()

        detail = self.journal_detail("auto остановлен")
        self.assertIn(text, detail)
        self.assertIn(f"почини причину и повтори artel.py advance {self.TASK}",
                      detail)

    def test_ac2_refusal_without_a_journal_entry_does_not_count(self):
        """AC-2 / требование 4: шаг без записи в журнал (агент ещё
        работает) не входит в серию — цикл идёт до штатного лимита."""
        self.advance.script = []  # ни разу не журналирует отказ

        out = self.auto()

        self.assertEqual(self.advance.calls, config.AUTO_MAX_STEPS)
        self.assertIn(f"лимит {config.AUTO_MAX_STEPS} шагов", out)
        self.assertNotIn(
            f"почини причину и повтори artel.py advance {self.TASK}", out)

    def test_ac3_two_different_refusal_texts_do_not_stop_the_cycle(self):
        """AC-3: разный текст на двух подряд шагах — не серия.

        Ловит мутацию: повтор-остановка класса «чинит роль» сравнивает не
        действие отказа, а сам факт отказа после шага роли — цикл
        остановился бы на втором отказе, не дойдя до лимита."""
        self.advance.script = [
            "переход отклонён: приёмочные тесты",
            "переход отклонён: трассируемость AC",
        ]

        out = self.auto()

        self.assertEqual(self.advance.calls, config.AUTO_MAX_STEPS,
                         "разные тексты отказа не должны были остановить цикл")
        self.assertIn(f"лимит {config.AUTO_MAX_STEPS} шагов", out)
        self.assertNotIn(
            f"почини причину и повтори artel.py advance {self.TASK}", out)

    def test_a_step_without_a_refusal_breaks_the_streak(self):
        """Требование 4: одинаковый отказ ДО и ПОСЛЕ холостого шага (агент
        ещё работает) — не подряд, стоп-кран не срабатывает."""
        text = "переход отклонён: дерево не на ветке задачи"
        self.advance.script = [text, None, text]

        out = self.auto()

        self.assertEqual(self.advance.calls, config.AUTO_MAX_STEPS,
                         "отказ через холостой шаг не должен был засчитаться")
        self.assertIn(f"лимит {config.AUTO_MAX_STEPS} шагов", out)
        self.assertNotIn(
            f"почини причину и повтори artel.py advance {self.TASK}", out)

    def test_progress_between_refusals_does_not_carry_the_streak_across_states(self):
        """Отказ до смены состояния не складывается с таким же по тексту
        отказом после неё в одну серию — прогресс между ними рвёт счёт.

        Шаг 1: отказ `text` в `in_dev`. Шаг 2: агент сам двигает состояние
        в `review` (роль `reviewer` там тоже есть — advance вызывается),
        отказа нет. Шаг 3: отказ тем же `text`, но уже в `review` — это
        первый отказ новой серии, не вторая половина старой.
        """
        text = "переход отклонён: приёмочные тесты"
        self.agent.script = [lambda: None, lambda: self.set_state("review"),
                             lambda: None]
        self.advance.script = [text, None, text]

        out = self.auto()

        self.assertEqual(self.advance.calls, config.AUTO_MAX_STEPS,
                         "отказ до смены состояния сложился с отказом после "
                         "неё в одну серию — цикл остановился раньше лимита")
        self.assertIn(f"лимит {config.AUTO_MAX_STEPS} шагов", out)
        self.assertNotIn(
            f"почини причину и повтори artel.py advance {self.TASK}", out)


class PreAdvanceStillTriesOnLegitFirstEntryTest(AutoCycleTest):
    """Регресс ANSWER-3 (SPEC «регрессия №13» 01M1RHFRQ2C0P4A57XJJ1WZV8N):
    рубеж требований 1-2 (`auto._role_step_since_state_entry`) не должен
    держать пред-advance на ЛЕГИТИМНОМ первом входе в `in_dev`
    (`tests_writing -> in_dev`, детэйл «приёмочные тесты готовы —
    трассируемость AC пройдена») — иначе журналируемый отказ ДРУГОГО
    класса (требование 4 — лок `acceptance_tests/` и подобные) никогда не
    встретится: developer стартует напрямую, минуя `advance` вовсе.

    Регрессия обнаружена приёмочной планкой задачи 01M1R8B3ZKXQT0Z0G6QQQDV906
    (AC-7, `test_ac7_lock_conflict_skips_developer_and_stops_on_the_repeat`)
    ПОСЛЕ approve этого REVIEW.md — рубеж, применённый ко ВСЯКОМУ входу в
    `in_dev` без разбора детэйла, ловил и этот класс тоже.
    """

    def setUp(self):
        super().setUp()
        self.patch_object(config, "AUTO_STALL_STEPS_LIMIT",
                          config.AUTO_MAX_STEPS + 1)
        self.write_plan("ready")
        self.set_state("in_dev")
        store.journal(store.db(), self.TASK, "fsm", "state -> in_dev",
                      "приёмочные тесты готовы — трассируемость AC пройдена")
        self.advance = FakeAdvance()
        self.patch_object(fsm, "cmd_advance", self.advance)

    def test_legit_first_entry_does_not_skip_the_pre_advance(self):
        """Ловит мутацию: рубеж срабатывает по одному лишь факту «нет
        завершённого шага developer с последней state -> in_dev», не
        различая легитимный первый вход и возврат с неотработанным
        основанием переделки — developer запустился бы напрямую,
        `self.agent.calls` не остался бы пустым."""
        text = "переход отклонён: лок приёмочных тестов"
        self.advance.script = [text, text]

        out = self.auto()

        self.assertEqual(
            self.agent.calls, [],
            "developer запущен напрямую — рубеж перехватил легитимный "
            "первый вход в in_dev, для которого advance не был вызван вовсе")
        self.assertEqual(self.advance.calls, 1,
                         "advance не был вызван — рубеж держал пред-advance")
        self.assertIn(text, out)


class AutoStopsOnBudgetRefusalTest(AutoCycleTest):
    """Требование 1: отказ `run` стартовать останавливает цикл, а не ретраится.

    `cmd_run` тут настоящая: предмет теста — реакция auto на её отказ по
    исчерпанному потолку (инвариант 9, docs/invariants.md), а имитация
    отказа доказывала бы только то, что тест умеет бросать SystemExit.
    """

    def setUp(self):
        super().setUp()
        # Поверх подмены базового класса — настоящая команда: до Popen она
        # не доходит, отказ случается на потолке.
        self.patch_object(runner, "cmd_run", REAL_CMD_RUN)
        # PLAN не ready (SPEC 01M1R8B3ZKXQT0Z0G6QQQDV906): предварительный
        # advance этой задачи вызывается ДО `cmd_run` — `ready` с самого
        # начала увёл бы задачу в `verifying` (ADR-0015) раньше, чем `run`
        # вообще получит шанс отказать по бюджету, а предмет теста именно
        # в этом отказе.
        self.write_plan("draft")
        self.set_state("in_dev", budget_usd=1.0, spent_usd=1.0)

    def test_cycle_stops_and_no_agent_starts(self):
        with mock.patch.object(runner, "spawn_agent") as popen:
            out = self.auto()

        popen.assert_not_called()
        self.assertEqual(self.state(), "in_dev", "задача осталась где стояла")
        self.assertIn("бюджет исчерпан", out)
        self.assertIn("run отказался стартовать", out)
        self.assertIn(f"artel.py budget {self.TASK}", out)

    def test_refusal_is_not_retried(self):
        """Отказ — причина остановки, а не повод зайти на второй круг."""
        with mock.patch.object(runner, "spawn_agent") as popen:
            self.auto()

        popen.assert_not_called()
        self.assertEqual(
            [a for _, a, _ in self.journal_rows()].count("auto остановлен"), 1)

    def test_refusal_lands_in_the_journal(self):
        with mock.patch.object(runner, "spawn_agent"):
            self.auto()

        self.assertIn("run отказался стартовать",
                      self.journal_detail("auto остановлен"))


class AutoStopsOnPauseRefusalTest(AutoCycleTest):
    """SPEC T070, требование 2: пауза, поставленная до старта `auto`,
    останавливает цикл на первой же попытке `run` — не после
    `AUTO_MAX_STEPS` попыток (регресс REVIEW.md итерации 1: `auto` не
    отличал отказ по паузе от «шаг ещё не готов» и прокручивал цикл до
    предела, а итоговое сообщение называло лимит шагов, а не паузу).

    `cmd_run` тут настоящая — по тому же доводу, что и у
    `AutoStopsOnBudgetRefusalTest`: имитация отказа доказывала бы только
    то, что тест умеет бросать `SystemExit`, а не то, что `auto`
    действительно отличает отказ по паузе от прочих.
    """

    def setUp(self):
        super().setUp()
        # Поверх подмены базового класса — настоящая команда: до Popen она
        # не доходит, отказ случается на пометке паузы.
        self.patch_object(runner, "cmd_run", REAL_CMD_RUN)
        # PLAN не ready — тот же довод, что и у AutoStopsOnBudgetRefusalTest:
        # предварительный advance не имеет права увести задачу в `verifying`
        # раньше, чем `run` получит шанс отказать по паузе.
        self.write_plan("draft")
        self.set_state("in_dev")
        pause.cmd_pause(self.TASK)

    def test_cycle_stops_on_the_first_attempt_and_no_agent_starts(self):
        with mock.patch.object(runner, "spawn_agent") as popen:
            out = self.auto()

        popen.assert_not_called()
        self.assertEqual(self.state(), "in_dev", "задача осталась где стояла")
        self.assertIn("задача на паузе", out)
        self.assertIn(f"artel.py resume {self.TASK}", out)

    def test_refusal_is_not_retried(self):
        """Отказ — причина остановки, а не повод крутиться до лимита шагов."""
        with mock.patch.object(runner, "spawn_agent") as popen:
            self.auto()

        popen.assert_not_called()
        self.assertEqual(
            [a for _, a, _ in self.journal_rows()]
            .count("run отклонён: задача на паузе"), 1,
            "run на паузе отказал больше одного раза за вызов auto")

    def test_final_message_names_pause_not_the_step_limit(self):
        with mock.patch.object(runner, "spawn_agent"):
            out = self.auto()

        # "лимит N шагов за вызов" тоже встречается на старте (информационная
        # строка) — предмет проверки в том, что СТОП не мотивирован лимитом.
        self.assertNotIn(f"лимит {config.AUTO_MAX_STEPS} шагов исчерпан", out)

    def test_refusal_lands_in_the_journal(self):
        with mock.patch.object(runner, "spawn_agent"):
            self.auto()

        self.assertIn("задача на паузе",
                      self.journal_detail("auto остановлен"))


class AutoStopsOnPauseAndBudgetTogetherTest(AutoCycleTest):
    """REVIEW.md T070, итерация 2, замечание 1 (major): пауза и исчерпанный
    бюджет — независимые пометки, Оператор вправе выставить обе одной и той
    же задаче (снизить потолок и поставить паузу — «остановить понадёжнее»).
    `budget_block` в `runner._cmd_run` проверяется РАНЬШЕ паузы (та же
    функция, budget выше по коду) — значит именно бюджет и есть настоящая
    причина этого конкретного отказа `run`, а не пауза, хотя пометка паузы
    тоже стоит. Итоговое сообщение обязано называть бюджет: `resume` его не
    решает, а старая реализация (опрос текущего `pause.is_paused` вместо
    разбора того, что журналировал именно этот вызов) называла бы паузу.
    """

    def setUp(self):
        super().setUp()
        self.patch_object(runner, "cmd_run", REAL_CMD_RUN)
        # PLAN не ready — тот же довод, что и у AutoStopsOnBudgetRefusalTest.
        self.write_plan("draft")
        self.set_state("in_dev", budget_usd=1.0, spent_usd=2.0)
        pause.cmd_pause(self.TASK)

    def test_final_message_names_budget_not_pause(self):
        with mock.patch.object(runner, "spawn_agent") as popen:
            out = self.auto()

        popen.assert_not_called()
        self.assertEqual(self.state(), "in_dev", "задача осталась где стояла")
        self.assertIn("run отказался стартовать", out)
        self.assertIn(f"artel.py budget {self.TASK}", out)
        self.assertNotIn("auto остановлен: задача на паузе", out)

    def test_journal_names_budget_not_pause(self):
        with mock.patch.object(runner, "spawn_agent"):
            self.auto()

        self.assertIn("run отказался стартовать",
                      self.journal_detail("auto остановлен"))


class AutoStopsOnWaveBreakerRefusalTest(AutoCycleTest):
    """01M1THKRK8HPXA7Y2SRB0RFTN2, требования 1, 3-4: открытый алерт
    стоп-крана self, заведённый до старта `auto`, останавливает цикл на
    первой же попытке `run` — тем же приёмом, что `AutoStopsOnPauseRefusalTest`
    уже применяет к паузе.

    `cmd_run` тут настоящая — по тому же доводу, что и у соседних классов
    этого файла: имитация отказа доказывала бы только то, что тест умеет
    бросать `SystemExit`, а не то, что `auto` действительно отличает
    отказ по стоп-крану от прочих.
    """

    def setUp(self):
        super().setUp()
        self.patch_object(runner, "cmd_run", REAL_CMD_RUN)
        # PLAN не ready — тот же довод, что и у AutoStopsOnPauseRefusalTest:
        # предварительный advance не имеет права увести задачу дальше
        # раньше, чем `run` получит шанс отказать по стоп-крану.
        self.write_plan("draft")
        self.set_state("in_dev")
        opened = alerts.raise_alert(
            store.db(), config.DEFAULT_TARGET, "incident", "wave_breaker",
            "стоп-кран волны: класс 1б у 3 задач за 15 минут")
        assert opened, "фикстура теста не смогла завести алерт"

    def test_cycle_stops_on_the_first_attempt_and_no_agent_starts(self):
        with mock.patch.object(runner, "spawn_agent") as popen:
            out = self.auto()

        popen.assert_not_called()
        self.assertEqual(self.state(), "in_dev", "задача осталась где стояла")
        self.assertIn("стоп-кран", out.lower())

    def test_refusal_is_not_retried(self):
        """Отказ — причина остановки, а не повод крутиться до лимита шагов."""
        with mock.patch.object(runner, "spawn_agent") as popen:
            self.auto()

        popen.assert_not_called()
        self.assertEqual(
            [a for _, a, _ in self.journal_rows()]
            .count(runner.WAVE_BREAKER_REFUSAL_ACTION), 1,
            "run на стоп-кране отказал больше одного раза за вызов auto")

    def test_no_attention_alert_is_raised_on_top_of_the_incident(self):
        """Причина уже видна первой строкой `doctor` и пометкой `status`
        — `auto` не дублирует уже открытый `kind=incident` алертом
        `kind=attention` (в отличие от большинства других причин
        остановки цикла).

        Ловит мутацию: если ветка стоп-крана внутри `_role_run_step`
        получит `alert=True` вместо `False`, число открытых
        `kind=attention` алертов вырастет с нуля до одного."""
        with mock.patch.object(runner, "spawn_agent"):
            self.auto()

        self.assertEqual(alerts.open_alerts(store.db(), "attention"), [])

    def test_final_message_names_wave_breaker_not_the_step_limit(self):
        with mock.patch.object(runner, "spawn_agent"):
            out = self.auto()

        # "лимит N шагов за вызов" тоже встречается на старте (информационная
        # строка) — предмет проверки в том, что СТОП не мотивирован лимитом.
        self.assertNotIn(f"лимит {config.AUTO_MAX_STEPS} шагов исчерпан", out)


class AutoStepLimitTest(AutoCycleTest):
    """Требование 4: у цикла числовой лимит, и по нему — Оператор, не ретрай."""

    def setUp(self):
        super().setUp()
        # PLAN не ready: шаг не двигает состояние, и цикл упирается в лимит —
        # ровно тот случай, ради которого лимит и стоит.
        #
        # Порог холостых шагов (SPEC 01M1KCSTBYF1CRJBSY4P6VYQEA, требование
        # 2, `config.AUTO_STALL_STEPS_LIMIT`, дефолт 5) — отдельный, более
        # ранний стоп-триггер для ЛЮБОЙ холостой серии; предмет ЭТОГО теста
        # — числовой потолок `AUTO_MAX_STEPS`, не он (у порога холостых свои
        # тесты в приёмке этой задачи). Патч поднимает порог выше
        # `AUTO_MAX_STEPS`, чтобы 30-шаговая холостая серия ниже
        # действительно дошла до числового потолка, а не до более раннего
        # порога холостых.
        self.patch_object(config, "AUTO_STALL_STEPS_LIMIT",
                          config.AUTO_MAX_STEPS + 1)
        self.write_plan("draft")
        self.set_state("in_dev")

    def test_cycle_stops_after_the_limit(self):
        out = self.auto()

        self.assertEqual(len(self.agent.calls), config.AUTO_MAX_STEPS)
        self.assertIn(f"лимит {config.AUTO_MAX_STEPS} шагов", out)

    def test_limit_is_not_an_escalation(self):
        """Задача остаётся в своём состоянии: лимит вызова — не сбой задачи."""
        out = self.auto()

        self.assertEqual(self.state(), "in_dev")
        self.assertIn(f"artel.py auto {self.TASK}", out)

    def test_limit_is_per_call(self):
        """Лимит считается заново: повторный вызов продолжает работу."""
        self.auto()

        self.auto()

        self.assertEqual(len(self.agent.calls), config.AUTO_MAX_STEPS * 2)

    def test_transitions_by_advance_alone_do_not_consume_the_step_limit(self):
        """Регресс REVIEW.md 01M1R8B3ZKXQT0Z0G6QQQDV906 итерации 1, R1-F1:
        предварительный `advance`, который сам переводит задачу дальше
        (артефакт уже готов — ни разу не позвал агента), не расходует
        `AUTO_MAX_STEPS`. PLAN.md готов с самого начала вызова (ADR-0015:
        все семь рубежей `in_dev -> verifying` переехали сюда и пройдены
        без роли) — цикл доходит до `verifying` без единого вызова агента,
        даже с лимитом `AUTO_MAX_STEPS == 1`: реализация, которая всё ещё
        тратит `steps` на переход-без-агента, исчерпала бы лимит на этом
        же свободном переходе и осталась бы в `in_dev`. REVIEW.md написан
        заранее — задел на случай, если CI окажется зелёным и цикл
        продолжит движение; красный дефолт песочницы (см. комментарий у
        модуля) держит задачу на `verifying`.

        Ловит мутацию: `steps += 1` до предварительного `advance` (старое
        место, до этого исправления) — цикл встал бы на «лимит 1 шагов
        исчерпан», оставшись в `in_dev`, вместо того чтобы дойти до
        `verifying`.
        """
        self.patch_object(config, "AUTO_MAX_STEPS", 1)
        self.write_plan("ready")
        self.write_review("approved", 1)
        self.set_state("in_dev")

        out = self.auto()

        self.assertEqual(self.agent.calls, [])
        self.assertEqual(self.state(), "verifying")
        self.assertNotIn("лимит 1 шагов за вызов исчерпан", out)


class AutoReportsTheCycleTest(AutoCycleTest):
    """Требования 5, 6: журнал старта и остановки, сводка переходов и логи."""

    def setUp(self):
        super().setUp()
        self.set_state("in_dev")
        # PLAN не ready с самого начала (SPEC 01M1R8B3ZKXQT0Z0G6QQQDV906):
        # предварительный advance иначе увёл бы задачу в `review` раньше
        # первого «настоящего» шага роли, который здесь и есть предмет
        # проверки. Два шага до приёмки: разработчик пишет план, ревьювер
        # одобряет. Цикл заканчивается осмысленной остановкой, а не
        # лимитом — иначе тесты этого класса проверяли бы вывод холостых
        # прогонов.
        self.agent.script = [lambda: self.write_plan("ready"),
                             lambda: self.write_review("approved", 1)]

    def test_step_summary_names_the_transition_and_the_log(self):
        """Требования 5, 6 (SPEC T038) + SPEC 01M1R8B3ZKXQT0Z0G6QQQDV906,
        требование 5: переход теперь называется отдельной строкой
        предварительного advance («шаг ... не нужен: переход выполнен...»,
        следующая итерация) — строка «auto шаг N/M» несёт саму роль и её
        лог; `before -> state` в ней совпадают, потому что advance по
        СВЕЖЕМУ результату этого шага случится уже на следующей итерации,
        не в этой же (AC-1 этой же задачи: `advance` — до `run`, не после).
        """
        log = agent_log.new_agent_log(self.TASK, "developer")

        out = self.auto()

        self.assertIn(f"шаг 1/{config.AUTO_MAX_STEPS}: developer in_dev -> "
                      f"in_dev", out)
        self.assertIn(f"лог: {log}", out)
        self.assertIn("шаг developer не нужен: переход выполнен по готовым "
                      "артефактам (in_dev -> verifying)", out)

    def test_step_without_a_log_does_not_break_the_summary(self):
        """Прогонов роли ещё не было — сводка печатается, цикл идёт дальше."""
        out = self.auto()

        self.assertIn("лог: —", out)
        self.assertEqual(self.state(), "verifying")

    def test_start_and_stop_are_journalled_by_the_operator(self):
        """Старт и остановка цикла — записи актора `operator`; деталь «auto
        старт» целиком — состояние, лимит шагов и pid процесса цикла (SPEC
        01M6HVPMYY2Q56JZ64KD28FTWK, требование 11; мандат ANSWER-3).

        Ловит мутацию: в детали «auto старт» нет суффикса «, pid <pid>» либо
        pid не процесса цикла.
        """
        self.auto()

        rows = self.journal_rows()
        self.assertIn(("operator", "auto старт",
                       f"состояние in_dev, лимит {config.AUTO_MAX_STEPS} шагов, "
                       f"pid {os.getpid()}"),
                      rows)
        self.assertEqual([(actor, action) for actor, action, _ in rows
                          if action == "auto остановлен"],
                         [("operator", "auto остановлен")])

    def test_stop_reason_is_in_the_journal_detail(self):
        """Требование 5: причина остановки — в detail, а не только на экране.

        SPEC T086: `verifying` больше не берёт подсказку из `config.
        AUTO_STOP` (записи для него там больше нет) — красный CI
        (дефолт песочницы этого файла) останавливает цикл своей веткой в
        `auto.py`, причина — `config.AUTO_STOP_VERIFYING_RED`.
        """
        self.auto()

        detail = self.journal_detail("auto остановлен")
        self.assertTrue(detail.startswith("verifying:"), detail)
        self.assertIn(config.AUTO_STOP_VERIFYING_RED[0], detail)


class AutoNeverPassesAGateTest(AutoCycleTest):
    """Инвариант: `auto` не проходит ручной гейт и не имеет пути мимо него.

    Источник: docs/design.md §4 (решения на гейтах — ручные всегда),
    README «Инварианты» 4 (молчание ≠ согласие), tasks/T014/SPEC.md,
    требование 3. Команда, которая сама себя двигает, опасна ровно одним —
    возможностью нажать approve за Оператора; здесь проверяется, что такой
    возможности у неё нет ни из одного состояния FSM.
    """

    GATES = ("spec_gate", "acceptance", "merge_gate")

    def setUp(self):
        super().setUp()
        # Артефакты готовы намеренно: гейт должен держаться решением
        # Оператора, а не отсутствием документов.
        self.write_plan("ready")
        self.write_review("approved", 1)

    def test_auto_calls_neither_approve_nor_reject_from_any_state(self):
        approve, reject = SpyCommand(), SpyCommand()
        self.patch_object(fsm, "cmd_approve", approve)
        self.patch_object(fsm, "cmd_reject", reject)

        for state in FSM_STATES:
            with self.subTest(состояние=state):
                # reviewed_iter=0: вердикт снова свежий, иначе цикл из review
                # упёрся бы в «уже учтён» и до гейта не дошёл.
                self.set_state(state, reviewed_iter=0)

                self.auto()

                self.assertEqual(approve.calls, [],
                                 f"auto из {state} вызвала approve")
                self.assertEqual(reject.calls, [],
                                 f"auto из {state} вызвала reject")

    def test_gate_stands_however_many_times_auto_is_called(self):
        """Повторный вызов — не согласие: гейт стоит, сколько auto ни зови."""
        for gate in self.GATES:
            with self.subTest(гейт=gate):
                self.set_state(gate, reviewed_iter=0)

                for _ in range(5):
                    self.auto()

                self.assertEqual(self.state(), gate)
                self.assertNotIn("merge", self.git_spy.git_subcommands())

    def test_cycle_stops_at_the_gate_it_reaches(self):
        """Дойдя до гейта своим ходом, цикл встаёт перед ним, а не проходит."""
        self.set_state("in_dev", reviewed_iter=0)

        self.auto()

        self.assertEqual(self.state(), "verifying",
                         "auto увела задачу дальше verifying")
        self.assertNotIn("merge", self.git_spy.git_subcommands())


class AutoLeaseTest(AutoCycleTest):
    """SPEC T044: `auto` берёт lease задачи один раз на весь цикл.

    Приёмочные тесты (tasks/T044/acceptance_tests) кроют AC-1..AC-4 через
    все семь команд сквозным путём с реальным `runner.cmd_run`; здесь —
    именно обёртка `auto.cmd_auto` в изоляции (агент подменён `FakeRun`,
    как и в остальных тестах этого файла), два её собственных края: отказ
    до первого шага цикла и освобождение по завершении.
    """

    def test_foreign_fresh_lease_refuses_before_the_first_step(self):
        self.set_state("in_dev")
        conn = store.db()
        conn.execute(
            "INSERT INTO leases (task_id, session_id, pid, hostname,"
            " heartbeat_ts) VALUES (?,?,?,?,?)",
            (self.TASK, "sess-holder", 999, "holder-host", store.now()))
        conn.commit()

        out = self.capture(auto.cmd_auto, self.TASK, "sess-caller")

        self.assertIn("sess-holder", out)
        self.assertIn("holder-host", out)
        self.assertEqual(self.agent.calls, [], "auto запустила шаг при чужом lease")
        self.assertEqual(self.state(), "in_dev")

    def test_own_fresh_lease_is_released_when_the_cycle_stops(self):
        """Гейт без единого шага (роли нет с самого начала) — lease всё
        равно взят и отпущен: следующая сессия его не встречает."""
        self.set_state("spec_gate", reviewed_iter=0)

        self.capture(auto.cmd_auto, self.TASK, "sess-a")

        self.assertIsNone(store.lease_row(store.db(), self.TASK),
                          "cmd_auto не отпустила взятый ею с нуля lease")


class WaitForZoneTest(AutoCycleTest):
    """`auto._wait_for_zone` (SPEC 01M1VBEAWZW4EBZHKMGNBBK648, требования
    1-3, AC-1..AC-4, AC-8а/б) в изоляции от остального цикла `_cmd_auto`:
    опрос, атрибуция держателя при передаче зоны между конкурентами,
    потолок ожидания и потеря lease во время ожидания.

    Приёмочные тесты (tasks/01M1VBEAWZW4EBZHKMGNBBK648/acceptance_tests)
    кроют AC-1..AC-4/AC-8а/б сквозным путём через `auto`/`status`, но ни
    один из десяти файлов не заводит сценарий передачи зоны между ДВУМЯ
    конкурентами одновременно (REVIEW.md, R1-F1 — воспроизведено там
    вручную, не тестом) — этот класс ловит именно его.
    """

    def _seed_occupier(self, task_id: str, zones: str) -> str:
        store.insert_task(store.db(), task_id, f"Другая {task_id}", "in_dev",
                          f"task/{task_id.lower()}-fake", config.DEFAULT_TARGET,
                          config.DEFAULT_BUDGET_USD)
        store.update_task(store.db(), task_id, zones=zones)
        store.journal(store.db(), task_id, "developer", "agent run started", "")
        return task_id

    def setUp(self):
        super().setUp()
        self.set_state("in_dev")
        store.update_task(store.db(), self.TASK, zones="a/b")

    def test_exit_record_names_the_actual_last_holder_on_handoff(self):
        """R1-F1: запись выхода из ожидания называет держателя, последним
        освободившего зону, а не первоначального.

        Ловит мутацию: `occupier_id` не обновляется на каждой итерации
        опроса (R1-F1) — запись выхода назвала бы ПЕРВОНАЧАЛЬНОГО
        держателя (T9AAA), хотя зону последним держал и освободил T9BBB,
        и `assertIn(second, ...)` покраснеет.
        """
        first = self._seed_occupier("T9AAA", "a/b")
        second = self._seed_occupier("T9BBB", "a/b")
        calls = {"n": 0}

        def fake_sleep(_):
            calls["n"] += 1
            conn = store.db()
            released = first if calls["n"] == 1 else second
            conn.execute("UPDATE tasks SET state='done' WHERE id=?", (released,))
            conn.commit()

        self.patch_object(auto, "time", TimeWithSleep(fake_sleep))

        result = auto._wait_for_zone(store.db(), self.TASK, "sess-1", "in_dev")

        self.assertIsNone(result)
        exit_actions = [action for _, action, _ in self.journal_rows()
                        if action.startswith("зона свободна через")]
        self.assertEqual(len(exit_actions), 1, exit_actions)
        self.assertIn(second, exit_actions[0])
        self.assertNotIn(first, exit_actions[0])

    def test_enter_and_exit_are_journaled_exactly_once(self):
        """AC-2/AC-3: ровно одна запись входа и ровно одна запись выхода —
        независимо от числа опросов внутри ожидания.

        Ловит мутацию: запись входа «ждёт зоны …» перенесена внутрь цикла
        опроса (пишется на каждой паузе) — записей входа станет три, и
        `assertEqual(len(enters), 1)` покраснеет.
        """
        occupier = self._seed_occupier("T9AAA", "a/b")
        calls = {"n": 0}

        def fake_sleep(_):
            calls["n"] += 1
            if calls["n"] >= 3:
                conn = store.db()
                conn.execute("UPDATE tasks SET state='done' WHERE id=?", (occupier,))
                conn.commit()

        self.patch_object(auto, "time", TimeWithSleep(fake_sleep))

        auto._wait_for_zone(store.db(), self.TASK, "sess-1", "in_dev")

        actions = [action for _, action, _ in self.journal_rows()]
        enters = [a for a in actions if a.startswith("ждёт зоны ")]
        exits = [a for a in actions if a.startswith("зона свободна через")]
        self.assertEqual(len(enters), 1, actions)
        self.assertEqual(len(exits), 1, actions)

    def test_ceiling_stops_the_cycle_without_escalating(self):
        """AC-4/AC-8б: потолок исчерпан — цикл останавливается именованной
        причиной, задача остаётся в переданном состоянии (не эскалирует)."""
        self._seed_occupier("T9AAA", "a/b")
        self.patch_object(config, "ZONE_WAIT_MAX_SEC", 0)

        result = auto._wait_for_zone(store.db(), self.TASK, "sess-1", "in_dev")

        self.assertIsInstance(result, auto.Stop)
        self.assertEqual(result.state, "in_dev")
        self.assertIn("потолок ожидания зоны исчерпан", result.reason)
        self.assertEqual(self.state(), "in_dev")

    def test_lease_lost_during_wait_stops_the_cycle_named(self):
        """R1-F2: чужая живая сессия перехватывает lease этой задачи прямо
        во время ожидания — цикл обязан остановиться именованной причиной,
        не продолжать опрос как ни в чём не бывало.

        Ловит мутацию: проверка `lease.acquire` после паузы убрана из цикла
        ожидания — опрос не остановится именованной причиной с
        `sess-other`, и тест покраснеет.
        """
        self._seed_occupier("T9AAA", "a/b")

        def fake_sleep(_):
            conn = store.db()
            conn.execute(
                "INSERT INTO leases (task_id, session_id, pid, hostname,"
                " heartbeat_ts) VALUES (?,?,?,?,?)",
                (self.TASK, "sess-other", 999, "other-host", store.now()))
            conn.commit()

        self.patch_object(auto, "time", TimeWithSleep(fake_sleep))

        result = auto._wait_for_zone(store.db(), self.TASK, "sess-mine", "in_dev")

        self.assertIsInstance(result, auto.Stop)
        self.assertIn("lease", result.reason)
        self.assertIn("sess-other", result.reason)


class ZoneWaitStopTest(AutoCycleTest):
    """Команда `stop` во время ожидания занятой зоны (ANSWER-2 задачи
    01M3KHQS7EQTHDT1RGCNH4KGTW, решение Оператора 28.09.2026, п.1-3):
    сигнал прерывает сон между опросами, а не ждёт границы между шагами,
    на которой ожидающий цикл окажется лишь через часы.

    Зона во всех сценариях остаётся занятой до конца, а потолок
    `config.ZONE_WAIT_MAX_SEC` — боевым: предмет проверки — выход из
    ожидания БЕЗ освобождения зоны и БЕЗ исчерпания потолка.
    """

    ZONE = "a/b"
    OCCUPIER = "T9CCC"

    def setUp(self):
        super().setUp()
        self.set_state("in_dev")
        store.update_task(store.db(), self.TASK, zones=self.ZONE)
        conn = store.db()
        store.insert_task(conn, self.OCCUPIER, "Держатель", "in_dev",
                          f"task/{self.OCCUPIER.lower()}-fake",
                          config.DEFAULT_TARGET, config.DEFAULT_BUDGET_USD)
        store.update_task(conn, self.OCCUPIER, zones=self.ZONE)
        store.journal(conn, self.OCCUPIER, "developer", "agent run started", "")
        # Флаги модульного уровня (сигнал асинхронный, локальным флагом
        # функции он не адресуем) — вернуть как были, иначе взведённый в
        # сценарии флаг утечёт в соседние тесты файла.
        self.addCleanup(setattr, auto, "_stop_requested", auto._stop_requested)
        self.addCleanup(setattr, auto, "_zone_wait_sleeping",
                        auto._zone_wait_sleeping)

    def test_signal_during_the_poll_sleep_aborts_it_and_stops_the_wait(self):
        """Сигнал приходит, пока цикл спит между опросами занятой зоны:
        сон обрывается на месте, ожидание возвращает именованную
        остановку (та же причина, что у `stop` на границе шагов, без
        алерта буксования), задача остаётся в своём состоянии.

        Ловит мутацию: `_on_sigterm` перестаёт бросать
        `_StopDuringZoneWait` (обработчик снова только помечает флаг) —
        сон досыпает интервал до конца, что здесь видно как строка
        `slept_through` после вызова обработчика; настоящий `time.sleep`
        до неё не добрался бы, и `stop` стоил бы Оператору целого
        `config.ZONE_WAIT_POLL_SEC` на каждом опросе.
        """
        sleeps, slept_through = [], []

        def fake_sleep(seconds):
            sleeps.append(seconds)
            auto._on_sigterm(signal.SIGTERM, None)
            slept_through.append(seconds)

        self.patch_object(auto, "time", TimeWithSleep(fake_sleep))

        result = auto._wait_for_zone(store.db(), self.TASK, "sess-1", "in_dev")

        self.assertIsInstance(result, auto.Stop)
        self.assertEqual(result.reason, auto._STOP_COMMAND_REASON)
        self.assertFalse(result.alert)
        self.assertEqual(result.state, "in_dev")
        self.assertEqual(self.state(), "in_dev")
        self.assertEqual(sleeps, [config.ZONE_WAIT_POLL_SEC],
                         "опрос ожидания перестал быть одной паузой ровно в "
                         "config.ZONE_WAIT_POLL_SEC")
        self.assertEqual(slept_through, [],
                         "сигнал не прервал сон между опросами — цикл досыпал "
                         "интервал до конца")

    def test_stop_asked_before_the_sleep_returns_without_sleeping_at_all(self):
        """Сигнал успел прийти до того, как ожидание дошло до паузы
        (например, между опросами): выход тот же и без единого сна.

        Ловит мутацию: проверка `_stop_requested` убрана из верха цикла
        ожидания и из `_sleep_until_next_poll` — взведённый флаг уводит
        цикл в очередную паузу, и `stop` снова слышен не раньше
        следующего опроса (здесь — непустой список `sleeps`).
        """
        sleeps = []
        self.patch_object(auto, "time", TimeWithSleep(sleeps.append))
        auto._stop_requested = True

        result = auto._wait_for_zone(store.db(), self.TASK, "sess-1", "in_dev")

        self.assertIsInstance(result, auto.Stop)
        self.assertEqual(result.reason, auto._STOP_COMMAND_REASON)
        self.assertEqual(sleeps, [])

    def test_stop_in_the_wait_ends_the_whole_cycle_without_escalating(self):
        """Сквозь весь цикл (ANSWER-2, п.2-3): вызов `auto` без флага на
        занятой зоне уходит в ожидание, `stop` прерывает его, и цикл
        завершается именованной причиной — задача остаётся `in_dev`, не
        эскалирует, роль не стартует ни разу, зона так и занята.

        Ловит мутацию: `_wait_for_zone` возвращает на прерванном
        ожидании `None` (как на освободившейся зоне) вместо `Stop` —
        цикл повторил бы `run` на всё ещё занятой зоне вместо остановки,
        и записи «auto остановлен: … штатная остановка — команда stop» в
        журнале не было бы.
        """
        def cmd_run_refusing_busy_zone(task_id, session_id=None):
            conn = store.db()
            refusal = zone_lock.refusal(conn, task_id,
                                        store.get_task(conn, task_id))
            if refusal is not None:
                store.journal(conn, task_id, "developer",
                              zone_lock.REFUSAL_ACTION, refusal)
                raise SystemExit(refusal)
            return self.agent(task_id, session_id=session_id)

        def fake_sleep(seconds):
            if seconds != config.ZONE_WAIT_POLL_SEC:
                return
            auto._on_sigterm(signal.SIGTERM, None)

        self.write_plan("draft")
        self.patch_object(runner, "cmd_run", cmd_run_refusing_busy_zone)
        self.patch_object(auto, "time", TimeWithSleep(fake_sleep))

        out = self.auto()

        actions = [action for _, action, _ in self.journal_rows()]
        self.assertIn(
            zone_lock.wait_enter_action(self.ZONE, self.OCCUPIER, "in_dev"),
            actions, f"цикл не вошёл в ожидание зоны; вывод: {out!r}")
        self.assertEqual(
            self.journal_detail("auto остановлен"),
            f"in_dev: {auto._STOP_COMMAND_REASON}",
            f"цикл остановлен не по команде stop; вывод: {out!r}")
        self.assertEqual(self.state(), "in_dev")
        self.assertEqual(self.agent.calls, [],
                         "роль стартовала на всё ещё занятой зоне")


class ZoneWaitDefaultTest(AutoCycleTest):
    """Значение `config.AUTO_WAIT_ZONE_DEFAULT` по умолчанию, прочитанное
    самим циклом (SPEC 01M3KHQS7EQTHDT1RGCNH4KGTW, требование 6): вызов
    `auto` БЕЗ `wait_zone` и БЕЗ подмены настройки уходит в ожидание, а не
    в остановку. `WaitForZoneTest` выше зовёт `auto._wait_for_zone`
    напрямую и про эту ветку (`orchestrator/auto.py:938`) ничего не знает.

    Настройку этот класс намеренно НЕ патчит: предмет теста — именно
    значение из `orchestrator/config.py`. Причину немедленной остановки
    (`config.AUTO_STOP_ZONE_WAIT`) он по той же причине не называет:
    её имя в сценарии `tests/` — признак теста, ТРЕБУЮЩЕГО остановки, и
    такой тест обязан подменять настройку сам
    (tasks/01M3KHQS7EQTHDT1RGCNH4KGTW, AC-5). Отсутствие остановки здесь
    наблюдается сильнее и без константы: запись входа в ожидание, парная
    запись выхода и старт роли ТЕМ ЖЕ вызовом.

    Отказ занятости зоны журналирует подмена `runner.cmd_run` (настоящая
    `cmd_run` в этой песочнице подменена по замыслу модуля — см. его
    докстринг) — тем же actor/action/detail, что и настоящий путь
    `orchestrator/runner.py:209-213`: `zone_lock.REFUSAL_ACTION` плюс
    `sys.exit` текстом отказа. Сквозной путь с настоящим
    `zone_lock.claim` кроют приёмочные тесты задачи.
    """

    ZONE = "a/b"
    OCCUPIER = "T9WWW"

    def setUp(self):
        super().setUp()
        self.set_state("in_dev")
        # PLAN не ready — по тому же доводу, что и у соседних классов с
        # отказом `run`: `ready` увёл бы задачу в `verifying` (ADR-0015)
        # раньше, чем цикл дойдёт до шага роли.
        self.write_plan("draft")
        store.update_task(store.db(), self.TASK, zones=self.ZONE)
        self._seed_occupier(self.OCCUPIER, self.ZONE)
        self.patch_object(runner, "cmd_run", self._cmd_run_refusing_busy_zone)
        self.patch_object(auto, "time", TimeWithSleep(self._release_on_poll))

    # ------------------------------------------------------------ фикстура

    def _seed_occupier(self, task_id: str, zones: str) -> None:
        """Другая задача — реальный держатель зоны: `in_dev` плюс маркеры,
        которые разбирает `zone_lock._occupies` (тот же приём, что
        `WaitForZoneTest._seed_occupier` выше)."""
        conn = store.db()
        store.insert_task(conn, task_id, f"Держатель {task_id}", "in_dev",
                          f"task/{task_id.lower()}-fake", config.DEFAULT_TARGET,
                          config.DEFAULT_BUDGET_USD)
        store.update_task(conn, task_id, zones=zones)
        store.journal(conn, task_id, "system", "state -> in_dev", "")
        store.journal(conn, task_id, "developer", "agent run started", "")

    def _cmd_run_refusing_busy_zone(self, task_id: str,
                                    session_id: str | None = None) -> None:
        """Пока зона занята — отказ стартовать ровно так, как его
        сообщает настоящая `runner.cmd_run`; свободна — штатный фейк
        шага этой песочницы."""
        conn = store.db()
        refusal = zone_lock.refusal(conn, task_id, store.get_task(conn, task_id))
        if refusal is not None:
            store.journal(conn, task_id, "developer", zone_lock.REFUSAL_ACTION,
                          refusal)
            raise SystemExit(refusal)
        return self.agent(task_id, session_id=session_id)

    def _release_on_poll(self, seconds: float) -> None:
        """Опрос цикла ожидания застаёт зону освобождённой: держатель ушёл
        из блокирующей фазы. Фильтр по длительности — патч `auto.time.sleep`
        глобален и ловит посторонние паузы процесса."""
        if seconds != config.ZONE_WAIT_POLL_SEC:
            return
        conn = store.db()
        conn.execute("UPDATE tasks SET state='done' WHERE id=?", (self.OCCUPIER,))
        conn.commit()

    # -------------------------------------------------------------- сценарий

    def test_busy_zone_without_flag_waits_by_default(self):
        """Требование 6: отказ занятости зоны при вызове без `wait_zone` и
        без подмены настройки переводит цикл в ожидание — в журнале запись
        входа «ждёт зоны <путь>: держит <id> (<состояние>)», парная запись
        выхода, и роль стартует тем же вызовом `cmd_auto`, как только зона
        освободилась.

        Ловит мутацию: ветка `orchestrator/auto.py:938` перестаёт читать
        `config.AUTO_WAIT_ZONE_DEFAULT` (сужена обратно до `if wait_zone:`)
        — вызов без флага снова останавливается немедленно: записи входа в
        ожидание в журнале нет, парной записи выхода нет, а подменённая
        роль не вызывается ни разу.
        """
        out = self.auto()

        actions = [action for _, action, _ in self.journal_rows()]
        self.assertIn(
            zone_lock.wait_enter_action(self.ZONE, self.OCCUPIER, "in_dev"),
            actions, f"журнал не несёт записи входа в ожидание зоны; "
                     f"вывод цикла: {out!r}")
        self.assertEqual(
            len([a for a in actions if a.startswith("зона свободна через")]), 1,
            f"записи выхода из ожидания ровно одной нет: {actions}")
        self.assertTrue(
            self.agent.calls,
            f"роль не стартовала после освобождения зоны тем же вызовом; "
            f"вывод цикла: {out!r}")
        self.assertEqual(self.state(), "in_dev")


# Мандат Оператора на путь вне зон — тот же маркер, что разбирает
# `zones._answer_zones_mandate`; файл кладётся на диск `tdir`, откуда его
# читают `disk_backed_ls_tree_files`/`disk_backed_show`, а `fake_git`
# отвечает на `log -1 --format=%s` пустой темой — не автокоммит роли.
MANDATE_ANSWER_MD = """---
task: {task}
type: answer
schema_version: 1
---

# ANSWER-1

## Ответы

Расширение зон разрешено: {paths}
"""

PLAN_EXTENSION_SECTION = """
## Расширение зон

Пути: {paths}

Обоснование: правка затрагивает путь вне заявленных zones.
"""


class AutoRunsDeveloperOnMandateWithoutPlanSectionTest(AutoCycleTest):
    """SPEC 01M2XFSNVGWA2VX5XFEYR93Y4Z (требования 3-5, AC-3/AC-5/AC-6/
    AC-8): сценарий инцидента 13.09 настоящим `fsm.cmd_advance` —
    мандат в `ANSWER-1.md`, PLAN.md ready без раздела «## Расширение
    зон», дифф ветки трогает путь вне заявленных zones. Дифф подменён на
    уровне `gitcmd.diff_base`/`diff_names` (у песочницы нет git-репозитория),
    мандат — файлом на диске, остальной гейт зон настоящий."""

    OUT_OF_ZONE = "docs/extra_module.md"

    def setUp(self):
        super().setUp()
        self.patch_object(config, "AUTO_STALL_STEPS_LIMIT",
                          config.AUTO_MAX_STEPS + 1)
        self.write_plan("ready")
        self.set_state("in_dev", zones="orchestrator/store.py")
        self.patch_object(gitcmd, "diff_base", lambda branch, repo=None: "deadbeef")
        # Только двухаргументная форма (`_zones_gate`) видит путь вне зон;
        # трёхаргументная (лок `acceptance_tests/`) — пустой дифф.
        self.patch_object(
            gitcmd, "diff_names",
            lambda base, branch, *rest, repo=None:
            [] if rest else [self.OUT_OF_ZONE])

    def write_mandate(self) -> None:
        (self.tdir / "ANSWER-1.md").write_text(
            MANDATE_ANSWER_MD.format(task=self.TASK, paths=self.OUT_OF_ZONE),
            encoding="utf-8")

    def write_plan_with_section(self) -> None:
        (self.tdir / "PLAN.md").write_text(
            PLAN_MD.format(task=self.TASK, status="ready")
            + PLAN_EXTENSION_SECTION.format(paths=self.OUT_OF_ZONE),
            encoding="utf-8")

    def refusal_actions(self) -> list[str]:
        return [a for _actor, a, _d in self.journal_rows()
                if a.startswith(auto.REFUSAL_ACTION_PREFIX)]

    def test_incident_runs_one_developer_step_with_mandate_paths_in_the_brief(self):
        """Мандат есть, раздела PLAN нет: developer получает ровно один
        шаг, его бриф несёт новое действие и путь мандата; повтор того
        же отказа после шага без раздела останавливает цикл в `in_dev`.

        Ловит мутацию: `_pre_advance_step` относит новое действие к
        классу «нужны руки Оператора» — `self.agent.calls` остался бы
        пустым, ровно как 13.09; либо `brief.advance_refusal_history`
        вычитает новое действие — бриф шага был бы пуст."""
        self.write_mandate()
        briefs: list[str] = []
        self.agent.script = [lambda: briefs.append(brief.advance_refusal_history(
            store.db(), self.TASK, "developer", "in_dev"))]

        out = self.auto()

        self.assertEqual(len(self.agent.calls), 1,
                         f"шагов developer: {len(self.agent.calls)}\n{out}")
        self.assertEqual(self.refusal_actions(),
                         [zones.ZONES_MANDATE_WITHOUT_PLAN_REFUSAL_ACTION] * 2)
        self.assertIn(zones.ZONES_MANDATE_WITHOUT_PLAN_REFUSAL_ACTION, briefs[0])
        self.assertIn(self.OUT_OF_ZONE, briefs[0])
        self.assertEqual(self.state(), "in_dev")
        self.assertIn("auto остановлен", out)
        self.assertIn(zones.ZONES_MANDATE_WITHOUT_PLAN_REFUSAL_ACTION, out)

    def test_step_writing_the_plan_section_advances_out_of_in_dev(self):
        """Шаг developer оформил раздел с путями мандата — следующий
        предварительный advance проходит гейт зон (путь легализован в
        `zones_extension`), задача уходит в `verifying` (ADR-0015: гейт
        стоит на `in_dev -> verifying`; SPEC называет переход историческим
        именем `review`).

        Ловит мутацию: новая ветка отказа перехватывает и совпавший с
        мандатом раздел — задача не вышла бы из `in_dev`."""
        self.write_mandate()
        self.agent.script = [self.write_plan_with_section]

        self.auto()

        self.assertEqual(self.state(), "verifying")
        self.assertEqual(len(self.agent.calls), 1)
        self.assertEqual(self.task_row()["zones_extension"], self.OUT_OF_ZONE)

    def test_without_a_mandate_stops_without_running_the_role(self):
        """Мандата нет — прежний отказ «переход отклонён: гейт зон» (класс
        «чинит Оператор»), `Stop` на первом же отказе без единого шага роли.

        Ловит мутацию: мягкий класс распространён на любой отказ гейта
        зон — developer гонялся бы по пути, который никто не разрешал."""
        out = self.auto()

        self.assertEqual(self.agent.calls, [])
        self.assertEqual(self.refusal_actions(),
                         ["переход отклонён: гейт зон"] * 1)
        self.assertEqual(self.state(), "in_dev")
        self.assertIn(f"почини причину и повтори artel.py advance {self.TASK}",
                      out)


class PreAdvanceMandateRefusalRepeatTest(AutoCycleTest):
    """`auto._pre_advance_step` на отказе «мандат есть, раздел PLAN не
    оформлен» (SPEC 01M2XFSNVGWA2VX5XFEYR93Y4Z, AC-3/AC-5): стоп-кран —
    только при завершённом шаге роли МЕЖДУ двумя одинаковыми отказами,
    не по `cycle.prev_refusal` и не по шагу с момента входа в состояние."""

    ACTION = zones.ZONES_MANDATE_WITHOUT_PLAN_REFUSAL_ACTION

    def setUp(self):
        super().setUp()
        self.write_plan("ready")
        self.set_state("in_dev")
        store.journal(store.db(), self.TASK, "fsm", "state -> in_dev",
                      "гейт SPEC пройден — приёмочные тесты до кода")
        # Шаг developer ДО первого отказа (инцидент: шаг 10:13:20) — общая
        # проверка «шаг с момента входа» уже видела бы его.
        store.journal(store.db(), self.TASK, "developer", "agent run finished",
                      "rc=0, тестовая заглушка")
        self.advance = FakeAdvance()
        self.patch_object(fsm, "cmd_advance", self.advance)
        self.cycle = auto._CycleState()

    def pre_advance(self):
        return auto._pre_advance_step(store.db(), self.TASK, "sid", "developer",
                                      "in_dev", "in_dev", self.cycle)

    def test_repeat_without_a_role_step_between_returns_none_twice(self):
        """Ловит мутацию: новое действие не исключено из
        `other_class_refusal` — первый вызов дал бы `Refused`, второй
        `Stop`; либо защита от кружения смотрит на любой шаг роли с
        входа в состояние — второй вызов дал бы `Stop`."""
        self.advance.script = [self.ACTION, self.ACTION]
        self.cycle.prev_refusal = self.ACTION

        first = self.pre_advance()
        second = self.pre_advance()

        self.assertIsNone(first)
        self.assertIsNone(second)
        self.assertIsNone(self.cycle.prev_refusal)

    def test_repeat_after_a_role_step_stops_with_the_refusal_text(self):
        """Ловит мутацию: новое действие безусловно отнесено к классу
        «роль ещё не закончила» без журнальной защиты — цикл жёг бы шаги
        developer до `AUTO_MAX_STEPS`."""
        self.advance.script = [self.ACTION, self.ACTION]

        first = self.pre_advance()
        store.journal(store.db(), self.TASK, "developer", "agent run finished",
                      "rc=0, тестовая заглушка")
        second = self.pre_advance()

        self.assertIsNone(first)
        self.assertIsInstance(second, auto.Stop)
        self.assertIn(self.ACTION, second.reason)
        self.assertEqual(second.state, "in_dev")

    def test_state_entry_between_refusals_resets_the_protection(self):
        """Отказ прошлого визита `in_dev` (до новой записи `state ->
        in_dev`) не считается предыдущим: роль снова получает шаг.

        Ловит мутацию: помощник не останавливается на границе `state ->`
        — отказ и шаг роли из прошлого визита давали бы `Stop` на первом
        же отказе нового визита."""
        self.advance.script = [self.ACTION, self.ACTION]

        self.pre_advance()
        store.journal(store.db(), self.TASK, "developer", "agent run finished",
                      "rc=0, тестовая заглушка")
        store.journal(store.db(), self.TASK, "fsm", "state -> in_dev",
                      "замечания ревью, итерация 1")
        second = self.pre_advance()

        self.assertIsNone(second)

    def test_other_in_dev_refusal_still_stops_on_the_second_repeat(self):
        """Контроль AC-6: прежний отказ гейта зон в `in_dev` остаётся
        классом Оператора — первый же отказ даёт `Stop` без шага роли
        (SPEC 01M446WEVJXARR5CDED8RE9CCR, AC-3).

        Ловит мутацию: исключение из `other_class_refusal` написано
        префиксом «гейт зон» и накрыло прежнее действие."""
        self.advance.script = ["переход отклонён: гейт зон"] * 2

        first = self.pre_advance()

        self.assertIsInstance(first, auto.Stop)


def _registered_task_fixture(case):
    """Только согласованный сценарий получает настоящую копию своего клона."""
    from orchestrator import workspace as ws
    from tests.sandbox import stand_git
    from subprocess import CompletedProcess

    clone = ws.repo(config.DEFAULT_TARGET)
    wt = ws.path(case.TASK, config.DEFAULT_TARGET)
    branch = case.task_row()["branch"]
    assert clone.parent.parent.resolve() == config.PROJECTS.resolve()
    assert wt.parent.parent == clone.parent and not wt.exists()
    stand_git(clone, "worktree", "add", "-q", "--orphan", "-b", branch, str(wt))
    previous = gitcmd.in_repo

    def read(root, *args, **kwargs):
        if root in (clone, wt) and args in (
            ("worktree", "list", "--porcelain"),
            ("symbolic-ref", "-q", "HEAD"),
            ("rev-parse", "--path-format=absolute", "--show-toplevel"),
            ("rev-parse", "--path-format=absolute", "--git-common-dir"),
            ("rev-parse", "--path-format=absolute", "--absolute-git-dir"),
        ):
            return CompletedProcess(args, 0, stand_git(root, *args), "")
        return previous(root, *args, **kwargs)

    source = mock.patch.object(gitcmd, "in_repo", read)
    source.start()
    case.addCleanup(source.stop)


if __name__ == "__main__":
    unittest.main()
