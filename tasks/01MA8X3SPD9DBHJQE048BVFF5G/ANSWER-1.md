---
task: 01MA8X3SPD9DBHJQE048BVFF5G
type: answer
author_role: operator
status: ready
schema_version: 2
---

# ANSWER-1: ответ Оператора

## Ответы

1. Доказательство D1 для задачи `01MA8X3SPD9DBHJQE048BVFF5G` получено до первого платного шага. Отметка об отсутствии опыта в первоначальном ТЗ отражает состояние при регистрации. 20.12.2026 Оператор поручил сессии провести D1, затем начать подготовку SPEC с учётом обеих находок. Рамка $50 не меняется. Согласование SPEC остаётся отдельным решением.

2. Подготовить единую SPEC для согласования, с поправкой к варианту 2А. В поле `budget_usd` оставить ровно 50. Увеличение до $85 не разрешено. Привести калибровку $85 только в пояснении к оценке реализации, отдельно от действующего лимита. Включить обоснование единой задачи и сравнение с последовательным делением, включая стоимость, общие изменения в fsm_advance.py и store.py, возможный промежуточный режим, прогноз размера диффа и риски. Сохранить §§1–5 ТЗ и все 13 критериев. Если подготовка на этих условиях невозможна, вернуть конкретный конфликт Оператору до сдачи SPEC. Разрешение ограничено подготовкой и штатным аудитом до гейта SPEC. Деление, запуск реализации, изменение тестов, зон, полномочий или лимитов не согласованы.

### Исполнитель, версия и метод

Опыт выполнила сессия Оператора в двух независимых изолированных копиях исполняемого пина `2ad8627a7ba9ce31ab957c54721d04a7b965741d` с локальным зеркалом. Git tree пина `76445a263918ed313395615d74ffb8dc433feb82`. Этот же SHA коммита подтверждён перед началом шага аналитика. Исходная ветка задачи `4e0f3b6c2a8e04369a7adcab640df477e942623a` (Git tree `b07c5a6380f3d174d587b360ab1dd682c2b8419c`) отличается от пина. Доказательство относится только к проверенному пину. На ином пине нужна повторная сверка. В main уже опубликованы правила ручного пилота и третьего ревью, коммиты `27d349e2d083a44b9bfdbc84758f92b60c8c938b` и `f9b4e21061705bddb8252dad4348fba0405fefd1`. Сохранить их при изменении обеих инструкций. Внедрение автоматической диагностики матриц выходит за границы задачи.

Проверили учёт принятых вердиктов при advance, содержательные возвраты при reject, проверку разрешения при approve из escalated, выдачу следующего шага в run и auto, остановку до захвата зоны и непосредственно перед созданием процесса. При трёх вердиктах или неопределённой истории с возможным достижением порога без действующего решения следующая доработка или повторное ревью должны быть удержаны. Успешная приёмка продолжается. Наблюдение за старыми задачами без переоткрытия завершённых.

**Обе находки включить в проверяемые условия SPEC.**

- AC-12 вместе с AC-1 и AC-6. Смена последнего учтённого номера не устраняет незакрытый пробел в истории. Пример D08-gap-next — старая задача с последним номером 7 без достоверной предыстории, затем принято одобрение №8, приёмка возвращает код. В первом диффе произошло по одному обращению к захвату зоны и к исполнителю. После исправления оба счётчика нулевые. До подтверждённого восстановления или явного решения по регламенту сохранять сигнал неполноты и блокировать расход, когда достижение порога нельзя исключить. Номер 8 не равен восьми подтверждённым ревью. Противопримеры — полностью известные номера 1 и 7 дают два вердикта. При одном возможном прежнем вердикте плюс одном новом порог ещё невозможен, при двух возможных плюс одном новом уже возможен. Не выдавать верхнюю границу за установленное число.
- AC-7 и AC-13. В D06-auto запуск блокируется до зоны, но общий обработчик отказа в `orchestrator/auto.py` подсказывает `budget` или `kill`. Для пересмотра нужна распознаваемая отдельная причина отказа и корректное следующее действие с текущим основанием. Проверить журнал, итог auto, статус и однократность уведомления. На одной только этой причине не предлагать повышение бюджета или закрытие. Не подавлять настоящие независимые ограничения. Проверить отдельно ручной, автоматический и возобновлённый пути, отсутствие повторного запуска и повторного оповещения.

### Доказательства

Каталог отчёта относительно главной копии пульта — `.artel/reports/d1-review-checkpoint-20261220-01MA8X3SPD9DBHJQE048BVFF5G/`. В нём `RESULT.md`, `probe.patch`, `pairs.sh`, `routes.py`, `base.routes.jsonl`, `probe.routes.jsonl`, `comparison.md`, `part.sh`, `record.py`, `ids.py`, `all.ids.json`, `verified.json`, `1.log` … `4.log`, XML и ID каждой части. SHA-256 диффа `f82ae7cbd0449fdb4c2fbba16d4965db6394a167ee74707591a792091030490b`, `verified.json` — `cd265394a3ec0bafb2dc03557b6cd193e35e4579dc179b4aee32767ba245dc06`, описи `SHA256SUMS` — `6fcb8ea9988b0a5bd60a0cb4f6ae79dee788f6ba59c16297fd1dbc850762a3cd`. Повторно сверены все 80 файлов. Временные копии удалены.

