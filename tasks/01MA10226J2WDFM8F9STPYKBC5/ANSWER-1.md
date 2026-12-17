---
task: 01MA10226J2WDFM8F9STPYKBC5
type: answer
author_role: operator
status: ready
schema_version: 2
---

# ANSWER-1: ответ Оператора

## Ответы

Вариант А. Для продолжения SPEC использовать новое доказательство D1. Исполнитель — уполномоченная сессия Оператора, 17.12.2026. Проверенный исходный SHA задачи, обеих изолированных копий и их чистой базы 82eb81eff18bcf788a79e5d3d349fc6a3b690f7b, CI основной ветки на нём успешен (49936595351), предыдущий CI кода P1 успешен (49931239947). Закреплённый пульт 39d82ab7 не перемещался. Его старый опыт в ТЗ приведён для истории, заменён для этого решения данными ниже. Исходник задачи проверен непосредственно по HEAD. В сравнении с закреплённым пультом восемь дополнительных тестов P1. Исполняемый скрипт деления на части не менялся.

Стенд и команды. Рабочий каталог протокола относительно корня проекта:
L=.artel/c1-prep-20261217/D1-82eb81eff18bcf788a79e5d3d349fc6a3b690f7b
H=82eb81eff18bcf788a79e5d3d349fc6a3b690f7b
P=.artel/venv/bin/python3
"$P" "$L/prepare.py" "$H"
"$P" -u "$L/suite.py" "$H" probe base
"$P" "$L/recheck.py" "$H"
"$P" "$L/verify-results.py"
При запуске отдельный локальный источник source.git проверен по SHA. Каждая копия — git clone --no-local --single-branch --branch main, отдельный HOME и изолированный origin, PYTHONPATH не задан. Только для probe выполнен git apply probe.diff. Git diff HEAD и ссылки контролировались после частей. Внутри каждой копии python -m pytest -q -p no:cacheprovider --collect-only tests/ и аналогично @partN.txt для разбиения scripts.ci_suite_parts.select(tree,N,4). Каждый запуск через orchestrator/artel.py suite-lock --reason "C1-A2 82eb81ef MODE N/4" -- с переходом в изолированную копию, затем python -m pytest @partN.txt -q -n 8 --dist worksteal -p no:cacheprovider -p timeout -p xdist -o timeout=120 --junitxml=partN.xml. Полные команды с абсолютными путями в MODE/partN.cmd. Проверка collections.Counter по ID полного сбора, четырёх частей и фактических записей JUnit с кратностью. Число подслучаев учитывается отдельно. Разбиение не проверяет взаимодействие между частями и иной порядок единого запуска.

Результаты по частям, точные ID падений и общие пропуски с причинами:
probe full 12194
1 2521 log 1 failed, 2518 passed, 2 skipped, 1642 subtests passed in 251.87s (0:04:11)
2 3405 log 3405 passed, 3476 subtests passed in 479.73s (0:07:59)
3 3120 log 2 failed, 3117 passed, 2 skipped, 1587 subtests passed in 439.07s (0:07:19)
4 3148 log 3147 passed, 1 skipped, 1738 subtests passed in 364.11s (0:06:04)
base full 12194
1 2521 log 2519 passed, 2 skipped, 1643 subtests passed in 251.60s (0:04:11)
2 3405 log 3405 passed, 3476 subtests passed in 446.83s (0:07:26)
3 3120 log 3118 passed, 2 skipped, 1588 subtests passed in 312.88s (0:05:12)
4 3148 log 3147 passed, 1 skipped, 1736 subtests passed in 281.69s (0:04:41)
same collection and completed case counts, including repetitions.
probe-only
tests/test_01m4mqagrwmwr0gfdm9086p3td_spec_audit_flow.py::SignalDepthTest::test_ac9_protected_path_switches_to_full_review
tests/test_01m70s13qh8bae8jet84dpza7b_compose_paths.py::test_ac4_env_copy_removed_on_every_exit[ni_timeout]
tests/test_spec_audit_gate.py::EscalationReturnEntryTest::test_return_from_escalation_into_audit_records_a_new_entry
base-only
both
skip tests/test_01m3yqb4kmady0bet5n8279n6b_start_precision.py::DoctorStartPrecisionTest::test_ac1_doctor_does_not_name_cycle_started_after_pin_with_proc точный источник /proc есть только на Linux
skip tests/test_01m3yqb4kmady0bet5n8279n6b_start_precision.py::PinUpdateStartPrecisionTest::test_ac1_cycle_started_after_shift_is_not_named_with_proc точный источник /proc есть только на Linux
skip tests/test_01m6ezxvfgxc6wbda9qjesazrw_hosting_registry.py::test_ac15_full_suite_check_without_ci_module[both] в реестре forge нет хостинга без job_test_report
skip tests/test_01m6ezxvfgxc6wbda9qjesazrw_hosting_registry.py::test_ac15_full_suite_check_without_ci_module[ci] в реестре forge нет хостинга без job_test_report
skip tests/test_01m6paj61d4pyap79adrpa6mwv_compose_docker.py::test_ac17_real_docker_compose_run настоящий Docker недоступен: Docker не отвечает, образа нет в локальном кэше или выставлена CI
probe.diff 2c494099f1ac0979ababc3e92d86c522ac00a1cc25319376fddb8a5bbcc5e298
probe/applied.diff 5c5d5486351438939c42fb7813f2c93dbd629d3fac231b8fbc2ae74a32721c36
base/applied.diff e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855
suite.py 5d8b23bfff88767e004a53f68b29c11a2d6be930ce703eb735277ac19d0b9b6e

