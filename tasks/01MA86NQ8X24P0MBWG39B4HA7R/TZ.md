---
task: 01MA86NQ8X24P0MBWG39B4HA7R
type: tz
author_role: operator
status: draft
schema_version: 2
---

# ТЗ: №4а. Принадлежность рабочей копии ожидаемому клону и точная ветка

# №4а. Принадлежность рабочей копии ожидаемому клону и точная ветка

Артель, эпик E01MA57AWQ48ZABPV9BRC94R56N, подзадача №4а. Набор codex-all, лимит $60. Основание — проверка принадлежности рабочей копии и точной ветки из черновика №4. Оператор согласовал только перечисленные ниже адаптации стендов после полной сверки и независимого подтверждения. ТЗ не разрешает правок или действий над внешними проектами.

## Требуется

На пути проверки рабочей копии перед использованием её данных отличать отсутствие ещё не созданной копии от недостоверной существующей. Для положительного результата требуются действительная регистрация, собственный корень и общий каталог ожидаемого клона и точная ветка задачи. Проверить вызывающие места в runner, fsm, fsm_autogate и advance_gates. При отказе не продвигать задачу на неподтверждённых данных. Дать объяснимую причину, сохранить данные и соседние задачи. Сохранить штатный первый запуск и совместимость с обычным путём через символическую ссылку на временный корень macOS. Только изолированные локальные проверки. Запрещены изменение реальных рабочих копий и ослабление проверок. Не менять правила сравнения версий, общую конфигурацию и проверки внешних проектов. №4б–г и №5 не закрывать по результатам этой части.

Источник на проверенном пине — orchestrator/workspace.py:257–276,494–505. В on_task_branch отсутствие ещё не созданной копии остаётся None, подтверждённая рабочая копия на точной ветке — True, недостоверная существующая копия — False. При отказе Git для существующего каталога не возвращать признак первого запуска. Сохранить доступный вызывающим местам контракт, диагностику и журнал, не менять публичные команды и формат ответов. Не удалять, не исправлять и не переключать проверяемые рабочие копии. Реальные проверки только на собственных временных локальных репозиториях без внешних адресов или учётных данных. Не вводить других общих отказов.

Сверить использующие это решение места в orchestrator/runner.py:599, orchestrator/fsm.py:1761, orchestrator/fsm_autogate.py:482, orchestrator/advance_gates/acceptance.py:895, orchestrator/advance_gates/tests_writing.py:434,770. Это места чтения, не зоны правки. При выявлении необходимости менять другие условия или потребителей запросить решение до правки. Аналитик получает завершённый опыт D1 в ТЗ, не выполняет пробных изменений и полного набора сам. Если актуальной проверки недостаточно, указать точно, что и почему ещё требуется проверить.

## Тесты и границы

Проверить реальные различимые состояния, включая штатное создание и рабочую ветку, другую ветку, отсутствие действительного подтверждения принадлежности копии, ошибку чтения и эквивалентные пути временного каталога. Сохранить действующее покрытие tests/test_workspace.py:283–300, не дублировать старые проверки. Автор тестов отвечает за новые методы в существующем классе OnTaskBranchTest в его стиле, без смены старого кода, импортов и общей подготовки. Определить исход каждой проверки до реализации, отделить проходящие на базе от падающих. Сохранить пределы сценариев и вариантов, по возможности использовать малые проверки решений. Для разовых проверок указывать владельца и наблюдаемое свидетельство.

Только разработчику при реализации разрешено адаптировать подготовку рабочих копий в следующих десяти случаях. В tests/test_invariants.py только одно приложение PLAN, никакой прямой правки. Остальные три файла — изменения исключительно подготовки этих случаев в кодовой ветке. Сохранить тестовые имена, все проверки, ожидания и вызовы, число случаев, смысл и чувствительность к поломкам. Не подменять проверяемое решение, не добавлять разрешения на изменение прежних тестов. В SPEC дать по каждому случаю обоснование необходимости и сохранности проверок. В девяти требуется зарегистрированная локальная копия на своей ветке, в случае разработчика из test_review_package начальный каталог отсутствует и создаётся при первом штатном вызове. Подготовка не должна менять условия соседних случаев. Учитывать прямой запуск модулей и ограничения среды Git. Показать версии, применимость и обратимость приложения PLAN и покрытие в CI. Если потребуются иные изменения исторических тестов или прав, эскалация до изменения.

