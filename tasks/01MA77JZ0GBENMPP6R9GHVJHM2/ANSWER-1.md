---
task: 01MA77JZ0GBENMPP6R9GHVJHM2
type: answer
author_role: operator
status: ready
schema_version: 2
---

# ANSWER-1: ответ Оператора

## Ответы

Вариант А. Дополнительный D1 по пути с приложениями PLAN. Уполномоченная сессия Оператора. Пин 533f26e604cbcb618f385f0c410ecb98dd14c4ce. Порядок на общем пути проверен в отдельных одноразовых копиях. Условие теперь стоит непосредственно перед ci.full_suite_publication внутри _appendix_ci_refusal после локальных проверок, а перед ci.job_full_suite видимость проверяется также при отсутствии приложений. Единственное действие относительно удалённой ветки в пробном условии — чтение локального origin. Реальных публикаций, сетевых вызовов провайдера, вызовов платных ролей и изменений рабочего Пульта в опыте нет. Чистая база с пустым diff. Пробный diff из git diff HEAD во второй копии ниже.

```diff
diff --git a/orchestrator/acceptance.py b/orchestrator/acceptance.py
index f6e704a0..618d104d 100644
--- a/orchestrator/acceptance.py
+++ b/orchestrator/acceptance.py
@@ -5442,7 +5442,7 @@ def _worktree_dirt(wt: Path) -> str:
 
 
 def _appendix_ci_refusal(conn, task_id: str, repo: Path, sha: str,
-                         base: str) -> str:
+                         base: str, *, before_ci=None) -> str:
     """Причина не принять итог CI головы `sha` для дерева гейта с
     приложениями PLAN; пусто — CI доказал наложение тех же приложений
     (условия 3а–3з требования 3). Без приложений и не у артели — прежняя
@@ -5469,6 +5469,10 @@ def _appendix_ci_refusal(conn, task_id: str, repo: Path, sha: str,
                                      CI_PUBLISHER_REL):
         return (f"{_APPENDIX_REFUSAL}{CI_PUBLISHER_REL} головы не равен "
                 f"origin/{base} или не прочитан")
+    if before_ci is not None:
+        reason = before_ci(sha)
+        if reason:
+            return reason
     published, why = ci.full_suite_publication(sha, repo=repo)
     if published is None:
         return f"{_APPENDIX_REFUSAL}{why}"
@@ -5570,11 +5574,29 @@ def _ci_job_run(conn, root: Path, task_id: str, branch: str, repo: Path,
         base = entry.get("base") or config.MAIN_BRANCH
         # Дерево гейта с приложениями PLAN принимается по доказательству CI
         # так же, как в режиме `local` (SPEC 01M8Y3AMYESVF3JK1AK4KX18KQ).
+        def appendix_condition(head):
+            if actor != "operator" or profile.project != "artel":
+                return _appendix_ci_refusal(conn, task_id, repo, head, base)
+            return _appendix_ci_refusal(
+                conn, task_id, repo, head, base, before_ci=publication_refusal)
+
+        def publication_refusal(head):
+            if actor != "operator" or profile.project != "artel":
+                return ""
+            if not _freshness_held(entry) and not gitcmd.is_ancestor(
+                    f"refs/remotes/origin/{base}", head, repo=repo):
+                return "D1-422: несвежая голова"
+            remote, error = gitcmd.remote_ref_state(f"refs/heads/{branch}", repo=repo)
+            if error or not remote or remote != head:
+                return "D1-422: публикация проверяемой головы не подтверждена"
+            return ""
+
         sha, reason, bases = _ci_result_conditions(
             root, branch, repo, base,
             freshness_held=_freshness_held(entry),
-            appendix_refusal=lambda head: _appendix_ci_refusal(
-                conn, task_id, repo, head, base))
+            appendix_refusal=appendix_condition)
+        if not reason:
+            reason = publication_refusal(sha)
     result = None
     if not reason:
         result = ci.job_full_suite(profile.project, sha, job)
```

