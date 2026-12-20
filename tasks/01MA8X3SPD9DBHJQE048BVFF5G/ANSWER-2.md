---
task: 01MA8X3SPD9DBHJQE048BVFF5G
type: answer
author_role: operator
status: ready
schema_version: 2
---

# ANSWER-2: ответ Оператора

## Ответы

## Решение по защищённому сценарию

Оператор 20.12.2026 выбрал вариант А в ответ на QUESTIONS (документы 0fdb1581165624ad91151aba588b130045867c78). Явно разрешены дополнительный D1 этой сессии, адаптация только сценария `tests/test_invariants.py::CountersNeverResetTest::test_no_transition_of_the_full_cycle_resets_a_counter` приложением к PLAN без ослабления проверок, подготовка единой SPEC и штатный аудит до согласования SPEC. Действующее поле `budget_usd` оставить ровно 50. Условия ANSWER-1, в том числе обе прежние находки, сохраняются. Сам гейт SPEC не пройден.

Это узкое уточнение §6 ТЗ. Прямой записи в защищённый файл в ветке задачи, расширения зон или исключения для тестовых сред нет. Разработчик после согласования SPEC представляет дифф только в приложении PLAN вместе с проверками свойства в самом приложении. Применение проходит штатным порядком для защищённых файлов. Описать ожидаемое падение без приложения и требовать проверку совмещённого дерева. Не изменять остальной состав защищённого файла. Не снимать, не заменять и не ослаблять ни одно действующее утверждение.

## Дополнительный D1

Исполнитель — уполномоченная сессия Оператора. Две изолированные копии с локальным зеркалом пина `2ad8627a7ba9ce31ab957c54721d04a7b965741d` (Git tree `76445a263918ed313395615d74ffb8dc433feb82`). На базе git diff пуст. Во второй копии применён только приложенный пробный дифф пульта. Оба дерева содержат исходные неизменённые тесты. На ветке задачи `4e0f3b6c2a8e04369a7adcab640df477e942623a` тот же метод начинается на шесть строк позже, в setUp есть дополнительная регистрация задачи. Её требуется сохранить. Пин и ветка различны. При смене пина сверить доказательство заново.

В пробе при содержательном возврате после порога автомат действительно переходит в escalated. В испытанной SQLite запись D1 hold и CAS перехода фиксируются совместно. Предыдущая причина при уже действующем лимите видна в журнале. Это проверка влияния смены состояния, без реализации интерфейса решения. Сама по себе она не доказывает безопасность всех транзакций, миграции, восстановления и гонок.

**Различающий тест.** На чистой базе 1 passed. На пробе 1 failed, строка 1743 на пине, 1749 на ветке. После №1 changes_requested, №2 escalate с ответом, №3 approved и отказа приёмки сохраняется escalated. Два advance без решения не проводят к №4. Утверждение о достижении acceptance остаётся обязательным после надлежащего решения.

**Контроль маршрутов.** Проверена 31 пара на базе и пробе. Для D09 обе попытки продолжить без решения оставили escalated, без захвата, вызова и списания. Введённое стендом разрешение открыло один цикл. После следующего возврата старое решение непригодно. D01 и D02 сохраняют допороговый путь и успешное завершение. D08-gap-next сохраняет неполноту после №8. В D06-auto остановка есть, но при вызове с ранее выбранным шагом сообщение остаётся неверным — старое состояние и совет budget или kill. Обязательны актуальная причина и ожидаемое действие по AC-7, 13. Матрица D01–D09 проверяет маршрутизацию. Моделировались внешние гейты, разрешения, SHA, документы, захват зоны, граница процесса и сеть.

**Независимый от набора контроль последовательности в witness.py.** Использована исходная песочница CountersNeverResetTest. Это отдельная диагностическая последовательность с подстановкой входных данных, она не входит в 13 000 исходных тестов. При одном маркере разрешения на разработку проверка на входе в review снова остановила задачу. При моделировании перехода того же разрешения от законченной доработки к ревью №4 последовательность прошла без изменения диффа. Обе трассы сохранены. В SPEC явно связать стадии одной попытки. В реальной адаптации пройти штатный протокол решения и завершение этапов. Не копировать в приложение макеты разрешений из диагностики, не подменять проверку полномочий, не записывать разрешение напрямую в БД.