- tests/test_auto_cycle.py::AutoStopsWhereTheOperatorIsNeededTest::test_review_iterations_are_passed_without_the_operator
- tests/test_invariants.py::CountersNeverResetTest::test_no_transition_of_the_full_cycle_resets_a_counter
- tests/test_invariants.py::FreshVerdictGuardsAcceptanceTest::test_escalation_and_return_do_not_make_the_verdict_fresh
- tests/test_invariants.py::FreshVerdictGuardsAcceptanceTest::test_every_return_to_dev_requires_a_new_verdict
- tests/test_invariants.py::FreshVerdictGuardsAcceptanceTest::test_stale_verdict_is_not_passed_by_any_command
- tests/test_review_freshness.py::ReviewFreshnessScenarioTest::test_fresh_verdict_passes_to_acceptance
- tests/test_review_freshness.py::ReviewFreshnessScenarioTest::test_reviewer_prompt_asks_for_next_iteration
- tests/test_review_freshness.py::ReviewFreshnessScenarioTest::test_stale_approved_does_not_pass_after_acceptance_reject
- tests/test_review_freshness.py::ReviewFreshnessScenarioTest::test_stale_verdict_is_journaled
- tests/test_review_package.py::CmdRunReviewPackageTest::test_developer_step_has_no_package

Зоны: orchestrator/workspace.py, tests/test_workspace.py, tests/test_auto_cycle.py, tests/test_review_freshness.py, tests/test_review_package.py
Приложением: tests/test_invariants.py
Только чтение: orchestrator/artel.py, orchestrator/runner.py, orchestrator/fsm.py, orchestrator/fsm_autogate.py, orchestrator/advance_gates/acceptance.py, orchestrator/advance_gates/tests_writing.py

Не входит: orchestrator/doctor/orphans.py, orchestrator/prune.py, orchestrator/doctor/preflight.py, orchestrator/stack.py, orchestrator/models.py, orchestrator/plank_run.py, orchestrator/fsm_advance.py

Не изменять поведение registered_paths и общих средств регистрации для прочих потребителей. Прямая правка tests/test_invariants.py запрещена. Выданное разрешение относится только к приложению PLAN о подготовке четырёх указанных случаев. Других защищённых путей поставка не требует.

## Предварительный опыт D1 для №4а, 19.12.2026

Проверка сессии при Операторе по отдельному разрешению. Проверенный пин 2ad8627a7ba9ce31ab957c54721d04a7b965741d. Условие и все адаптации проверены вместе. Область — on_task_branch, не расширять условие на другие точки без новой сверки. Пробная правка иллюстрирует совместимость входа и стендов, не доказывает достаточность реализации. Только временные отдельные клоны, локальный origin, раздельные HOME, чистая база без диффа. SHA256 фактически приложенного диффа 1cd40fbdd8469d1eb76f3c52f14bc67c1e5c63f14771d471539e7a988cb93c4f.

Полный сбор python3 -m pytest -q -p no:cacheprovider --collect-only tests/ и та же команда для каждого @partN.txt, полученного scripts.ci_suite_parts.select(tree,N,4). В обоих деревьях 13 000 идентификаторов с кратностью. Четыре последовательных запуска на каждое дерево под общим замком python3 orchestrator/artel.py suite-lock --reason "D1-own 2ad8627a <режим> N/4" -- <изолированная копия> python3 -m pytest @partN.txt -q -n 8 --dist worksteal -p no:cacheprovider -p timeout -p xdist -o timeout=120 --junitxml=partN.xml. Запускался python3 из окружения Пульта. Временные каталоги и режим изолированы. Состав частей и завершённых случаев JUnit равен полному сбору, включая кратность. Не доказывает эквивалентность другому порядку исполнения или взаимодействиям между частями в одном процессе.

- base, часть 1 — 2664 passed, 2 skipped, 1689 subtests passed in 233.77s (0:03:53)
- base, часть 2 — 3406 passed, 3479 subtests passed in 338.31s (0:05:38)
- base, часть 3 — 3508 passed, 2 skipped, 1609 subtests passed in 315.02s (0:05:15)
- base, часть 4 — 3417 passed, 1 skipped, 2668 subtests passed in 242.98s (0:04:02)
- probe, часть 1 — 2664 passed, 2 skipped, 1689 subtests passed in 240.51s (0:04:00)
- probe, часть 2 — 3406 passed, 3479 subtests passed in 336.75s (0:05:36)
- probe, часть 3 — 3508 passed, 2 skipped, 1612 subtests passed in 311.72s (0:05:11)
- probe, часть 4 — 3417 passed, 1 skipped, 2667 subtests passed in 244.84s (0:04:04)

