---
task: 01M91HJWSKEQRK9F21A8Q7N3ZY
type: spec_audit
author_role: spec_auditor
status: ready
verdict: concerns
signals: в) пути-признаки (тесты): tests/, tests/fixtures.py, tests/test_01m3sx69e8p64d77j1xthmhe40_observation.py, tests/test_01m3xtf1cebxt4j7p0ekg5j342_plan_escalation_marker.py, tests/test_01m3xtf5506gf43hd51ece230t_role_refusal.py, tests/test_01m443hv9sjyvyqthjsq87qv68_merge_gate_applied.py, tests/test_01m44enw1b73z80pr73hp1c9cg_answer_args_no_answer.py, tests/test_01m44ep0d47f498tee08mngbyt_merge_gate_merge_after.py, tests/test_01m45fk56dwmnbrka1vwm12h19_merge_gate.py, tests/test_01m46c776szemypbqgpnjn1txy_appendix_gates.py, tests/test_01m46d5t8sz9d6s34tzfx8s46v_full_suite_lock.py, tests/test_01m484rnv3qbdy3b0m16j916zp_external_flow.py, tests/test_01m48wre8bhfdy011q0hqgq91b_full_suite_limit_runs.py, tests/test_01m4jd3srn66sd6bm63xaghb11_merge_gate_in_base.py, tests/test_01m4jmmh70nwjg72g422bfy1kc_postmerge_map_interpreter.py, tests/test_01m4kaymw2yrfb7g0442wfvsha_answer_in_dev_gate.py, tests/test_01m4mqagrwmwr0gfdm9086p3td_spec_audit_flow.py, tests/test_01m52eehsrd93wmphwb5vjyrkd_profile_callers.py, tests/test_01m5t19041xe2kb6a52f0at0nf_wrapper_gates.py, tests/test_01m5wcxbm7wcmrwcbwnchmar3t_gitlab_forge.py, tests/test_01m5wdb7jy0vjghvkcaba2qc5t_rewrite_flow.py, tests/test_01m5xz9z68xe2ekpdhycak25kf_mr_delivery.py, tests/test_01m6ab4ve2r0q2v5d4mmjgngh7_mr_sync.py, tests/test_01m6f3dkm3kb2jymd0j50yrbpe_verify_flow.py, tests/test_01m6hvpmyy2q56jz64kd28ftwk_epic_restart.py, tests/test_01m6m1799ycy5hxmhhd71shjet_github_mr_gate.py, tests/test_01m6n7cykdamakenx60cbk7vqx_people_flow.py, tests/test_01m6trm2ekzjv2fxp6c5yne9fc_main_ci_wait.py, tests/test_01m8rja4kvbfvn2kktyk71zbm3_merge_route.py, tests/test_01m8sy8bhp1ze2mdbvdpczab82_merge_gate.py, tests/test_analyst_role.py, tests/test_auto_cycle.py, tests/test_auto_escalated_return_rework_gate.py, tests/test_canary.py, tests/test_fsm_merge_gate_remote_branch_cleanup.py, tests/test_git_fixation.py, tests/test_main_ci_line.py, tests/test_merge_ci.py, tests/test_merge_outcome_module.py, tests/test_pull_conflict_marker_states.py, tests/test_stall_alerts.py; в) пути-признаки (гейты): orchestrator/fsm_merge_gate.py; г) budget_usd 55 ≥ 45; д) ТЗ ссылается на ADR: ADR-0003, ADR-0007, ADR-0031, ADR-0033.
spec_sha: fe069b9b25eb7e0e43329b62f01090d1768da40a
schema_version: 5
---

# SPEC-AUDIT: окончательный цвет CI main после слияния — таблица наблюдения, доведение в `auto` и надзоре эпика, алерт `merge.main_ci`

Проверена редакция SPEC с sha `fe069b9b` (`git hash-object` совпал с
миссией). Решения Оператора на гейте SPEC №1 (п. 1–5) учтены: отклонения,
которые они снимают (В1–В5, А1, А2 прошлого круга), заново не поднимаются.