## Требования к сохранению свойств

- Все четыре сравнения монотонности review_iters, accept_rejects, reviewed_iter и spent_usd сохраняются на прежних и добавленных шагах. Итог счётчиков строго (1, 1, 4). Подтвердить отсутствие списаний при отказе и сохранить регистрацию задачи, ответ после №2, все переходы через verifying и обе приёмки.
- Первый отказ приёмки открывает пересмотр. Второй сохраняет вместе с ним исчерпанный лимит и не увеличивает accept_rejects второй раз. Обычные approve и advance не должны продолжать маршрут. После каждого из двух отказов требуется собственный полноценный актуальный ответ и явное одноразовое решение с разными идентификаторами пересмотра. Включить проверки в AC-3 и AC-7–11, сохранив все 13 AC.
- Сохранить изменение бюджета до 42 только внутри фиктивного сценария. Проверить состояние до старта, фактический вызов подменённого исполнителя все AGENT_ATTEMPTS раз (в опыте три), отдельную техническую эскалацию и возврат. Одного состояния escalated недостаточно, поскольку step перехватывает SystemExit.
- Конфликт и сохранение свойств независимо перепроверены чтением. Положительный результат дополнительной модели не заменяет проверку конкретного приложения PLAN. Мандат на ослабление не выдавался. Другие изменения защищённых файлов не согласованы.

## Полный набор с реальной эскалацией в пробе

Все четыре части завершены. Полное совпадение по ID с учётом кратности — 13 000 из 13 000, отсутствующих и лишних нет. Пройдено 12994, пропущено 5, падений 1, ошибок 0. Успешных подтестов отдельно 9450. Раздельное исполнение не подтверждает взаимодействия и порядок единого прогона.

| Часть | Тестов | Прошло | Пропущено | Падения | Секунд | Код выхода |
|---|---:|---:|---:|---:|---:|---:|
| 1 | 2666 | 2664 | 2 | 0 | 263.293 | 0 |
| 2 | 3406 | 3405 | 0 | 1 | 384.477 | 1 |
| 3 | 3510 | 3508 | 2 | 0 | 345.277 | 0 |
| 4 | 3418 | 3417 | 1 | 0 | 264.204 | 0 |

Исчерпывающий список ID падений — `["tests/test_invariants.py::CountersNeverResetTest::test_no_transition_of_the_full_cycle_resets_a_counter"]`. Контроль на чистой базе проведён для каждого упавшего ID. На обеих версиях выполнены также все парные пробы. Повтор всего набора на чистой базе не выполнялся.

Пропущенные проверки не подтверждают соответствующие свойства.

- `tests/test_01m3yqb4kmady0bet5n8279n6b_start_precision.py::PinUpdateStartPrecisionTest::test_ac1_cycle_started_after_shift_is_not_named_with_proc` — точный источник /proc есть только на Linux.
- `tests/test_01m3yqb4kmady0bet5n8279n6b_start_precision.py::DoctorStartPrecisionTest::test_ac1_doctor_does_not_name_cycle_started_after_pin_with_proc` — точный источник /proc есть только на Linux.
- `tests/test_01m6ezxvfgxc6wbda9qjesazrw_hosting_registry.py::test_ac15_full_suite_check_without_ci_module[ci]` — в реестре forge нет хостинга без job_test_report.
- `tests/test_01m6ezxvfgxc6wbda9qjesazrw_hosting_registry.py::test_ac15_full_suite_check_without_ci_module[both]` — в реестре forge нет хостинга без job_test_report.
- `tests/test_01m6paj61d4pyap79adrpa6mwv_compose_docker.py::test_ac17_real_docker_compose_run` — настоящий Docker недоступен: Docker не отвечает, образа нет в локальном кэше или выставлена CI.

## Воспроизведение и границы

Отчёт сохранён в `.artel/reports/d1-escalation-20261220-01MA8X3SPD9DBHJQE048BVFF5G/`. SHA-256 файлов `probe.patch` — `e9f35342dec477ff64db4b4406c85147887d2054e48193a082f49ab5e713a5f7`, `verified.json` — `ed9a1569ec915dcffe6b138ed27962d8d915cb39784aeb00d726375ba48bdf42`. Python 3.13.12 из .artel/venv, pytest 9.1.1. Вызовы из каталога отчёта в подготовленных копиях приведены ниже. Запуски набора шли последовательно под suite-lock с пределом 900 секунд, nice 10, тестовые плагины включены явно. Отдельные модели не вызывают платных ролей. Логи, XML и полные списки фактических ID сохранены.