На каждом дереве 12 995 тестов прошли, 5 пропущены. Общие падения [], только база [], только опыт [], ошибки []. Причины пропусков одинаковы. Эти случаи не подтверждают проверяемые свойства.

- tests/test_01m3yqb4kmady0bet5n8279n6b_start_precision.py::DoctorStartPrecisionTest::test_ac1_doctor_does_not_name_cycle_started_after_pin_with_proc точный источник /proc есть только на Linux
- tests/test_01m3yqb4kmady0bet5n8279n6b_start_precision.py::PinUpdateStartPrecisionTest::test_ac1_cycle_started_after_shift_is_not_named_with_proc точный источник /proc есть только на Linux
- tests/test_01m6ezxvfgxc6wbda9qjesazrw_hosting_registry.py::test_ac15_full_suite_check_without_ci_module[both] в реестре forge нет хостинга без job_test_report
- tests/test_01m6ezxvfgxc6wbda9qjesazrw_hosting_registry.py::test_ac15_full_suite_check_without_ci_module[ci] в реестре forge нет хостинга без job_test_report
- tests/test_01m6paj61d4pyap79adrpa6mwv_compose_docker.py::test_ac17_real_docker_compose_run настоящий Docker недоступен: Docker не отвечает, образа нет в локальном кэше или выставлена CI

Счётчики успешных подтестов, не входящих в состав collect-only, различались в части 3 (база 1 609, опыт 1 612) и части 4 (база 2 668, опыт 2 667). Причина расхождения по полному набору не установлена. Идентичность всех подтестов набора не утверждается. В отдельном парном прогоне пяти файлов (четыре файла стендов и tests/test_workspace.py) совпали все 336 тестов по числу успешных исходов и 1255 подтестов по идентификаторам, контексту, статусу и кратности. Отдельная сверка пяти файлов в изолированных копиях без xdist на том же пине, команда python3 check-files.py 2ad8627a7ba9ce31ab957c54721d04a7b965741d, затем python3 compare-files.py. Пробный дифф ниже является материалом опыта, не готовым приложением PLAN и не разрешением прямой правки.

На контрольном срезе до смены пина проба без адаптации давала десять падений. Этот результат не перенесён на новую базу. На текущем пине дополнительно отдельно прошли десять случаев и 35 подтестов на чистом дереве, только со стендами и с пробной проверкой и стендами. Независимая статическая сверка показала сохранение состава 257 методов и 653 вызовов assert* в четырёх файлах. Локальная проверка не заменяет CI с приложением PLAN и независимую приёмку фактической поставки.

### Точный пробный дифф