## ТЗ и SPEC
- Требования 1–10 ТЗ перенесены в SPEC полностью. Изменения против буквы ТЗ
  опираются на решения Оператора:
  - строка E AC-3 — решение 5 (А1, п. 1);
  - «любое исключение» = `Exception` — решение 5 (А1, п. 2);
  - `warning` при переходной занятости базы — решение 5 (А1, п. 3);
  - 38 файлов AC-6 вместо 36 — решение 5 (А1, п. 4);
  - сверка в начале опроса надзора, а не «перед `_epic_sleep`» (ТЗ, требование 9) — решение 2;
  - AC-5 с двумя вызовами в надзоре вместо одного (ТЗ, AC-5) — решение 2;
  - повтор sha без новой записи журнала (требование 2) — решение 5 (А2).
- В ТЗ (требование 10) есть оценка «не больше порядка 25 чтений линии на
  слияние». В SPEC (требование 10) этой фразы нет, но граница следует из
  констант требования 3. Это не потеря.
- В SPEC нет раздела «## Зелёный с рождения». В ТЗ там «Нет», и пустой
  перечень совпадает с отсутствием раздела
  (`orchestrator/advance_gates/tests_writing.py:1039-1052`). Последствие для
  разовых критериев — отклонение О5 ниже.
- Новых требований, которых нет ни в ТЗ, ни в решениях Оператора, в SPEC
  нет. Добавленные уточнения не выходят за ТЗ:
  - `KeyboardInterrupt` уходит наружу;
  - поля `MainLineStatus`;
  - вызов `record_merge` при пустой голове (ТЗ, требование 6).

## Факты против кода
Проверено в рабочем каталоге (ветка задачи, `bb55033f2`).

**Адреса.** Все подтвердились:
- `orchestrator/fsm_merge_gate.py`: `:64` `MAIN_CI_AFTER_MERGE_ACTION`; `:761` `_await_main_ci`; `:773` одно чтение `main_line_status(head, repo=ctx.path) if head else None`; `:775` текст «голова main после мержа не определена»; `:1661` `final_sha`; `:1669` вызов.
- `orchestrator/auto.py`: `:1096` `_auto_cycle`; `:1138` `while`; `:1156` ветвь `verifying`; `:1198` финальная остановка; `:1753` `_supervise`; `:1764` проверка `_epic_stop_requested`; `:1786` `_epic_sleep`.
- Глобальные переменные модуля `auto`: `_stop_requested` (`:28`) и `_epic_stop_requested` (`:1271`). Значит, подмена `monkeypatch` в AC-5 исполнима.
- `orchestrator/schema.py`:
  - литерал `VERIFY_MARKS_DDL` (`:187`) стоит в середине `SCHEMA` (`:235`) и в `migrate` (`:596`);
  - литерал `SUITE_COSTS_DDL` (`:201`) стоит в `SCHEMA` (`:269`) и в `migrate` (`:597`).
- `orchestrator/store.py`: `:37` `now`; `:180` `claim_observation`; `:577` `insert_task`; `:616` `begin_immediate`; `:1662` `journal` (сам делает `commit`).
- `orchestrator/ci.py`: `:30` `GREEN`; `:1677-1680` `MAIN_*`; `:1694` `MainLineStatus` (шесть полей); `:1850` `main_line_status` (`repo=None` — клон артели).
- `orchestrator/alerts.py`: `:93` `raise_alert`; `:105` дедупликация по точному тексту среди неподтверждённых; `:290` `ack`.
- `orchestrator/config.py`: `:68` `DEFAULT_TARGET`; `:258` `ACCEPTANCE_TIMEOUT_SEC = 300`.

**Перечень AC-6.** Правило SPEC (слово `approve` и при этом
`main_line_status` либо `cmd_auto|_auto_cycle|_supervise`) воспроизведено
скриптом. Дало 23 + 16 файлов, в объединении 38. Список совпал с SPEC
построчно. Ещё три файла содержат подстроку `approve`, но не слово целиком:
`test_workspace.py`, `test_artifact_escalation_marker.py`,
`test_fsm_review_rework_sha_gate.py`. Ни один из них не сливает задачу.

**Подменённые часы.** Среди 16 файлов «approve + auto» часы подменяют только
`verify_flow` и `mr_sync` (класс `Clock`). У `test_git_fixation.py` нашлось
только слово `freeze`, часов там нет. Это совпадает с фактом 10 ТЗ.