```sh
zsh check.sh base counter-base tests/test_invariants.py::CountersNeverResetTest::test_no_transition_of_the_full_cycle_resets_a_counter
zsh check.sh probe counter-probe tests/test_invariants.py::CountersNeverResetTest::test_no_transition_of_the_full_cycle_resets_a_counter
zsh pairs.sh
python -B compare.py
zsh part.sh collect
# K последовательно от 1 до 4, включая учёт ожидаемого rc=1 второй части
zsh part.sh "$K"
python -B junit.py "$K"
python -B ids.py "$K"
# Для witness.py между первой и второй частями, из корня проекта
"$py" orchestrator/artel.py suite-lock --reason "D1 escalation $gate witness" --limit 900 -- /bin/sh -c 'cd "$1" && exec nice -n 10 "$2" -B "$3/witness.py"' witness "$sand/probe" "$py" "$d"
```

Состав каждой части создавался в копии probe командой `python -B scripts/ci_suite_parts.py select --part K --parts 4 --out FILE`. Регистратор record.py передавал pytest параметры `@FILE -n 6 --dist worksteal --junitxml=XML -p no:cacheprovider -p timeout -p xdist -o timeout=120 -q -ra --tb=short` при PYTEST_DISABLE_PLUGIN_AUTOLOAD=1. Полный сбор — `tests/ --collect-only` вместо перечня, распараллеливания и XML. Фактические ID сняты на teardown. Точная команда обёртки каждой части из part.sh

```sh
"$py" orchestrator/artel.py suite-lock --reason "D1 $gate CI $part $pin" --limit 900 -- /bin/sh -c 'cd "$1" && export PATH="$2/.artel/venv/bin:$PATH" PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 && exec nice -n 10 "$2/.artel/venv/bin/python" "$3/record.py" "$4"' d1 "$sand/probe" "$root" "$d" "$part" > "$d/$part.log" 2>&1
```

## Точный пробный дифф D1

Данные диагностики. Реализация по этому диффу не предписана.