```diff
diff --git a/orchestrator/workspace.py b/orchestrator/workspace.py
index afa8773a..1b79f0ab 100644
--- a/orchestrator/workspace.py
+++ b/orchestrator/workspace.py
@@ -497,12 +497,25 @@ def on_task_branch(task_id: str, branch: str,
     задачи; `None` — ещё не заведена (сверять не с чем, AC-8 T045)."""
     target = target or task_target(task_id)
     wt_path = path(task_id, target)
-    if not _registered(repo(target), wt_path):
-        return None
-    res = gitcmd.in_repo(wt_path, "rev-parse", "--abbrev-ref", "HEAD")
-    if res is None or res.returncode != 0:
-        return None
-    return res.stdout.strip() == branch
+    clone = repo(target)
+    if not _registered(clone, wt_path):
+        return False if wt_path.exists() else None
+    ref = gitcmd.in_repo(wt_path, "symbolic-ref", "-q", "HEAD")
+    if ref is None or ref.returncode != 0 or ref.stdout.rstrip("\n") != "refs/heads/" + branch:
+        return False
+    for root in (clone, wt_path):
+        info = gitcmd.in_repo(root, "rev-parse", "--path-format=absolute",
+                              "--git-common-dir", "--show-toplevel")
+        if info is None or info.returncode != 0:
+            return False
+        try:
+            common, top = info.stdout.splitlines()
+            if (Path(common).resolve(strict=True) != (clone / ".git").resolve(strict=True)
+                    or Path(top).resolve(strict=True) != root.resolve(strict=True)):
+                return False
+        except (OSError, ValueError, RuntimeError):
+            return False
+    return True
 
 
 def remove(task_id: str, target: str | None = None) -> str:
diff --git a/tests/test_auto_cycle.py b/tests/test_auto_cycle.py
index d8077668..f31ea07e 100644
--- a/tests/test_auto_cycle.py
+++ b/tests/test_auto_cycle.py
@@ -490,6 +490,7 @@ class AutoStopsWhereTheOperatorIsNeededTest(AutoCycleTest):
         Операторе вместо возврата в `in_dev` к шагу developer — задача не
         доходит до `acceptance` за четыре агентских шага.
         """
+        _registered_task_fixture(self)
         self.patch_object(ci, "verifying_status",
                           lambda branch, repo=None: (ci.VERIFYING_GREEN,
                                           "CI коммита aaaaaaaa зелёный (2 проверок)"))
@@ -1827,5 +1828,33 @@ class PreAdvanceMandateRefusalRepeatTest(AutoCycleTest):
         self.assertIsInstance(first, auto.Stop)
 
 
+def _registered_task_fixture(case):
+    from orchestrator import workspace as ws
+    from tests.sandbox import _REAL_RUN
+    from unittest.mock import patch
+    clone = ws.repo(config.DEFAULT_TARGET)
+    wt = ws.path(case.TASK, config.DEFAULT_TARGET)
+    branch = case.task_row()["branch"]
+    assert clone.parent.parent.resolve() == config.PROJECTS.resolve()
+    assert wt.parent.parent == clone.parent and not wt.exists()
+    if not (clone / ".git" / "HEAD").is_file():
+        _REAL_RUN(["git", "init", "-q", "-b", "main", str(clone)], check=True)
+    _REAL_RUN(["git", "-C", str(clone), "worktree", "add", "-q",
+               "--orphan", "-b", branch, str(wt)], check=True)
+    previous = gitcmd.in_repo
+    def read(root, *args, **kwargs):
+        if root in (clone, wt) and args in (
+            ("worktree", "list", "--porcelain"),
+            ("symbolic-ref", "-q", "HEAD"),
+            ("rev-parse", "--abbrev-ref", "HEAD"),
+            ("rev-parse", "--path-format=absolute", "--git-common-dir", "--show-toplevel"),
+        ):
+            return _REAL_RUN(["git", "-C", str(root), *args], capture_output=True, text=True)
+        return previous(root, *args, **kwargs)
+    source = patch.object(gitcmd, "in_repo", read)
+    source.start()
+    case.addCleanup(source.stop)
+
+
 if __name__ == "__main__":
     unittest.main()
diff --git a/tests/test_invariants.py b/tests/test_invariants.py
index 96b7be93..c56b1569 100644
--- a/tests/test_invariants.py
+++ b/tests/test_invariants.py
@@ -1148,6 +1148,10 @@ class FreshVerdictGuardsAcceptanceTest(FsmTest):
     tests/test_review_freshness.py.
     """
 
+    def setUp(self):
+        super().setUp()
+        _registered_task_fixture(self)
+
     def test_every_return_to_dev_requires_a_new_verdict(self):
         """Требование 2.2: путь SPEC → ревью → приёмка → возврат → ревью."""
         self.write_spec("ready")
@@ -1689,6 +1693,8 @@ class CountersNeverResetTest(FsmTest):
         patcher = patch_sleep(runner, lambda _: None)
         patcher.start()
         self.addCleanup(patcher.stop)
+        if self._testMethodName == "test_no_transition_of_the_full_cycle_resets_a_counter":
+            _registered_task_fixture(self)
 
     def counters(self) -> dict:
         row = self.task_row()
@@ -2723,6 +2729,34 @@ class StdlibOnlyImportsInvariantTest(unittest.TestCase):
             f"{clean_violations}")
 
 
+def _registered_task_fixture(case):
+    from orchestrator import workspace as ws
+    from tests.sandbox import _REAL_RUN
+    from unittest.mock import patch
+    clone = ws.repo(config.DEFAULT_TARGET)
+    wt = ws.path(case.TASK, config.DEFAULT_TARGET)
+    branch = case.task_row()["branch"]
+    assert clone.parent.parent.resolve() == config.PROJECTS.resolve()
+    assert wt.parent.parent == clone.parent and not wt.exists()
+    if not (clone / ".git" / "HEAD").is_file():
+        _REAL_RUN(["git", "init", "-q", "-b", "main", str(clone)], check=True)
+    _REAL_RUN(["git", "-C", str(clone), "worktree", "add", "-q",
+               "--orphan", "-b", branch, str(wt)], check=True)
+    previous = gitcmd.in_repo
+    def read(root, *args, **kwargs):
+        if root in (clone, wt) and args in (
+            ("worktree", "list", "--porcelain"),
+            ("symbolic-ref", "-q", "HEAD"),
+            ("rev-parse", "--abbrev-ref", "HEAD"),
+            ("rev-parse", "--path-format=absolute", "--git-common-dir", "--show-toplevel"),
+        ):
+            return _REAL_RUN(["git", "-C", str(root), *args], capture_output=True, text=True)
+        return previous(root, *args, **kwargs)
+    source = patch.object(gitcmd, "in_repo", read)
+    source.start()
+    case.addCleanup(source.stop)
+
+
 if __name__ == "__main__":
     unittest.main()
 
diff --git a/tests/test_review_freshness.py b/tests/test_review_freshness.py
index 6099fb49..bf648756 100644
--- a/tests/test_review_freshness.py
+++ b/tests/test_review_freshness.py
@@ -258,6 +258,7 @@ class ReviewFreshnessScenarioTest(unittest.TestCase):
         применим к `acceptance` — та же проверка «возврат требует нового
         вердикта», без необходимости зеленить CI веткой.
         """
+        _registered_task_fixture(self)
         self.write_review("approved", 1)
         self.capture(fsm.cmd_advance, self.TASK)
         self.assertEqual(self.task_row()["state"], "acceptance")
@@ -375,5 +376,33 @@ class MigrationTest(unittest.TestCase):
         self.assertEqual(row["reviewed_iter"], 0)
 
 
+def _registered_task_fixture(case):
+    from orchestrator import workspace as ws
+    from tests.sandbox import _REAL_RUN
+    from unittest.mock import patch
+    clone = ws.repo(config.DEFAULT_TARGET)
+    wt = ws.path(case.TASK, config.DEFAULT_TARGET)
+    branch = case.task_row()["branch"]
+    assert clone.parent.parent.resolve() == config.PROJECTS.resolve()
+    assert wt.parent.parent == clone.parent and not wt.exists()
+    if not (clone / ".git" / "HEAD").is_file():
+        _REAL_RUN(["git", "init", "-q", "-b", "main", str(clone)], check=True)
+    _REAL_RUN(["git", "-C", str(clone), "worktree", "add", "-q",
+               "--orphan", "-b", branch, str(wt)], check=True)
+    previous = gitcmd.in_repo
+    def read(root, *args, **kwargs):
+        if root in (clone, wt) and args in (
+            ("worktree", "list", "--porcelain"),
+            ("symbolic-ref", "-q", "HEAD"),
+            ("rev-parse", "--abbrev-ref", "HEAD"),
+            ("rev-parse", "--path-format=absolute", "--git-common-dir", "--show-toplevel"),
+        ):
+            return _REAL_RUN(["git", "-C", str(root), *args], capture_output=True, text=True)
+        return previous(root, *args, **kwargs)
+    source = patch.object(gitcmd, "in_repo", read)
+    source.start()
+    case.addCleanup(source.stop)
+
+
 if __name__ == "__main__":
     unittest.main()
diff --git a/tests/test_review_package.py b/tests/test_review_package.py
index 107aac39..739b8c36 100644
--- a/tests/test_review_package.py
+++ b/tests/test_review_package.py
@@ -1145,8 +1145,12 @@ class CmdRunReviewPackageTest(unittest.TestCase):
         автокоммитом PLAN.md из каталога документов — и тест покраснеет."""
         # Рабочая копия задачи в области проекта (ADR-0021 п.1, этап 2):
         # `workspace.ensure` подменена, каталог чекпоинту заводим сами.
-        workspace.path(self.TASK).mkdir(parents=True)
-        _, argv = self.run_agent("in_dev")
+        prepare = workspace.ensure
+        def create(task_id, branch):
+            workspace.path(task_id).mkdir(parents=True, exist_ok=True)
+            return prepare(task_id, branch)
+        with mock.patch.object(workspace, "ensure", create):
+            _, argv = self.run_agent("in_dev")
 
         self.assertNotIn("--- РЕВЬЮ-ПАКЕТ ---", self.prompt())
         self.assertEqual(self.journal_details("ревью-пакет собран"), [])
```
