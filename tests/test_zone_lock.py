"""Юнит-тесты orchestrator/zone_lock.py (SPEC 01M1P9QAG65GVF69YJEV0V18D9).

Приёмочные тесты (tasks/01M1P9QAG65GVF69YJEV0V18D9/acceptance_tests) кроют
AC-1..AC-9 сквозным путём через `run`/`auto`/`status`/`doctor`; здесь — сам
модуль `zone_lock.py` в изоляции: чистые функции `blocking_conflict`,
`refusal`, `queue_order`, `queue_position` и CLI-команды `cmd_zone_release`/
`cmd_zone_reorder`, без прогона команд CLI верхнего уровня.
"""
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from orchestrator import config, store, zone_lock  # noqa: E402
from tests.sandbox import TaskSeededTmpRootTest, capture  # noqa: E402


class ZoneLockTest(TaskSeededTmpRootTest):
    OTHER = "T901"

    def set_own_zones(self, zones: str | None) -> None:
        store.update_task(store.db(), self.TASK, zones=zones)

    def set_own_state(self, state: str) -> None:
        store.update_task(store.db(), self.TASK, state=state)

    def seed_other(self, state: str, zones: str | None,
                   target: str = config.DEFAULT_TARGET,
                   task_id: str | None = None) -> str:
        task_id = task_id or self.OTHER
        store.insert_task(store.db(), task_id, f"Другая {task_id}", state,
                          f"task/{task_id.lower()}-fake", target,
                          config.DEFAULT_BUDGET_USD)
        store.update_task(store.db(), task_id, zones=zones)
        return task_id

    def get_task(self, task_id: str | None = None):
        return store.get_task(store.db(), task_id or self.TASK)

    def mark_approved(self, task_id: str) -> None:
        """Помечает `task_id` approved «сейчас» (R1-F2): пишет в общий
        журнал шагов маркер `"state -> spec_gate"`, за ним — `"state ->
        tests_writing"` (штатный переход, следующий за approve). `steps.
        id` — общий монотонный счётчик по ВСЕМ задачам одной БД, поэтому
        задача, для которой этот метод вызван раньше, получает МЕНЬШИЙ
        id маркера — раньше в очереди `queue_order`."""
        conn = store.db()
        store.journal(conn, task_id, "system", "state -> spec_gate", "")
        store.journal(conn, task_id, "system", "state -> tests_writing", "")

    # ----------------------------------------------------------- no conflict

    def test_no_zones_means_no_conflict(self):
        """Ловит мутацию: `blocking_conflict` считает отсутствие
        собственных зон (`own`) конфликтом (пустое множество трактуется
        как «пересекается со всем») вместо явного `None`."""
        self.seed_other("in_dev", "a/b")

        self.assertIsNone(zone_lock.blocking_conflict(
            store.db(), self.TASK, self.get_task()))

    def test_own_state_other_than_in_dev_never_conflicts(self):
        """Ловит мутацию: проверка занятости срабатывает для задачи ВНЕ
        `in_dev` (требование 1 — занятость блокирует только первый шаг
        `in_dev`; задача в `review` не должна снова проверяться)."""
        self.set_own_zones("a/b")
        self.set_own_state("review")
        self.seed_other("in_dev", "a/b")

        self.assertIsNone(zone_lock.blocking_conflict(
            store.db(), self.TASK, self.get_task()))

    def test_disjoint_zones_do_not_conflict(self):
        """Ловит мутацию: `blocking_conflict` считает конфликтом ЛЮБУЮ
        пару задач в блокирующих состояниях, не сверяя зоны вовсе."""
        self.set_own_zones("a/b")
        self.seed_other("in_dev", "c/d")

        self.assertIsNone(zone_lock.blocking_conflict(
            store.db(), self.TASK, self.get_task()))

    def test_intersection_only_on_common_zone_does_not_conflict(self):
        """Ловит мутацию: `_own_paths` не вычитает `config.COMMON_ZONES`
        (требование 2) — пересечение ТОЛЬКО по общей зоне ложно блокирует
        запуск."""
        common = ("orchestrator/config.py",)
        with mock.patch.object(config, "COMMON_ZONES", common,
                              create=True):
            self.set_own_zones("orchestrator/config.py,a/b")
            self.seed_other("in_dev", "orchestrator/config.py,c/d")

            self.assertIsNone(zone_lock.blocking_conflict(
                store.db(), self.TASK, self.get_task()))

    def test_other_target_never_conflicts(self):
        """Ловит мутацию: `blocking_conflict` не сверяет `target` занявшей
        задачи с `config.DEFAULT_TARGET` (SPEC, «Не входит»: зоны — только
        механика dogfood target'а) — задача внешнего target'а с той же
        зоной ложно блокирует запуск."""
        self.set_own_zones("a/b")
        self.seed_other("in_dev", "a/b", target="other-target")

        self.assertIsNone(zone_lock.blocking_conflict(
            store.db(), self.TASK, self.get_task()))

    def test_own_task_excluded_from_scan(self):
        """Ловит мутацию: цикл по `store.all_tasks` не исключает саму
        проверяемую задачу — она бы «конфликтовала сама с собой»."""
        self.set_own_zones("a/b")

        self.assertIsNone(zone_lock.blocking_conflict(
            store.db(), self.TASK, self.get_task()))

    # ----------------------------------------------- nesting (R1-F1)

    def test_directory_zone_conflicts_with_file_inside_it(self):
        """Ловит мутацию R1-F1: сравнение зон точным совпадением строк
        (без учёта вложенности) пропускает реальный конфликт между
        зоной-каталогом (`src/`) одной задачи и зоной-файлом (`src/a.py`)
        внутри него у другой — `{"src/"} & {"src/a.py"} == set()` при
        точном сравнении, хотя обе задачи правят один и тот же код."""
        common = ()
        with mock.patch.object(config, "COMMON_ZONES", common, create=True):
            self.set_own_zones("src/")
            occupier = self.seed_other("in_dev", "src/a.py")
            self._mark_already_started(occupier)

            conflict = zone_lock.blocking_conflict(
                store.db(), self.TASK, self.get_task())

            self.assertIsNotNone(conflict)
            self.assertEqual(conflict[0], "src/a.py")

    def test_file_inside_common_directory_zone_is_treated_as_common(self):
        """Ловит мутацию R1-F1: задача указывает зоной конкретный файл
        внутри общей директории (`tests/test_zone_lock.py"` внутри общей
        `"tests/"`), но `_own_paths` вычитает `COMMON_ZONES` только точным
        совпадением строки — файл остаётся «своей» зоной и ложно
        конфликтует с любой другой задачей, тоже добавляющей файл в
        `tests/`, хотя `tests/` объявлена полностью общей (AC-4 части 1)."""
        common = ("tests/",)
        with mock.patch.object(config, "COMMON_ZONES", common, create=True):
            self.set_own_zones("tests/test_zone_lock.py")
            self.seed_other("in_dev", "tests/test_other_module.py")

            self.assertIsNone(zone_lock.blocking_conflict(
                store.db(), self.TASK, self.get_task()))

    def test_own_directory_containing_a_common_file_is_not_itself_common(self):
        """Ловит мутацию R1-F1: `_is_common_zone` симметрично сравнивает
        свою зону с общей (`_paths_overlap`, не направленное покрытие) —
        своя зона-каталог (`src/`), лишь СОДЕРЖАЩАЯ где-то внутри общий
        файл (`src/common.py`), ложно считалась бы самой общей зоной и
        вычиталась бы из сравнения — реальный конфликт с другой задачей
        по остальным файлам `src/` пропал бы."""
        common = ("src/common.py",)
        with mock.patch.object(config, "COMMON_ZONES", common, create=True):
            self.set_own_zones("src/")
            occupier = self.seed_other("in_dev", "src/")
            self._mark_already_started(occupier)

            conflict = zone_lock.blocking_conflict(
                store.db(), self.TASK, self.get_task())

            self.assertIsNotNone(conflict)
            self.assertEqual(conflict[0], "src/")

    # -------------------------------------------------- blocking states range

    def _clear_other_tasks(self) -> None:
        conn = store.db()
        conn.execute("DELETE FROM tasks WHERE id != ?", (self.TASK,))
        conn.commit()

    def test_occupier_in_each_blocking_state_conflicts(self):
        """Ловит мутацию: `BLOCKING_STATES` не покрывает весь диапазон
        `in_dev`…`merge_gate` — задача занявшая зону, оказавшись, например,
        в `verifying`/`acceptance`, перестала бы блокировать первый шаг,
        хотя требование 1 говорит о ВСЁМ диапазоне."""
        self.set_own_zones("a/b")
        for state in ("in_dev", "review", "verifying", "acceptance",
                      "merge_gate", "escalated"):
            with self.subTest(state=state):
                self._clear_other_tasks()
                occupier = f"T9{state[:3]}"
                self.seed_other(state, "a/b", task_id=occupier)
                self._mark_already_started(occupier)

                conflict = zone_lock.blocking_conflict(
                    store.db(), self.TASK, self.get_task())

                self.assertIsNotNone(conflict)
                self.assertEqual(conflict, ("a/b", occupier, state))

    def test_escalated_without_developer_start_does_not_occupy(self):
        """SPEC 01M1VBEAWZW4EBZHKMGNBBK648, требование 5, AC-7 второй
        сценарий: `escalated` попало в `BLOCKING_STATES`, но фильтр
        `_occupies` (старт developer в текущем пребывании) применяется к
        нему точно так же, как и к остальным состояниям диапазона —
        задача, эскалированная ДО первого шага developer (например, по
        бюджету на самом входе в `in_dev`), зону не держит.

        Ловит мутацию: `escalated` добавлен в `BLOCKING_STATES` без
        сохранения проверки `_occupies` — тогда любая эскалированная
        задача с пересекающейся зоной ложно блокировала бы соседей, даже
        не начав код."""
        self.set_own_zones("a/b")
        self.seed_other("escalated", "a/b")

        self.assertIsNone(zone_lock.blocking_conflict(
            store.db(), self.TASK, self.get_task()))

    def test_occupier_outside_range_does_not_conflict(self):
        """Ловит мутацию: диапазон `BLOCKING_STATES` расширен за пределы
        `in_dev`…`merge_gate` (например включает `tests_writing`/`done`/
        `killed`) — задача до кода или уже закрытая ложно блокирует
        первый шаг."""
        self.set_own_zones("a/b")
        for state in ("tests_writing", "spec_writing", "done", "killed"):
            with self.subTest(state=state):
                self._clear_other_tasks()
                occupier = f"T9{state[:3]}"
                self.seed_other(state, "a/b", task_id=occupier)

                self.assertIsNone(zone_lock.blocking_conflict(
                    store.db(), self.TASK, self.get_task()))

    # ------------------------------------------------------------ first-step

    def test_first_step_boundary_uses_current_in_dev_visit(self):
        """Ловит мутацию (SPEC 01M1REVJ8AJDKAMK5VTKES5J6D, требование 2,
        AC-3): маркер `agent run started` из ПРЕДЫДУЩЕГО визита `in_dev`
        того же непрерывного пребывания перестаёт учитываться, если
        граница вычисляется от последней записи `"state -> in_dev"`
        (старое поведение частей 1-3, факт «б» SPEC «Контекст») — задача
        после возврата `review -> in_dev` снова видит соседа конфликтом,
        хотя её код уже стартовал раньше. Верная граница —
        `_stay_since_id` (последняя `"state -> tests_writing"`), которую
        промежуточный визит `in_dev` не сдвигает: результат — `None`, не
        конфликт."""
        self.set_own_zones("a/b")
        self.seed_other("in_dev", "a/b")
        store.journal(store.db(), self.TASK, "system",
                     "state -> tests_writing", "")
        store.journal(store.db(), self.TASK, "system", "state -> in_dev", "")
        store.journal(store.db(), self.TASK, "developer",
                     "agent run started", "визит #1")
        store.set_state(store.db(), self.TASK, "review", "system",
                        expected_state="in_dev")
        store.set_state(store.db(), self.TASK, "in_dev", "system",
                        expected_state="review")

        conflict = zone_lock.blocking_conflict(
            store.db(), self.TASK, self.get_task())

        self.assertIsNone(conflict)

    def test_agent_started_after_in_dev_boundary_lifts_conflict(self):
        """Ловит мутацию: запись `agent run started` ПОСЛЕ границы визита
        `in_dev` не освобождает от проверки — первый шаг считался бы
        «ещё не состоявшимся» вечно, блокируя КАЖДЫЙ последующий
        `run`/`auto`, хотя SPEC требует проверку только перед ПЕРВЫМ."""
        self.set_own_zones("a/b")
        self.seed_other("in_dev", "a/b")
        store.journal(store.db(), self.TASK, "system", "state -> in_dev", "")
        store.journal(store.db(), self.TASK, "developer",
                     "agent run started", "визит #2")

        self.assertIsNone(zone_lock.blocking_conflict(
            store.db(), self.TASK, self.get_task()))

    def test_non_developer_agent_start_in_same_stay_does_not_occupy(self):
        """Регрессия 01M1REVJ8AJ (коммит d617c148, SPEC
        01M1RR1PZC926T13NB1JSZ7F8T, требование 1, AC-7): граница текущего
        пребывания пройдена (`"state -> tests_writing"`), в ТОМ ЖЕ
        пребывании журналируется `"agent run started"` актором
        `test_author` (симулирует реальный прогон роли test_author на
        стадии `tests_writing`) — записи того же действия актором
        `developer` нет вовсе. Сосед с пересекающейся зоной в `in_dev` не
        должен блокироваться этой задачей.

        Ловит мутацию: `_occupies`/`_visit_has_action` не сверяют `actor`
        записи `"agent run started"` с ролью `developer` — без фикса эта
        задача ложно считалась бы занявшей зону по одному факту старта
        любой роли, и `blocking_conflict` соседа вернул бы конфликт
        вместо `None`."""
        self.set_own_zones("a/b")
        self.seed_other("in_dev", "a/b")
        store.journal(store.db(), self.TASK, "system",
                     "state -> tests_writing", "")
        store.journal(store.db(), self.TASK, "test_author",
                     "agent run started", "прогон test_author (tests_writing)")

        self.assertFalse(zone_lock._occupies(store.db(), self.TASK))

        other_row = self.get_task(self.OTHER)
        self.assertIsNone(zone_lock.blocking_conflict(
            store.db(), self.OTHER, other_row))
        self.assertIsNone(
            zone_lock.refusal(store.db(), self.OTHER, other_row))

    def test_operator_release_after_boundary_lifts_conflict(self):
        """Ловит мутацию: `cmd_zone_release` не влияет на результат
        `blocking_conflict` — операторское снятие ожидания (требование 6)
        не давало бы никакого recourse."""
        self.set_own_zones("a/b")
        self.seed_other("in_dev", "a/b")
        store.journal(store.db(), self.TASK, "system", "state -> in_dev", "")

        zone_lock.cmd_zone_release(self.TASK, "держатель завис")

        self.assertIsNone(zone_lock.blocking_conflict(
            store.db(), self.TASK, self.get_task()))

    def test_release_before_boundary_does_not_lift_a_later_visit(self):
        """Ловит мутацию: снятие ожидания в ПРЕДЫДУЩЕМ пребывании
        переносится на новое (следующая запись `"state -> tests_writing"`,
        `_stay_since_id`) — Оператор снимает риск конкретно для того
        конфликта, что видел, не навсегда."""
        self.set_own_zones("a/b")
        occupier = self.seed_other("in_dev", "a/b")
        self._mark_already_started(occupier)
        zone_lock.cmd_zone_release(self.TASK, "держатель завис")
        store.journal(store.db(), self.TASK, "system",
                     "state -> tests_writing", "")

        conflict = zone_lock.blocking_conflict(
            store.db(), self.TASK, self.get_task())

        self.assertIsNotNone(conflict)

    # ------------------------------------------------------------ cmd_release

    def test_cmd_zone_release_journals_conscious_risk(self):
        """Ловит мутацию: `cmd_zone_release` не журналирует запись
        `RELEASE_ACTION` актором `operator` со словом «риск» в деталях —
        требование 6 обязывает пометку «осознанный риск», не тихое
        снятие."""
        out = capture(zone_lock.cmd_zone_release, self.TASK, "держатель завис")

        tail = store.task_steps(store.db(), self.TASK)[-1]
        self.assertEqual(tail["actor"], "operator")
        self.assertEqual(tail["action"], zone_lock.RELEASE_ACTION)
        self.assertIn("риск", tail["detail"])
        self.assertIn("основание: держатель завис", tail["detail"])
        self.assertIn(self.TASK, out)

    def test_cmd_zone_release_resolves_prefix(self):
        """Ловит мутацию: `cmd_zone_release` не резолвит короткий префикс
        id через `store.resolve_task_id` — команда падает или пишет в
        журнал несуществующей задачи вместо `self.TASK`."""
        capture(zone_lock.cmd_zone_release, "T00", "держатель завис")

        tail = store.task_steps(store.db(), self.TASK)[-1]
        self.assertEqual(tail["action"], zone_lock.RELEASE_ACTION)

    # ------------------------------------------------------------------- refusal

    def test_refusal_names_path_task_and_state(self):
        """Ловит мутацию: `refusal` возвращает общий текст «зона занята»
        без подстановки пути/id/состояния занявшей задачи (требование 2)."""
        self.set_own_zones("a/b")
        occupier = self.seed_other("review", "a/b")
        self._mark_already_started(occupier)

        text = zone_lock.refusal(store.db(), self.TASK, self.get_task())

        self.assertIsNotNone(text)
        self.assertIn("a/b", text)
        self.assertIn(self.OTHER, text)
        self.assertIn("review", text)

    def test_refusal_is_none_without_conflict(self):
        """Ловит мутацию: `refusal` возвращает непустой текст, даже когда
        `blocking_conflict` вернул `None` — отказ печатался бы там, где
        первый шаг обязан пройти."""
        self.set_own_zones("a/b")

        self.assertIsNone(
            zone_lock.refusal(store.db(), self.TASK, self.get_task()))

    # --------------------------------------------------------------- queue_order

    def test_queue_order_sorts_by_approve_marker_ascending(self):
        """Ловит мутацию R1-F2: `queue_order` сортирует по чему-то, кроме
        реального момента approve (например по порядку id задач в БД или
        по `tasks.updated_at` без учёта маркера) — T903 approved раньше
        T902, ожидаем его первым, независимо от порядка на входе."""
        self.seed_other("in_dev", "a/b", task_id="T902")
        self.seed_other("in_dev", "a/b", task_id="T903")
        self.mark_approved("T903")
        self.mark_approved("T902")

        order = zone_lock.queue_order(store.db(), ["T902", "T903"])

        self.assertEqual(order, ["T903", "T902"])

    def test_slower_tests_writing_does_not_reorder_earlier_approve(self):
        """Ловит мутацию R1-F2 (REVIEW.md итерации 1): `queue_order`
        использует `tasks.updated_at` вместо реального маркера approve —
        T902 approved РАНЬШЕ T903, но дольше задержался в `tests_writing`
        и получил более ПОЗДНИЙ `updated_at`; если бы очередь читала
        `updated_at`, T902 оказался бы после T903 — обратный требованию 7
        порядок."""
        self.seed_other("in_dev", "a/b", task_id="T902")
        self.seed_other("in_dev", "a/b", task_id="T903")
        self.mark_approved("T902")
        self.mark_approved("T903")
        store.update_task(store.db(), "T902", updated_at="2026-09-05 23:00:00Z")
        store.update_task(store.db(), "T903", updated_at="2026-09-01 00:00:00Z")

        order = zone_lock.queue_order(store.db(), ["T902", "T903"])

        self.assertEqual(order, ["T902", "T903"])

    def test_queue_order_falls_back_to_updated_at_without_approve_marker(self):
        """Ловит мутацию: задачи без маркера approve в журнале (заведённые
        в обход `set_state` — тот же случай, что приёмочная песочница
        `_sandbox.ZoneSandbox.seed_task`) перестают сортироваться вовсе
        (или падают) вместо фолбэка на `tasks.updated_at` — приёмочные
        тесты AC-8/AC-9 фиксируют именно этот фолбэк буквально."""
        self.seed_other("in_dev", "a/b", task_id="T902")
        store.update_task(store.db(), "T902",
                          updated_at="2026-09-01 10:00:00.000000Z")
        self.seed_other("in_dev", "a/b", task_id="T903")
        store.update_task(store.db(), "T903",
                          updated_at="2026-09-01 09:00:00.000000Z")

        order = zone_lock.queue_order(store.db(), ["T902", "T903"])

        self.assertEqual(order, ["T903", "T902"])

    def test_explicit_position_overrides_approve_order(self):
        """Ловит мутацию: `zone_queue_position`, выставленный
        `cmd_zone_reorder`, не имеет приоритета над естественным порядком
        approve — требование 9 (Оператор переставляет очередь явно) не
        действовало бы."""
        self.seed_other("in_dev", "a/b", task_id="T902")
        self.seed_other("in_dev", "a/b", task_id="T903")
        self.mark_approved("T902")
        self.mark_approved("T903")

        zone_lock.cmd_zone_reorder(["T903", "T902"])
        order = zone_lock.queue_order(store.db(), ["T902", "T903"])

        self.assertEqual(order, ["T903", "T902"])

    def test_reorder_positions_take_priority_over_unpositioned_natural_order(self):
        """Ловит мутацию: задача с явно выставленной `zone_queue_position`
        сортируется НАРАВНЕ с непереставленными (по approve), а не строго
        раньше их всех — `cmd_zone_reorder` был бы виден только когда ни у
        одной задачи очереди нет естественного порядка вовсе."""
        self.seed_other("in_dev", "a/b", task_id="T902")
        self.seed_other("in_dev", "a/b", task_id="T903")
        self.seed_other("in_dev", "a/b", task_id="T904")
        self.mark_approved("T902")
        self.mark_approved("T903")
        self.mark_approved("T904")

        zone_lock.cmd_zone_reorder(["T904"])
        order = zone_lock.queue_order(store.db(), ["T902", "T903", "T904"])

        self.assertEqual(order, ["T904", "T902", "T903"])

    def test_queue_order_dependency_through_task_outside_the_queue(self):
        """Зависимость через задачу вне набора тоже ставит зависимость
        раньше (SPEC 01M4JC5B3TYFCVY51RKZ1AM1VF, требование 2): T903 зависит
        от T902 через T950, которого в очереди нет; SPEC T903 утверждён
        раньше.

        Ловит мутацию: `queue_order` смотрит только прямые `merge_after`
        внутри набора (без транзитивного обхода `_ancestors`) — T903 идёт
        первой по approve."""
        self.seed_other("in_dev", "a/b", task_id="T902")
        self.seed_other("in_dev", "a/b", task_id="T903")
        self.seed_other("tests_writing", "x/y", task_id="T950")
        store.update_task(store.db(), "T950", merge_after="T902")
        store.update_task(store.db(), "T903", merge_after="T950")
        self.mark_approved("T903")
        self.mark_approved("T902")

        order = zone_lock.queue_order(store.db(), ["T903", "T902"])

        self.assertEqual(order, ["T902", "T903"])

    def test_queue_order_dependency_cycle_falls_back_to_approve_order(self):
        """Цикл `merge_after` не останавливает порядок: задачи цикла идут
        по моменту approve.

        Ловит мутацию: при отсутствии готовой задачи топологический цикл
        `queue_order` не берёт следующую по прежнему ключу — зависает или
        теряет задачи цикла."""
        self.seed_other("in_dev", "a/b", task_id="T902")
        self.seed_other("in_dev", "a/b", task_id="T903")
        store.update_task(store.db(), "T902", merge_after="T903")
        store.update_task(store.db(), "T903", merge_after="T902")
        self.mark_approved("T903")
        self.mark_approved("T902")

        order = zone_lock.queue_order(store.db(), ["T902", "T903"])

        self.assertEqual(order, ["T903", "T902"])

    def test_sibling_files_under_common_directory_are_separate_queues(self):
        """Файлы-соседи под одним каталогом не пересекаются и друг друга в
        очереди не ждут, хотя оба пересекаются с задачей на сам каталог
        (SPEC 01M4JC5B3TYFCVY51RKZ1AM1VF, требование 1: очередь — среди
        задач с пересекающимися зонами).

        Ловит мутацию: состав очереди строится транзитивным замыканием
        пересечений (или по общему каталогу) — `claim` задачи на
        `src/y.py` отказывает «впереди» задаче на `src/x.py`, с которой у
        неё нет общего файла."""
        from orchestrator import lease
        with mock.patch.object(config, "COMMON_ZONES", (), create=True):
            self.set_own_zones("src/y.py")
            self.seed_other("in_dev", "src/", task_id="T902")
            self.seed_other("in_dev", "src/x.py", task_id="T903")
            store.update_task(store.db(), "T902", paused=1)
            self.mark_approved("T902")
            self.mark_approved("T903")
            self.mark_approved(self.TASK)
            for task_id in ("T902", "T903"):
                refusal, _ = lease.acquire(store.db(), task_id, f"s-{task_id}")
                self.assertIsNone(refusal)

            self.assertEqual(zone_lock.queue_position(store.db(), self.TASK),
                             (2, 2))
            self.assertIsNone(zone_lock.refusal(store.db(), self.TASK,
                                                self.get_task()))

    def test_queue_wait_none_for_first_holder_and_marks_not_holding(self):
        """`queue_wait` молчит у первой держащей очередь задачи и помечает
        первую, не держащую её (нет живого lease).

        Ловит мутацию: `queue_wait` возвращает ожидание без причины и для
        задачи, которая сама держит очередь (`holds` не проверяется) —
        `status` показал бы «ждёт зоны» у той, что стартует; либо
        `holds` не учитывает lease — пометки «не держит очередь» нет."""
        self.set_own_zones("a/b")
        self.seed_other("in_dev", "a/b", task_id="T902")
        self.mark_approved(self.TASK)
        self.mark_approved("T902")

        wait = zone_lock.queue_wait(store.db(), self.TASK, self.get_task())
        self.assertEqual((wait.reason, wait.position, wait.total, wait.holds),
                         ("", 1, 2, False))

        from orchestrator import lease
        refusal, _ = lease.acquire(store.db(), self.TASK, "s-own")
        self.assertIsNone(refusal)
        self.assertIsNone(
            zone_lock.queue_wait(store.db(), self.TASK, self.get_task()))

    def test_lease_with_dead_pid_does_not_hold_queue(self):
        """Задача впереди, чей lease свеж по heartbeat, но процесс цикла
        мёртв (pid не адресуем на своём host), очередь не держит (SPEC
        01M4JC5B3TYFCVY51RKZ1AM1VF, требование 4; REVIEW R1-F1): пока pid
        жив, она стоит впереди, после его смерти зона идёт следующей.

        Ловит мутацию: `_holds_queue` проверяет живость цикла только
        возрастом heartbeat (`lease.is_live`) — задача с мёртвым pid ещё
        до `LEASE_STALE_AFTER_SEC` держит свободную зону."""
        from orchestrator import lease, liveness
        self.set_own_zones("a/b")
        self.seed_other("in_dev", "a/b", task_id="T902")
        self.mark_approved("T902")
        self.mark_approved(self.TASK)
        refusal, _ = lease.acquire(store.db(), "T902", "s-T902")
        self.assertIsNone(refusal)

        self.assertIn("впереди T902",
                      zone_lock.refusal(store.db(), self.TASK, self.get_task()))

        with mock.patch.object(liveness, "_pid_alive", return_value=False):
            self.assertIsNone(
                zone_lock.refusal(store.db(), self.TASK, self.get_task()))
            wait = zone_lock.queue_wait(store.db(), "T902",
                                        self.get_task("T902"))
            self.assertEqual((wait.position, wait.holds), (1, False))

    def test_blocking_conflict_names_queue_head_and_waiting_dependency(self):
        """`blocking_conflict` — интерфейс ожидания зоны `auto._wait_for_zone`
        — на свободной зоне возвращает тройку с задачей впереди очереди и
        с ждущей зону зависимостью `merge_after` (SPEC
        01M4JC5B3TYFCVY51RKZ1AM1VF, требование 7, AC-8; REVIEW R1-F2).

        Ловит мутацию: `blocking_conflict` возвращает только конфликт
        занятости (`_OCCUPIED`) — отказы очереди и зависимости не доходят
        до `auto`, и тот выходит из ожидания на свободной зоне."""
        from orchestrator import lease
        self.set_own_zones("a/b")
        self.seed_other("in_dev", "a/b", task_id="T902")
        self.mark_approved("T902")
        self.mark_approved(self.TASK)
        refusal, _ = lease.acquire(store.db(), "T902", "s-T902")
        self.assertIsNone(refusal)

        self.assertEqual(
            zone_lock.blocking_conflict(store.db(), self.TASK, self.get_task()),
            ("a/b", "T902", "in_dev"))

        lease.release_any(store.db(), "T902", "fsm", "lease released")
        store.update_task(store.db(), self.TASK, merge_after="T902")
        self.assertEqual(
            zone_lock.blocking_conflict(store.db(), self.TASK, self.get_task()),
            ("a/b", "T902", "in_dev"))
        self.assertIn("ради зависимости T902",
                      zone_lock.refusal(store.db(), self.TASK, self.get_task()))

    # ------------------------------------------------------------ queue_position

    def _mark_already_started(self, task_id: str) -> None:
        """Журналирует маркеры реального держателя зоны: уже прошёл СВОЙ
        первый шаг (`agent run started`), поэтому `blocking_conflict` для
        НЕГО САМОГО возвращает `None` (не «ждёт», а «занимает»), хотя он
        всё ещё в `in_dev` и остаётся занявшей зону задачей для других."""
        conn = store.db()
        store.journal(conn, task_id, "system", "state -> in_dev", "")
        store.journal(conn, task_id, "developer", "agent run started", "")

    def test_queue_position_reports_rank_among_same_zone_competitors(self):
        """Ловит мутацию R1-F3: `queue_position` не сверяет конфликтный
        путь конкурента с переданным `path` (считает конкурентом ЛЮБУЮ
        заблокированную задачу, не только тех, кто ждёт ИМЕННО эту зону),
        либо не исключает саму занявшую зону задачу (уже прошедшую свой
        первый шаг) из числа «ожидающих» — переоценивает очередь."""
        self.set_own_zones("a/b")
        occupier = self.seed_other("in_dev", "a/b", task_id="T900")
        self._mark_already_started(occupier)
        self.seed_other("in_dev", "a/b", task_id="T910")
        self.mark_approved("T910")
        self.mark_approved(self.TASK)

        position, total = zone_lock.queue_position(
            store.db(), self.TASK, "a/b")

        self.assertEqual(total, 2)
        self.assertEqual(position, 2)

    def test_queue_position_ignores_competitors_blocked_on_a_different_path(self):
        """Ловит мутацию R1-F3: `queue_position` считает конкурентом
        задачу, заблокированную ДРУГИМ путём (её `blocking_conflict`
        называет иную зону) — очередь смешала бы конкурентов по разным
        зонам в одну позицию."""
        self.set_own_zones("a/b")
        occupier_ab = self.seed_other("in_dev", "a/b", task_id="T900")
        self._mark_already_started(occupier_ab)
        occupier_cd = self.seed_other("in_dev", "c/d", task_id="T950")
        self._mark_already_started(occupier_cd)
        self.seed_other("in_dev", "c/d", task_id="T920")

        position, total = zone_lock.queue_position(
            store.db(), self.TASK, "a/b")

        self.assertEqual(total, 1)
        self.assertEqual(position, 1)

    # ------------------------------------------------------------------ claim

    def test_claim_without_conflict_journals_claim_action_and_reports_pending(self):
        """Ловит мутацию: `claim` не журналирует `CLAIM_ACTION` (или
        журналирует его чужим актором) на зоне без конфликта — вызывающий
        (`runner._cmd_run`) не узнал бы, что захват состоялся, и не мог бы
        решить, снимать ли его позже (SPEC 01M28NWPS3PJHJAT4APXRY7MF7,
        требование 1, AC-1)."""
        self.set_own_zones("a/b")

        refusal, pending = zone_lock.claim(store.db(), self.TASK,
                                           self.get_task())

        self.assertIsNone(refusal)
        self.assertTrue(pending)
        tail = store.task_steps(store.db(), self.TASK)[-1]
        self.assertEqual(tail["action"], zone_lock.CLAIM_ACTION)
        self.assertEqual(tail["actor"], "developer")

    def test_claim_with_conflict_refuses_and_writes_nothing(self):
        """Ловит мутацию: `claim` журналирует `CLAIM_ACTION`, даже когда
        `blocking_conflict` нашёл занявшую зону задачу — второй кандидат
        ложно считался бы захватившим зону, которую на самом деле держит
        занявшая её задача (требование 1, AC-6)."""
        self.set_own_zones("a/b")
        occupier = self.seed_other("in_dev", "a/b")
        self._mark_already_started(occupier)

        refusal, pending = zone_lock.claim(store.db(), self.TASK,
                                           self.get_task())

        self.assertIsNotNone(refusal)
        self.assertIn(occupier, refusal)
        self.assertFalse(pending)
        claimed = [r for r in store.task_steps(store.db(), self.TASK)
                  if r["action"] == zone_lock.CLAIM_ACTION]
        self.assertEqual(claimed, [])

    def test_claim_when_already_occupying_reports_not_pending(self):
        """Задача, уже занимающая зону (собственный старт в этом же
        пребывании), не получает НОВОЙ записи `CLAIM_ACTION` — иначе
        `runner._cmd_run` мог бы позже снять occupancy, реально
        установленную более ранним стартом, а не этим вызовом `claim`
        (докстринг `claim`, «`claim_pending`»)."""
        self.set_own_zones("a/b")
        self._mark_already_started(self.TASK)

        refusal, pending = zone_lock.claim(store.db(), self.TASK,
                                           self.get_task())

        self.assertIsNone(refusal)
        self.assertFalse(pending)
        claimed = [r for r in store.task_steps(store.db(), self.TASK)
                  if r["action"] == zone_lock.CLAIM_ACTION]
        self.assertEqual(claimed, [])

    def test_claimed_but_not_started_before_and_after_agent_start(self):
        """Ловит мутацию: `claimed_but_not_started` не сверяет актора
        `developer` записи `"agent run started"` — старт роли не-developer
        (например `test_author`) ложно засчитывался бы фактическим стартом
        разработчика (тот же класс регрессии, что и у `_occupies`)."""
        self.assertTrue(
            zone_lock.claimed_but_not_started(store.db(), self.TASK))

        store.journal(store.db(), self.TASK, "test_author",
                     "agent run started", "")
        self.assertTrue(
            zone_lock.claimed_but_not_started(store.db(), self.TASK),
            "старт не-developer ложно засчитан фактическим стартом")

        store.journal(store.db(), self.TASK, "developer",
                     "agent run started", "")
        self.assertFalse(
            zone_lock.claimed_but_not_started(store.db(), self.TASK))

    def test_release_claim_journals_fsm_actor_and_literal_action(self):
        """Ловит мутацию: `release_claim` пишет захват актором `developer`
        (спутав со своим же `claim`) или произвольным текстом действия —
        приёмочные тесты (AC-3/AC-4) сверяют журнал буквальной строкой
        `"zone claim released"`, не именем константы (SPEC требование 2)."""
        zone_lock.release_claim(store.db(), self.TASK)

        tail = store.task_steps(store.db(), self.TASK)[-1]
        self.assertEqual(tail["actor"], "fsm")
        self.assertEqual(tail["action"], "zone claim released")

    def test_ac4_cmd_zone_release_refuses_without_usable_reason(self):
        """Команда без годного основания (`None`, `""`, `"  "`, `"--x"`)
        отказывает с синтаксисом `--reason`, журнал не пишет и ожидание
        зоны не снимает.

        Группа: долгоживущий

        Подготовка — как в `test_operator_release_after_boundary_lifts_
        conflict`: своя зона `a/b`, другая задача в `in_dev` на `a/b`,
        запись `state -> in_dev`; занявшая задача уже сделала свой первый
        шаг (`_mark_already_started`, как в `test_release_before_boundary_
        does_not_lift_a_later_visit`) — без этого конфликта нет с самого
        начала, и «ожидание не снято» нечем было бы наблюдать; наличие
        конфликта до вызовов проверяется явно. Первая проверка — параметр `reason` в
        подписи команды (на базе его нет, и вызов с двумя аргументами дал
        бы ошибку вызова, а не провал проверки).

        Ловит мутацию: отказ только при `None` — случаи `""` и `"  "`
        проходят и пишут `RELEASE_ACTION`; `"--x"` принят за основание —
        случай `"--x"`; запись `RELEASE_ACTION` пишется до проверки
        основания — растёт число записей журнала и конфликт снят; проверка
        только в диспетчере, а не в команде — прямой вызов с `None`
        проходит без `SystemExit`; отказ без синтаксиса команды — сверка
        текста.
        """
        import inspect
        self.assertIn("reason",
                      inspect.signature(zone_lock.cmd_zone_release).parameters)
        self.set_own_zones("a/b")
        occupier = self.seed_other("in_dev", "a/b")
        self._mark_already_started(occupier)
        store.journal(store.db(), self.TASK, "system", "state -> in_dev", "")
        self.assertIsNotNone(zone_lock.blocking_conflict(
            store.db(), self.TASK, self.get_task()))
        before = len(store.task_steps(store.db(), self.TASK))

        for reason in (None, "", "  ", "--x"):
            with self.assertRaises(SystemExit, msg=repr(reason)) as ctx:
                zone_lock.cmd_zone_release(self.TASK, reason)
            self.assertIn('artel.py zone-release <id> --reason "<основание>"',
                          str(ctx.exception), repr(reason))
            self.assertEqual(len(store.task_steps(store.db(), self.TASK)),
                             before, repr(reason))
            self.assertIsNotNone(zone_lock.blocking_conflict(
                store.db(), self.TASK, self.get_task()), repr(reason))

    def test_ac6_cmd_zone_release_requires_reason_argument(self):
        """Основание `cmd_zone_release` обязательно в подписи: вызов без второго аргумента — ошибка вызова, журнал задачи не растёт.

        Группа: долгоживущий

        Сценарий на песочнице задачи: число записей журнала до вызова
        сравнивается с числом после вызова `cmd_zone_release(self.TASK)`.

        Ловит мутацию: значение по умолчанию у основания оставлено —
        `default` параметра `reason` равен `None`, а не `Parameter.empty`
        (первое утверждение), и вызов без основания даёт `SystemExit`, а не
        `TypeError`.
        """
        import inspect
        self.assertIs(
            inspect.signature(zone_lock.cmd_zone_release)
            .parameters["reason"].default,
            inspect.Parameter.empty)
        before = len(store.task_steps(store.db(), self.TASK))

        with self.assertRaises(TypeError):
            zone_lock.cmd_zone_release(self.TASK)
        self.assertEqual(len(store.task_steps(store.db(), self.TASK)), before)


if __name__ == "__main__":
    unittest.main()