```diff
diff --git a/orchestrator/fsm.py b/orchestrator/fsm.py
index 901a61eb4..26c078a69 100644
--- a/orchestrator/fsm.py
+++ b/orchestrator/fsm.py
@@ -2007,6 +2007,8 @@ def _approve_escalated(conn, task_id: str, t, state: str, sid: str,
     # вердикту ревьювера и по исчерпанным лимитам его не пишут и, как
     # раньше, уходят в in_dev: там работа и продолжается.
     back = t["escalated_from"] or "in_dev"
+    if store.d1_review_stop(conn, task_id, back):
+        sys.exit("D1 review checkpoint: approve")
     # Эскалация «чужой коммит» (SPEC 01M6AB4VE2R0Q2V5D4MMJGNGH7, требование
     # 5; ANSWER-1 п. 6): голова ветки на сервере на момент этого `approve`
     # становится принятой.
diff --git a/orchestrator/fsm_advance.py b/orchestrator/fsm_advance.py
index 4afc58455..244fb17ea 100644
--- a/orchestrator/fsm_advance.py
+++ b/orchestrator/fsm_advance.py
@@ -451,6 +451,8 @@ def review(conn, task_id: str, t, tdir, target: str, state: str) -> bool:
 
     iteration = artifacts.fresh_verdict_iteration(meta, t["reviewed_iter"])
     store.update_task(conn, task_id, reviewed_iter=iteration)
+    store.journal(conn, task_id, "fsm", "D1 verdict",
+                  f"{t['reviewed_iter'] or 0}:{iteration}")
 
     if status == "approved":
         return _review_approved(conn, task_id, t, tdir, target, state,
diff --git a/orchestrator/runner.py b/orchestrator/runner.py
index 90f92ed62..f333de7da 100644
--- a/orchestrator/runner.py
+++ b/orchestrator/runner.py
@@ -393,6 +393,8 @@ def _cmd_run(conn, task_id: str) -> bool | None:
     # вызовом (не унаследован от уже идущей занятости этой же задачи в
     # текущем пребывании) — используется ниже, чтобы решить, снимать ли
     # его (требование 2, AC-2/AC-3).
+    if store.d1_review_stop(conn, task_id, role):
+        sys.exit("D1 review checkpoint: preclaim")
     claim_pending = False
     if role == "developer":
         zone_refusal, claim_pending = zone_lock.claim(conn, task_id, t)
@@ -2017,6 +2019,8 @@ def _spawn_and_wait(conn, task_id: str, role: str, log_path: Path,
         # вызов попытки без него запускает агента как прежде.
         limit_kwargs = ({"nproc_limit": nproc_limit}
                         if nproc_limit is not None else {})
+        if store.d1_review_stop(conn, task_id, role):
+            sys.exit("D1 review checkpoint: spawn")
         try:
             proc = spawn_agent(
                 # Промпт — файлом на стандартном входе, им и отдаётся
diff --git a/orchestrator/store.py b/orchestrator/store.py
index 8fe60a202..de54209ab 100644
--- a/orchestrator/store.py
+++ b/orchestrator/store.py
@@ -1421,6 +1421,12 @@ def set_state(conn, task_id: str, state: str, actor: str, *,
     if drift is not None and drift.moved and state not in ("escalated", "killed"):
         _escalate_on_moved_ref(conn, task_id, state, actor, expected_state,
                                drift)
+    proposed = state
+    if (state in ("in_dev", "review", "escalated") and
+            expected_state in ("acceptance", "review", "merge_gate", "verifying") and
+            d1_review_stop(conn, task_id, "in_dev" if state == "escalated" else state)):
+        state = "escalated"
+        detail = f"D1 checkpoint [{expected_state} -> {proposed}] {detail}"
     _cas_state(conn, task_id, state, actor, expected_state, detail)
     if drift is None:
         if not docs_unsynced:
@@ -1435,7 +1441,36 @@ def set_state(conn, task_id: str, state: str, actor: str, *,
         fixation.journal_drift(conn, task_id, drift, actor,
                                f"переход в {state} без паспорта и фиксации")
     _close_attention_alert(conn, task_id)
-    _record_review_verdict(conn, task_id, expected_state, state)
+    _record_review_verdict(conn, task_id, expected_state, proposed)
+
+
+def d1_review_stop(conn, task_id, step):
+    # Experiment only. The permit input is provided by the isolated fixture.
+    if step not in ("in_dev", "review", "developer", "reviewer"):
+        return False
+    rows = conn.execute(
+        "SELECT action, detail FROM steps WHERE task_id=? AND action IN "
+        "('D1 verdict', 'D1 permit', 'D1 used') ORDER BY id", (task_id,)).fetchall()
+    accepted = set()
+    missing_bound = 0
+    permit = None
+    for action, detail in rows:
+        if action == "D1 verdict":
+            previous, current = map(int, detail.split(":"))
+            if previous and previous not in accepted:
+                missing_bound = max(missing_bound, previous)
+            accepted.add(current)
+            permit = None
+        elif action == "D1 permit":
+            permit = detail
+        elif action == "D1 used":
+            permit = "reviewer" if detail == "developer" else None
+    last = get_task(conn, task_id)["reviewed_iter"] or 0
+    if last not in accepted:
+        missing_bound = max(missing_bound, last)
+    possible = missing_bound + sum(i > missing_bound for i in accepted)
+    role = {"in_dev": "developer", "review": "reviewer"}.get(step, step)
+    return possible >= 3 and role != permit
 
 
 class DocsRefIncident(SystemExit):
@@ -1451,6 +1486,9 @@ def _cas_state(conn, task_id: str, state: str, actor: str,
     cur = conn.execute(
         "UPDATE tasks SET state=?, updated_at=? WHERE id=? AND state=?",
         (state, stamp, task_id, expected_state))
+    if cur.rowcount and state == "escalated" and detail.startswith("D1 checkpoint ["):
+        # journal commits the pending CAS and the hold together in the sandbox.
+        journal(conn, task_id, "fsm", "D1 hold", detail)
     conn.commit()
     if cur.rowcount == 0:
         actual = get_task(conn, task_id)["state"]
```