Обе копии созданы из указанного пина с собственными HOME и локальными origin. Параметры одинаковые. Для каждого режима base и probe последовательно собраны tests/ и четыре списка из scripts.ci_suite_parts.select(tree,N,4). Из корня каждого дерева python3 -m pytest -q -p no:cacheprovider --collect-only tests/ и python3 -m pytest -q -p no:cacheprovider --collect-only @partN.txt. Из каталога Пульта с тем же интерпретатором .artel/venv/bin/python3 и переходом в каталог временной копии под блокировкой для каждого N=1,2,3,4 и режима M=base,probe выполнено следующее.

python3 orchestrator/artel.py suite-lock --reason 'D1-422 533f26e6 M N/4' -- <переход в изолированную копию с чистым окружением> python3 -m pytest @partN.txt -q -n 8 --dist worksteal -p no:cacheprovider -p timeout -p xdist -o timeout=120 --junitxml=partN.xml

Дословные команды и списки сохранены локально у Оператора в acceptance-ci/appendix/scoped/M/partN.cmd и partN.txt. Для обеих копий коды завершения [0,0,0,0]. По полному сбору, сбору частей и фактическим отчётам JUnit сверены все ID с кратностью. Размеры частей [2666, 3406, 3366, 3161]. База и проба по 12 599 тестов, 12 594 прошли, 5 пропущено. ID падений на базе [], на пробе [], только на базе [], новых [], общих []. Потерянных и добавленных ID нет. Порядок и взаимодействие тестов между разными частями единого процесса не проверены. Одинаковые пропуски в обеих копиях, по ним совместимость не подтверждается.

- tests/test_01m3yqb4kmady0bet5n8279n6b_start_precision.py::DoctorStartPrecisionTest::test_ac1_doctor_does_not_name_cycle_started_after_pin_with_proc точный источник /proc есть только на Linux
- tests/test_01m3yqb4kmady0bet5n8279n6b_start_precision.py::PinUpdateStartPrecisionTest::test_ac1_cycle_started_after_shift_is_not_named_with_proc точный источник /proc есть только на Linux
- tests/test_01m6ezxvfgxc6wbda9qjesazrw_hosting_registry.py::test_ac15_full_suite_check_without_ci_module[both] в реестре forge нет хостинга без job_test_report
- tests/test_01m6ezxvfgxc6wbda9qjesazrw_hosting_registry.py::test_ac15_full_suite_check_without_ci_module[ci] в реестре forge нет хостинга без job_test_report
- tests/test_01m6paj61d4pyap79adrpa6mwv_compose_docker.py::test_ac17_real_docker_compose_run настоящий Docker недоступен: Docker не отвечает, образа нет в локальном кэше или выставлена CI

Дополнительная проверка порядка. Реальные fsm._approve_acceptance, _ci_job_run, _ci_result_conditions и _appendix_ci_refusal. На локальном Git-дублёре наблюдались H0=2d3342c8f4f705d8fa596ad732275f149f99a3fa и H1=09585c9d96121cc45af4a702c391e169f21e065e. H0 предок H1. Имитация результата публикации переключением между локальными origin с прежней, новой или отсутствующей головой. Отправок нет, в каждом случае проверена неизменность origin. Фикстуры для ранних гейтов, состояния и вызова полного набора, деревьев, данных PLAN, доказательства CI и результата задания. Не испытание реальной отправки или внешнего API. Сначала база, затем проба. manual, pull, lock — гейты до проверки. read — прочитанная удалённая голова. proof — запрос доказательства наложения. job — запрос результата полного набора. Справа состояние модели приёмки.