Команды в каталоге отчёта — `zsh pairs.sh`, `python -B compare.py`, `zsh part.sh collect`, последовательно `zsh part.sh 1`, `zsh part.sh 2`, `zsh part.sh 3`, `zsh part.sh 4`. Для каждой части `python -B junit.py K` и `python -B ids.py K`. Python 3.13.12 из `.artel/venv`, pytest 9.1.1. Деление штатным `python -B scripts/ci_suite_parts.py select --part K --parts 4 --out FILE`. Каждый запуск под `artel.py suite-lock --reason ... --limit 900 --` с `nice -n 10` и `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1`. Вызов pytest через регистратор ID с аргументами `@FILE -n 6 --dist worksteal --junitxml=XML -p no:cacheprovider -p timeout -p xdist -o timeout=120 -q -ra --tb=short`. В полном сборе вместо списка части и xdist выполнено `tests/ --collect-only`.

Первый единый запуск на первом диффе остановлен на 90 % по пределу 900 секунд, код 124. Его результаты исключены. На итоговом диффе заново собраны все 13 000 ID. Четыре части завершены с кодом 0. Проверено точное совпадение ID с кратностью, отсутствующих и лишних нет. В сумме 12 995 прошли, 5 пропущены, 0 ошибок, 0 падений. 9 452 успешных подтеста учтены отдельно. Разбиение не доказывает порядок и межтестовые взаимодействия единого запуска.

| Часть | Все ID | Прошли | Пропущены | Время, с |
|---|---:|---:|---:|---:|
| 1 | 2666 | 2664 | 2 | 243,307 |
| 2 | 3406 | 3406 | 0 | 382,646 |
| 3 | 3510 | 3508 | 2 | 349,540 |
| 4 | 3418 | 3417 | 1 | 263,902 |

Перечень ID падений пустой — `[]`. Сопоставлять падения на чистой базе не потребовалось. Пары сценариев выполнены и на чистой базе, и с условием. Пропуски не подтверждают соответствующие свойства.

- `tests/test_01m3yqb4kmady0bet5n8279n6b_start_precision.py::PinUpdateStartPrecisionTest::test_ac1_cycle_started_after_shift_is_not_named_with_proc` — точный источник /proc есть только на Linux.
- `tests/test_01m3yqb4kmady0bet5n8279n6b_start_precision.py::DoctorStartPrecisionTest::test_ac1_doctor_does_not_name_cycle_started_after_pin_with_proc` — точный источник /proc есть только на Linux.
- `tests/test_01m6ezxvfgxc6wbda9qjesazrw_hosting_registry.py::test_ac15_full_suite_check_without_ci_module[ci]` — в реестре forge нет хостинга без job_test_report.
- `tests/test_01m6ezxvfgxc6wbda9qjesazrw_hosting_registry.py::test_ac15_full_suite_check_without_ci_module[both]` — в реестре forge нет хостинга без job_test_report.
- `tests/test_01m6paj61d4pyap79adrpa6mwv_compose_docker.py::test_ac17_real_docker_compose_run` — настоящий Docker недоступен: Docker не отвечает, образа нет в локальном кэше или выставлена CI.

### Матрица неослабления

| Прежнее свойство | Сохранение и способ проверки | Вывод |
|---|---|---|
| Допуск до порога, завершение после третьего одобрения | D01, D02, D05-under и D08-new на обеих версиях | Да в испытанных маршрутах |
| Прежние лимиты и эскалации с вопросом | D03-limit, D04-limit, D04-escalate | Сохраняются, причину пересмотра показывать вместе с прежней |
| Безопасность зон и выдачи шага | D03, D05, D06 и D07, включая остановку до зоны и до вызова исполнителя | На пробной правке удержание срабатывает. Проверить транзакции и полномочия отдельно в настоящей реализации |
| Поведение старых задач | D08-gap-next и два пограничных контроля | Сохранять неопределённость по AC-12 |
| Тесты, бюджет, права и лимиты | Только пробный дифф в четырёх файлах вне рабочей копии, 13 000 ID совпали | Ослабления и расширения прав не требуются |

30 из 30 парных случаев соответствуют ожиданиям по выдаче шага после уточнения пробного условия. Внешние гейты, чтение документов, валидность разрешения, захват зоны и граница процесса моделировались. В D05 и D07 проверялось поведение при заданном состоянии разрешения. Сама валидация решения, миграция, защита от гонок, полномочия и текст подсказки auto ещё требуют штатной реализации и всех 13 AC. Временные метки разрешения в стенде не являются доверенным каналом для продукта. Пробный дифф служит доказательством D1, его реализация не предписана.


### Детализация проверки D1