**Опыт AC-7.** Python 3.13.12, временный каталог:
- после DROP `verify_marks` и `migrate` перечень `sqlite_master`, упорядоченный по `type, name`, у свежей и догнанной базы одинаков (36 строк);
- в порядке `rowid` перечни различаются;
- `schema.migrate` на соединении без `row_factory = sqlite3.Row` падает с `TypeError` в `table_columns` (`schema.py:294`). Тесту нужно соединение вида `store.db()`. Это ловушка для автора теста, а не ошибка SPEC.

**Опыт (г) AC-3.** После `conn.execute("BEGIN")` значение
`conn.in_transaction` истинно. `BEGIN IMMEDIATE` без `commit` даёт
`OperationalError: cannot start a transaction within a transaction`, а после
`commit` проходит. Мутацию «нет commit» критерий различает.

**Ход AC-3 пересчитан по условиям `merge_ci_due`.** Каждый шаг (а)–(г)
выбирает ровно те строки, которые называет SPEC:
- в 10:06:30 «другой процесс» берёт `a…`;
- в 10:08:00 читаются `a…` и `b…`;
- в 10:11:00 читается `a…`; `b…` уже с исходом;
- в 10:30:00 `late` (счётчик 1), в 10:31:30 `timeout`;
- в (г) `merge_ci_due` берёт ровно `f…`, потому что `e…` прочитана в 10:55:00 > 10:54:00.

**Существующие вызовы `_await_main_ci` напрямую.** Это
`tests/test_main_ci_line.py:320` и
`tests/test_01m5rwnjezt6ya2vp7jk6f3rxs_one_push_per_command.py:733`. Оба
отбирают записи по точному `action` либо вовсе не читают журнал, поэтому
новая запись `PENDING_ACTION` их не задевает. Отбор
`tests/test_01m3sf7dpfgez7vyeggxgtx49e_main_ci.py:803` идёт по началу
`"CI main после мержа |"`, и новые действия «CI main после мержа: …» в него
не попадают.

## Проверяемость критериев

| Критерий | Проверяем | Ловимая мутация |
|---|---|---|
| AC-1 | да | Строгое сравнение с пределом (1799/1800). `late_reads >= LATE_READS` без `+1` (вход 1800, 1). Неизвестный цвет принят зелёным или красным (`UNKNOWN`, 10, 5 и 4000, 0). Красный ждёт предела. Смена констант. До кода: `hasattr` — провал проверки. |
| AC-2 | частично | 8 знаков sha вместо полного, «красный» в зелёной детали, исключение чтения уходит наружу, `except BaseException`. **Не ловит:** «предел в тексте не из константы» — заявлено ложно (О3); передачу неверного sha в `main_line_status` внутри `read_colour` (О4). |
| AC-3 | да | Все мутации из перечня SPEC: `<` вместо `<=` у обеих границ, частота в переменной процесса, гонка D, повтор исхода, повтор `record_merge`, сбой базы, `KeyboardInterrupt`, commit перед `BEGIN IMMEDIATE` во всех четырёх функциях. Отсутствие фильтра по `outcome` ловится в 10:11:00 (`b…` попал бы в выборку). Непостоянная `late_reads` ловится в 10:31:30. **Не ловит:** состав колонок своей вставки в `steps` (О6); откат при сбое внутри транзакции (О7); порядок перечня из двух и более исходов. |
| AC-4 | частично | `record_merge` у внешнего проекта, только при `if head:`, перед прежней записью, 8 знаков sha. **Не ловит:** `record_merge` только в ветке «идёт» (О2); `settle` и иное чтение в `approve` вне `_await_main_ci` (О1). До кода — см. О5. |
| AC-5 | да | Пропуск `settle` в начале проходов, перед финальной остановкой, в надзоре. Вызов после ветви `verifying`. Вызов перед паузой опроса вместо начала. Проверено по коду: `auto.py:1156-1163` (выход без финальной остановки при `True`) и `:1761-1786` (простаивающий открытый эпик доходит до `_epic_sleep`). Фраза «журнал задачи совпадает с прогоном без подмены» не уточняет, что сравнивать: `ts` двух прогонов различаются. До кода — см. О5. |
| AC-6 | manual | `settle` читает цвет в существующих тестах слияния и `auto`; `settle` порождает процесс. Тест в CI ограничен 120 с, а строка моложе `MIN_AGE_SEC`, поэтому `settle` в `approve` этот критерий тоже не видит (О1). |
| AC-7 | да | Таблица только в `SCHEMA` или только в `migrate`; правка существующего теста; сравнение в порядке `rowid` (опыт выше). До кода — см. О5. |