```
blocked-manual manual acceptance
blocked-pull manual,pull acceptance
blocked-lock manual,pull,lock acceptance
blocked-dirty manual,pull,lock acceptance
old-with-plan manual,pull,lock,proof:H1 acceptance
old-without-plan manual,pull,lock,job:H1 acceptance
missing manual,pull,lock,proof:H1 acceptance
confirmed-no-proof manual,pull,lock,proof:H1 acceptance
confirmed-wrong-proof manual,pull,lock,proof:H1 acceptance
confirmed-red manual,pull,lock,proof:H1,job:H1 acceptance
confirmed-unknown manual,pull,lock,proof:H1,job:H1 acceptance
confirmed-green manual,pull,lock,proof:H1,job:H1 merge_gate
confirmed-direct manual,pull,lock,job:H1 merge_gate
retry-old manual,pull,lock,proof:H1 acceptance
retry-confirmed manual,pull,lock,proof:H1,job:H1 merge_gate
blocked-manual manual acceptance
blocked-pull manual,pull acceptance
blocked-lock manual,pull,lock acceptance
blocked-dirty manual,pull,lock acceptance
old-with-plan manual,pull,lock,read:H0 acceptance
old-without-plan manual,pull,lock,read:H0 acceptance
missing manual,pull,lock,read:absent acceptance
confirmed-no-proof manual,pull,lock,read:H1,proof:H1 acceptance
confirmed-wrong-proof manual,pull,lock,read:H1,proof:H1 acceptance
confirmed-red manual,pull,lock,read:H1,proof:H1,read:H1,job:H1 acceptance
confirmed-unknown manual,pull,lock,read:H1,proof:H1,read:H1,job:H1 acceptance
confirmed-green manual,pull,lock,read:H1,proof:H1,read:H1,job:H1 merge_gate
confirmed-direct manual,pull,lock,read:H1,job:H1 merge_gate
retry-old manual,pull,lock,read:H0 acceptance
retry-confirmed manual,pull,lock,read:H1,proof:H1,read:H1,job:H1 merge_gate
```

Старый H0 не позволяет с условием запрашивать CI для H1, как с приложением, так и без него. При отсутствии головы и при H0 причина D1-422, публикация проверяемой головы не подтверждена. При H1 недостающее или неверное доказательство PLAN останавливает приёмку до запроса задания. Красный и неопределённый результат оставляют на приёмке, только подходящий зелёный результат на H1 даёт переход. На повторе видимость проверяется заново. Ни один из четырёх предварительных отказов не привёл к запросам CI. Параметры из ТЗ о допустимости отправки, обычном обновлении без переписывания, неизменности проверяемой версии, отказах, отсутствии повторной отправки, области ci и both и сохранении всех прежних гейтов остаются обязательными. Не переносить результат этого D1 на обход проверок или другие маршруты. Смена условий требует проверки применимости, прежние тесты не менять.


## Первый, отклонённый дифф дополнительного D1

Та же база и тот же сбор 12 599 ID с кратностью, сравнение с этой же чистой базой. Пробная версия без ограничения формата вызова внешних проектов дала 12 592 passed, 5 тех же пропусков с теми же причинами и два новых отказа в части 3. Коды 0,0,1,0, исходных отказов нет. Оба новых отказа с TypeError: stand.<locals>.refusal() got an unexpected keyword argument 'before_ci'.

- tests/test_01m8y3amyesvf3jk1ak4kx18kq_ci_appendix_tree.py::test_ac1_ci_mode_accepts_proven_appendix_tree
- tests/test_01m8y3amyesvf3jk1ak4kx18kq_ci_appendix_tree.py::test_ac2_ci_mode_unproven_appendix_tree_keeps_reason