Чистая база — 0 падений, перечень пуст. Обе копии по 12194 основных ID, пять одинаковых пропусков. В полном пробном прогоне воспроизведены п. 6 (ранний отказ защищённой зоны) и п. 8 (нет доступного SPEC при возврате). Третий сбой ni_timeout в обвязке compose дал пустой журнал запуска. На обеих копиях отдельно через python -m pytest -p no:xdist -p no:cacheprovider -p timeout -o timeout=120 -q с полным ID ni_timeout прошёл за 4,52 и 4,41 с. Он не проверяет ни одну из изменённых веток FSM, зависимость от диффа не установлена, менять нельзя.
П. 7 зависит от случайного выбора. В полном опыте на этот раз падения нет. В двух отдельных изолированных копиях на том же SHA проведён контроль с одинаковым зерном 3280387012. Точный вызов:
/Users/al.sidorenko/projects/artel/.artel/venv/bin/python3 -c 'import random,unittest;from tests.test_01m4mqagrwmwr0gfdm9086p3td_spec_audit_flow import SignalDepthTest;random.seed(1);result=unittest.TextTestRunner(verbosity=2).run(SignalDepthTest("test_ac9_path_category_share0_switches_to_full_review"));raise SystemExit(int(not result.wasSuccessful()))'
tests/test_01m4mqagrwmwr0gfdm9086p3td_spec_audit_flow.py::SignalDepthTest::test_ac9_path_category_share0_switches_to_full_review на чистой базе прошёл, с диффом — отказ до spec_audit на gates.yaml. Воспроизводит причину п. 7 вне зависимости от случайности полного прогона. Логи recheck-seed.log, recheck-timeout.log. Все три ранее согласованные адаптации сохраняются строго по ТЗ и решению №10. Новых изменений тестов нет. Условие пробы моделирует только ранний отказ и доступность SPEC, полноту реализации A2 не доказывает. Зоны и лимиты неизменны.
Точный применённый дифф probe (база без изменений):
diff --git a/orchestrator/fsm.py b/orchestrator/fsm.py
index ba88b0c5..27ecae64 100644
--- a/orchestrator/fsm.py
+++ b/orchestrator/fsm.py
@@ -1426,6 +1426,13 @@ def _replaced_tests_declaration(conn, task_id: str, t, spec_text: str) -> tuple:
     return "\n".join(item.line for item in items), ""
 
 
+def _a2_probe(conn, task_id, meta):
+    reason = _spec_protected_zones_refusal(conn, task_id, meta)
+    if reason:
+        print("A2 sample:", reason)
+    return bool(reason)
+
+
 def _spec_protected_zones_refusal(conn, task_id: str, meta: dict) -> str:
     """Причина отказа `approve` на гейте SPEC по защищённым зонам либо
     пустая строка (SPEC 01M45FK56DWMNBRKA1VWM12H19, требования 2-3, AC-10):
@@ -1932,6 +1939,12 @@ def _approve_escalated(conn, task_id: str, t, state: str, sid: str,
     # вердикту ревьювера и по исчерпанным лимитам его не пишут и, как
     # раньше, уходят в in_dev: там работа и продолжается.
     back = t["escalated_from"] or "in_dev"
+    if back == "spec_audit":
+        branch, foreign = artifact_source.resolve(conn, task_id)
+        text = (_read_branch_text_or_refuse(conn, task_id, branch, "SPEC.md")
+                if foreign else _disk_spec_text(task_id))
+        if not text or _a2_probe(conn, task_id, yamlmini.frontmatter(text) or {}):
+            return
     # Эскалация «чужой коммит» (SPEC 01M6AB4VE2R0Q2V5D4MMJGNGH7, требование
     # 5; ANSWER-1 п. 6): голова ветки на сервере на момент этого `approve`
     # становится принятой.
@@ -2280,6 +2293,8 @@ def _cmd_spec_audit(conn, task_id: str) -> None:
     spec_text = _read_branch_text_or_refuse(conn, task_id, branch, "SPEC.md")
     if spec_text is None:
         return
+    if _a2_probe(conn, task_id, yamlmini.frontmatter(spec_text) or {}):
+        return
     budget.apply_spec_budget(conn, t, yamlmini.frontmatter(spec_text) or {})
     store.set_state(conn, task_id, spec_audit.STATE, "operator",
                     expected_state=state,
diff --git a/orchestrator/fsm_advance.py b/orchestrator/fsm_advance.py
index 9156c2da..e67caf6f 100644
--- a/orchestrator/fsm_advance.py
+++ b/orchestrator/fsm_advance.py
@@ -222,6 +222,8 @@ def spec_writing(conn, task_id: str, t, tdir, target: str, state: str) -> bool:
             return False
         if fsm.guard_refuses(conn, task_id, tdir / "SPEC.md", text=spec_text):
             return True
+        if fsm._a2_probe(conn, task_id, meta):
+            return True
         # До смены состояния: потолок задачи должен стоять уже к тому
         # моменту, когда Оператор смотрит на неё на гейте SPEC, — а у задачи
         # с ТЗ раньше: шаг аудитора идёт под потолком SPEC.