Отклонения этого раздела.

**О1. `settle` в `approve` не ловит ни один критерий.** Требование 8: «нового
чтения цвета, паузы и вызова `settle` в `approve` нет ни в одном месте». Его
проверяет только AC-4, и только в пределах `_await_main_ci`. Мутация:
`merge_ci.settle(conn)` в теле или внешнем цикле гейта
(`orchestrator/fsm_merge_gate.py`, файл зоны, поэтому AC-7 её пропускает).
Такая мутация проходит все критерии:
- `tests/test_01m6trm2ekzjv2fxp6c5yne9fc_main_ci_wait.py:475` и все 38 файлов AC-6 сливают задачи на реальных часах;
- строка таблицы там моложе `MIN_AGE_SEC` (300 с) при пределе теста 120 с, так что `settle` в `approve` ничего не читает.

При этом в бою `approve` прочтёт цвет прежних слияний — ровно то, что
запрещает ADR-0031 п. 6 (`docs/adr/0031-test-runs-strategy.md:39`).
Свойство, которое нужно: критерий различает гейт мержа без вызова `settle`
и с ним при строке таблицы, годной к чтению.

**О2. `record_merge` только при цвете «идёт» не ловится.** У непустой головы
AC-4 проверяет только первый ответ `ci.MAIN_RUNNING`. Требование 8 требует
вызывать `record_merge` после прежней записи при любом цвете первого чтения.
Правдоподобная мутация — `record_merge` только в ветке `else`
(`fsm_merge_gate.py:783-785`, «идёт — цвет сверит следующий мерж»), а при
зелёном или красном первом чтении наблюдения нет. Она проходит AC-4.
Свойство: AC-4 различает вызов при любом цвете первого чтения и вызов только
при «идёт».

**О3. Заявленная в AC-2 мутация «предел в тексте не из константы» не
ловится.** Литерал «30 мин» в `final_detail` даёт ту же строку, что и
вычисление из `FINAL_LIMIT_SEC == 1800`. Утверждение «содержит «30 мин»» не
различает эти реализации. То же у «двух чтений» и `LATE_READS`. Строка
«Ловит мутацию» ложна (та же фраза есть в AC-2 ТЗ). Есть два пути: критерий
различает текст из константы и литерал, или заявление снимается. Выбор за
аналитиком. Там же: деталь «timeout» не проверяется на sha и заметку, а
деталь «green» — на заметку.

**О4. Заглушка `main_line_status` в AC-2 не смотрит на аргумент.** Она
отвечает одинаково на любой вход, а AC-3 подменяет `read_colour` целиком.
Мутация `read_colour`, которая передаёт в `main_line_status` не свой `sha`
(короткий sha или голову `origin/main`), проходит все критерии. Ровно эту
подмену ТЗ (факт 6) называет сутью задачи: «цвет от sha слияния, а не от
головы `origin/main`». Свойство: AC-2 различает `read_colour`, читающий
переданный sha, и `read_colour`, читающий другой.

**О5. Для разовых AC-4, AC-5 и AC-7 не задана форма красной фазы.** Правило
«первое утверждение — `hasattr`» SPEC задаёт только для AC-1–AC-3. На коде
базы получится так:
- AC-4 и AC-5 обращаются к `orchestrator.merge_ci` (`PENDING_ACTION`, подмена `settle`), которого нет;
- AC-7 обращается к `schema.MERGE_CI_WATCH_DDL`, которого нет.

Импорт или обращение внутри теста даёт `ModuleNotFoundError` или
`AttributeError`, а не провал проверки. Гейт выхода из `tests_writing`
принимает только `AssertionError` и `Failed: DID NOT RAISE`
(`targets.yaml:70`; `orchestrator/advance_gates/tests_writing.py:1383-1387`).
Кроме того, если состояния разнести по отдельным функциям, две из них на
базе зелёные:
- состояние «внешний проект» AC-4;
- половина AC-7 «дифф не трогает `tests/`».