~~~diff
diff --git a/orchestrator/acceptance.py b/orchestrator/acceptance.py
index f6e704a0..111782b0 100644
--- a/orchestrator/acceptance.py
+++ b/orchestrator/acceptance.py
@@ -5442,7 +5442,7 @@ def _worktree_dirt(wt: Path) -> str:
 
 
 def _appendix_ci_refusal(conn, task_id: str, repo: Path, sha: str,
-                         base: str) -> str:
+                         base: str, *, before_ci=None) -> str:
     """Причина не принять итог CI головы `sha` для дерева гейта с
     приложениями PLAN; пусто — CI доказал наложение тех же приложений
     (условия 3а–3з требования 3). Без приложений и не у артели — прежняя
@@ -5469,6 +5469,10 @@ def _appendix_ci_refusal(conn, task_id: str, repo: Path, sha: str,
                                      CI_PUBLISHER_REL):
         return (f"{_APPENDIX_REFUSAL}{CI_PUBLISHER_REL} головы не равен "
                 f"origin/{base} или не прочитан")
+    if before_ci is not None:
+        reason = before_ci(sha)
+        if reason:
+            return reason
     published, why = ci.full_suite_publication(sha, repo=repo)
     if published is None:
         return f"{_APPENDIX_REFUSAL}{why}"
@@ -5570,11 +5574,24 @@ def _ci_job_run(conn, root: Path, task_id: str, branch: str, repo: Path,
         base = entry.get("base") or config.MAIN_BRANCH
         # Дерево гейта с приложениями PLAN принимается по доказательству CI
         # так же, как в режиме `local` (SPEC 01M8Y3AMYESVF3JK1AK4KX18KQ).
+        def publication_refusal(head):
+            if actor != "operator" or profile.project != "artel":
+                return ""
+            if not _freshness_held(entry) and not gitcmd.is_ancestor(
+                    f"refs/remotes/origin/{base}", head, repo=repo):
+                return "D1-422: несвежая голова"
+            remote, error = gitcmd.remote_ref_state(f"refs/heads/{branch}", repo=repo)
+            if error or not remote or remote != head:
+                return "D1-422: публикация проверяемой головы не подтверждена"
+            return ""
+
         sha, reason, bases = _ci_result_conditions(
             root, branch, repo, base,
             freshness_held=_freshness_held(entry),
             appendix_refusal=lambda head: _appendix_ci_refusal(
-                conn, task_id, repo, head, base))
+                conn, task_id, repo, head, base, before_ci=publication_refusal))
+        if not reason:
+            reason = publication_refusal(sha)
     result = None
     if not reason:
         result = ci.job_full_suite(profile.project, sha, job)
~~~

При внешнем проекте и ином акторе сохраняется прежний вызов без before_ci. Вторая проба, приведённая в начале ответа, с этим ограничением прошла и адресно (python3 -m pytest -q -p no:cacheprovider -p timeout -o timeout=120 tests/test_01m8y3amyesvf3jk1ak4kx18kq_ci_appendix_tree.py, 2 passed in 1.09s), и в полном наборе. Не изменять существующие тесты. В обеих пробах не было реальной отправки, состояние origin моделирует результат. Установлена необходимость и совместимость условия перед обоими обращениями к CI, не готовность реализации отправки. Отдельно проверить фактическую отправку, право на неё и число вызовов на изолированном стенде при реализации по ТЗ. Порядок и взаимодействие между разными частями при общем запуске не доказаны. Число динамических подтестов в части 4 отличается на два (2669 на базе, 2667 в обеих пробах), списки собранных тестов и фактически исполненные ID совпадают. На момент передачи HEAD Пульта 533f26e604cbcb618f385f0c410ecb98dd14c4ce. В трёх рабочих модулях acceptance.py, fsm.py, gitcmd.py нет отличий от main 434b4abe. Проверить применимость к рабочему дереву задачи.

## Команды в развёрнутом виде

Для краткости приведена одна форма из каждого partN.cmd с общими переменными. P — абсолютный путь .artel/venv/bin/python3 Пульта. TREE — каталог конкретной одноразовой копии. DIR — каталог списков M снаружи копии. ENV — словарь изолированной среды команды с отдельным временным HOME и без ключей. Для первой пробы DIR в appendix/probe, для второй в appendix/scoped/probe, база общая appendix/base. N последовательно 1–4, M равен base либо probe.

~~~sh
"$P" orchestrator/artel.py suite-lock --reason "D1-422 533f26e6 $M $N/4" -- "$P" -c "import os,sys;os.chdir(sys.argv[1]);os.execve(sys.argv[2],sys.argv[2:],$ENV)" "$TREE" "$P" -m pytest "@$DIR/part$N.txt" -q -n 8 --dist worksteal -p no:cacheprovider -p timeout -p xdist -o timeout=120 "--junitxml=$DIR/part$N.xml"
~~~