Границы доказательства для входа V из QUESTIONS. Последовательные маршруты D07 ниже проверяют повтор и новый возврат. Две сессии с одновременным запросом, ровно одно списание и действительность разрешения при гонке этим опытом не доказаны. Их обязательно проверить при реализации. Для входа IV сохранение прежнего отказа до учёта и отбрасывание устаревшего документа проверять штатными тестами. Для входа III проверялось отсутствие обращения за выдачей шага на подменённой границе. Это не доказательство реального биллинга.

| Проба | Чистая база | С условием | Ожидание |
|---|---|---|---|
| D01 | допуск | допуск | Да |
| D02 | done | done | Да |
| D03-acceptance | допуск | отказ до зоны | Да |
| D03-verifying | допуск | отказ до зоны | Да |
| D03-merge_gate | допуск | отказ до зоны | Да |
| D03-limit | escalated | escalated | Да |
| D04-change | допуск | отказ до зоны | Да |
| D04-limit | prior escalation retained → None | prior escalation retained → None | Да |
| D04-escalate | prior escalation retained → 0 | prior escalation retained → 0 | Да |
| D05-none | in_dev | отказ на approve | Да |
| D05-under | in_dev | in_dev | Да |
| D05-current | in_dev | in_dev | Да |
| D05-foreign | in_dev | отказ на approve | Да |
| D05-stale | in_dev | отказ на approve | Да |
| D06-run | допуск | отказ до зоны | Да |
| D06-auto | допуск | остановка auto | Да |
| D06-reviewer | допуск | отказ до зоны | Да |
| D06-spawn | дошёл до запуска | отказ перед запуском | Да |
| D06-spawn-under | дошёл до запуска | дошёл до запуска | Да |
| D06-auto-under | допуск | допуск | Да |
| D07-retry | допуск → допуск | допуск → допуск | Да |
| D07-review | допуск → допуск | допуск → допуск | Да |
| D07-regression | допуск → допуск | допуск → отказ до зоны | Да |
| D07-next | допуск → допуск | допуск → отказ до зоны | Да |
| D08-gap | допуск | отказ до зоны | Да |
| D08-new | допуск | допуск | Да |
| D08-neighbor | допуск | допуск | Да |
| D08-gap-next | допуск | отказ до зоны | Да |
| D08-low | допуск | допуск | Да |
| D08-cross | допуск | отказ до зоны | Да |

Доступ к платному исполнителю и сети закрыт. Допуск означает достижение подменённой границы. В пробах D07 показаны два последовательных решения. D04-escalate сохраняет исходный номер ответа на эскалацию.

Вызов под замком из part.sh и регистратор ID приводятся для воспроизводимости. Это данные завершённого опыта. Повторный запуск аналитиком не требуется.

```sh
"$py" orchestrator/artel.py suite-lock --reason "D1 $gate CI $part $pin" --limit 900 -- /bin/sh -c 'cd "$1" && export PATH="$2/.artel/venv/bin:$PATH" PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 && exec nice -n 10 "$2/.artel/venv/bin/python" "$3/record.py" "$4"' d1 "$sand/probe" "$root" "$d" "$part" > "$d/$part.log" 2>&1
```

```python
"""A local recorder for the actual nodeids. No selection or result modification."""
from pathlib import Path
import json,sys
src=Path.cwd()
sys.path.insert(0,str(src))
import pytest
folder=Path(__file__).parent
part=sys.argv[1]
class Recorder:
    def __init__(self): self.done=[]
    def pytest_collection_finish(self,session):
        if part=='collect':
            (folder/'all.ids.json').write_text(json.dumps([item.nodeid for item in session.items],ensure_ascii=False))
    def pytest_runtest_logreport(self,report):
        if report.when=="teardown":
            self.done.append(report.nodeid)
    def pytest_sessionfinish(self,session,exitstatus):
        if part!='collect':
            (folder/(part+'.ids.json')).write_text(json.dumps(self.done,ensure_ascii=False))
extra=['-p','no:cacheprovider','-p','timeout','-p','xdist','-o','timeout=120','-q','-ra','--tb=short']
if part=="collect":
    args=['tests/','--collect-only']
else:
    args=['@'+str(folder/(part+'.txt')),'-n','6','--dist','worksteal','--junitxml='+str(folder/(part+'.xml'))]
sys.exit(pytest.main(args+extra,plugins=[Recorder()]))

```

### Точный пробный дифф D1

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
index 8fe60a202..c15a15014 100644
--- a/orchestrator/store.py
+++ b/orchestrator/store.py
@@ -1436,6 +1436,37 @@ def set_state(conn, task_id: str, state: str, actor: str, *,
                                f"переход в {state} без паспорта и фиксации")
     _close_attention_alert(conn, task_id)
     _record_review_verdict(conn, task_id, expected_state, state)
+    if state in ("in_dev", "review") and d1_review_stop(conn, task_id, state):
+        journal(conn, task_id, "fsm", "D1 hold", expected_state)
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
```