Раздела «Зелёный с рождения» нет, поэтому гейт откажет. Свойство: каждый
разовый тест падает на базе провалом проверки.

**О6. Состав колонок своей вставки в `steps` не проверяется.** Требование 2
велит писать её колонками `journal`: `session_id` — из
`session.resolve_session_id(None)`, `target` — из строки задачи, `ts` — из
`now()`. Ни один критерий эти значения не проверяет. Вставка с `session_id`
NULL или без `target` проходит AC-3. Свойство: AC-3 различает запись,
совпадающую по этим колонкам с записью `store.journal`, и неполную.

**О7. Откат при исключении внутри транзакции не задан.** Требование 2 не
велит делать откат при исключении внутри любой из четырёх транзакций.
Образец `claim_observation` делает `except BaseException: rollback; raise`
(`store.py:214-216`); SPEC ссылается на него только адресом. Без отката
сбой, например, между UPDATE `outcome` и вставкой в `steps` в
`merge_ci_finish` оставляет соединение в транзакции. Тогда `raise_alert` из
ветки `warning` требования 7 своим `store.insert_alert` (`commit`,
`store.py:1956-1962`) закоммитит исход без записи журнала. После этого
строка больше не выбирается, и исход в журнале так и не появляется. Решение
5 переносит на ревью только атомарность `merge_ci_due`. Свойство:
требование 2 называет откат на исключении во всех четырёх функциях, а
критерий или ревью различает реализацию без отката.

## Зоны
- Зоны SPEC: `merge_ci.py`, `store.py`, `schema.py`, `fsm_merge_gate.py`, `auto.py`, `tests/test_merge_ci.py`. Они покрывают всё, что меняют требования 1–9.
- Карта `docs/codebase-map.md` входит в `config.COMMON_ZONES` (`orchestrator/config.py:1000`).
- Защищённых путей задача не трогает.
- Модуль счётчика AC-6 (`tasks/<id>/merge_ci_read_counter.py`) — файл `.py` первого уровня. Guard его допускает (`scripts/guard.py:3478-3481`: посторонними считаются только `.md` вне перечня).
- Песочница ролей не расширяется.

## Матрица неослабления

| Что меняется | Какое свойство сейчас держит (тест, гейт, лимит, проверка — файл:строка) | Остаётся ли свойство после изменения | Чем покрыто после (тест файл:строка) или «не покрыто» | Решение |
|---|---|---|---|---|
| `_await_main_ci` (+ `record_merge`) | ADR-0031 п. 6: одно чтение цвета, без пауз — `tests/test_01m6trm2ekzjv2fxp6c5yne9fc_main_ci_wait.py:282`, `:475` | да | те же тесты; AC-4 (одно чтение в `_await_main_ci`); `settle` в остальном `approve` — не покрыто (О1) | вердикт concerns, О1 |
| `_await_main_ci` | прежняя запись «CI main после мержа» и её текст — `tests/test_main_ci_line.py:320`, `tests/test_01m3sf7dpfgez7vyeggxgtx49e_main_ci.py:803`, `tests/test_01m4s24ebvb72b8wyj3jy96y0e_merge_reference.py:492` | да (новое действие отличается текстом) | те же тесты; AC-4 | принять |
| `_await_main_ci`, пустая голова | `approve` пульта не поднимает алертов при штатном слиянии — `tests/test_01m4s24ebvb72b8wyj3jy96y0e_merge_reference.py:576-578` | да: в песочнице настоящий git, голова непустая, алерта нет | тот же тест (полный набор CI ветки; файл не входит в 38 AC-6) | принять |
| `auto._auto_cycle`, `_supervise` (+ `settle`) | счёт чтений `main_line_status` и пауз в тестах цикла и слияния (конечный перечень ответов) — 38 файлов AC-6 | да при `MIN_AGE_SEC` 300 больше предела теста 120 с | AC-6 (manual) и полный набор CI ветки | принять |
| `schema.SCHEMA`/`migrate` | повторный `migrate` не меняет схему — `tests/test_01m5tbbdfs6dwqy6ms263t1kpy_migration.py:127-129`, `tests/test_01m5tbfcvfnn95bhh0e9c6kbkb_migration.py:165-168` (`CREATE TABLE IF NOT EXISTS` идемпотентен) | да | те же тесты; равенство свежей и догнанной схемы — AC-7 | принять |
| алерты | стоп-кран волны читает только свой источник — `orchestrator/runner.py:61-72`; авто-подтверждение `doctor` — свой источник, `orchestrator/doctor/auto_ack.py:39-45` | да (источник `merge.main_ci` новый) | требование 10; код вне зон | принять |
| `_refuse_if_main_red`, `pin-update`, `doctor main-ci` | красный main останавливает слияние и пин — `fsm_merge_gate.py:667`, `pin.py:77`, `doctor/main_ci.py:13` | да (вне изменений, AC-7 держит дифф) | AC-7 и существующие тесты этих мест | принять |

Существующих тестов, которые ломаются, по коду не найдено. Мандат на правку
тестов не нужен. Неуверенность остаётся по файлам с `approve` вне перечня
AC-6: их держит только полный набор CI ветки, а SPEC отдаёт его пульту
(раздел «Не входит»).

## Пути обхода гейтов
- **О1.** `settle` в теле `approve` проходит все критерии, AC-6 и полный набор. См. «Проверяемость».
- **О2.** `record_merge` только в ветке «идёт». Оператор увидит наблюдение не у каждого слияния, а критерии останутся зелёными.
- **О4.** `read_colour` может читать голову `origin/main` вместо sha строки. Исход тогда относится не к своему слиянию, а AC-3 при подменённой `read_colour` остаётся зелёным.
- **О5.** Если разовые тесты написаны «как есть», гейт выхода из `tests_writing` откажет ошибкой вместо провала проверки. Автор тестов будет вынужден подогнать форму без указания SPEC.

Иных путей буквального исполнения в обход смысла не найдено. AC-3 требует
читать через `read_colour`: прямой вызов `ci.main_line_status` из `settle` не
пройдёт ход (а) без сети. AC-6 опирается на тот же `read_colour`.

## Вердикт
**concerns.** SPEC в целом верна и согласована с ТЗ и решениями Оператора.
Факты о коде подтвердились, ход AC-3 и опыт AC-7 сходятся. Остались пробелы
проверяемости, которые решаются на гейте.

1. **О1:** вызов `settle` или чтение цвета в `approve` вне `_await_main_ci` не ловит ни один критерий (требование 8 SPEC; `orchestrator/fsm_merge_gate.py`, тесты `tests/test_01m6trm2ekzjv2fxp6c5yne9fc_main_ci_wait.py:475` и AC-6 на реальных часах этого не видят).
2. **О2:** AC-4 не различает `record_merge` при любом цвете первого чтения и только в ветке «идёт» (`orchestrator/fsm_merge_gate.py:776-785`).
3. **О3:** заявление AC-2 «Ловит мутацию: предел в тексте не из константы» ложно — литерал «30 мин» проходит. Детали «timeout» и «green» проверены не полностью.
4. **О4:** заглушка `ci.main_line_status` в AC-2 не различает аргумент. Чтение не того sha в `read_colour` не ловится (ТЗ, факт 6; `orchestrator/ci.py:1850`).
5. **О5:** форма красной фазы разовых AC-4, AC-5 и AC-7 не задана. На базе — `ModuleNotFoundError` или `AttributeError` вместо провала проверки (`targets.yaml:70`, `orchestrator/advance_gates/tests_writing.py:1383-1387`).
6. **О6:** колонки `session_id`, `target` и `ts` своей вставки в `steps` (требование 2) не проверяет ни один критерий.
7. **О7:** откат при исключении внутри четырёх транзакций не требуется. Возможен коммит частичной транзакции через `store.insert_alert` (`orchestrator/store.py:1956-1962`) в ветке `warning` требования 7.

Мелкое, без отдельного пункта:
- в AC-5 фраза «журнал совпадает с прогоном без подмены» не называет сравниваемые поля, а `ts` двух прогонов различаются;
- порядок перечня `settle` из двух и более исходов не проверяется.

Конкретных входов и значений аудит не предлагает. Опытом проверены только
утверждения раздела «Факты против кода».
