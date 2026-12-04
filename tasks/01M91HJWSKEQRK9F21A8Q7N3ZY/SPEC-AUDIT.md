---
task: 01M91HJWSKEQRK9F21A8Q7N3ZY
type: spec_audit
author_role: spec_auditor
status: ready
verdict: concerns
signals: "в) пути-признаки (тесты): tests/, tests/fixtures.py, tests/test_01m3sx69e8p64d77j1xthmhe40_observation.py, tests/test_01m3xtf1cebxt4j7p0ekg5j342_plan_escalation_marker.py, tests/test_01m3xtf5506gf43hd51ece230t_role_refusal.py, tests/test_01m443hv9sjyvyqthjsq87qv68_merge_gate_applied.py, tests/test_01m44enw1b73z80pr73hp1c9cg_answer_args_no_answer.py, tests/test_01m44ep0d47f498tee08mngbyt_merge_gate_merge_after.py, tests/test_01m45fk56dwmnbrka1vwm12h19_merge_gate.py, tests/test_01m46c776szemypbqgpnjn1txy_appendix_gates.py, tests/test_01m46d5t8sz9d6s34tzfx8s46v_full_suite_lock.py, tests/test_01m484rnv3qbdy3b0m16j916zp_external_flow.py, tests/test_01m48wre8bhfdy011q0hqgq91b_full_suite_limit_runs.py, tests/test_01m4jd3srn66sd6bm63xaghb11_merge_gate_in_base.py, tests/test_01m4jmmh70nwjg72g422bfy1kc_postmerge_map_interpreter.py, tests/test_01m4kaymw2yrfb7g0442wfvsha_answer_in_dev_gate.py, tests/test_01m4mqagrwmwr0gfdm9086p3td_spec_audit_flow.py, tests/test_01m52eehsrd93wmphwb5vjyrkd_profile_callers.py, tests/test_01m5t19041xe2kb6a52f0at0nf_wrapper_gates.py, tests/test_01m5wcxbm7wcmrwcbwnchmar3t_gitlab_forge.py, tests/test_01m5wdb7jy0vjghvkcaba2qc5t_rewrite_flow.py, tests/test_01m5xz9z68xe2ekpdhycak25kf_mr_delivery.py, tests/test_01m6ab4ve2r0q2v5d4mmjgngh7_mr_sync.py, tests/test_01m6f3dkm3kb2jymd0j50yrbpe_verify_flow.py, tests/test_01m6hvpmyy2q56jz64kd28ftwk_epic_restart.py, tests/test_01m6m1799ycy5hxmhhd71shjet_github_mr_gate.py, tests/test_01m6n7cykdamakenx60cbk7vqx_people_flow.py, tests/test_01m6trm2ekzjv2fxp6c5yne9fc_main_ci_wait.py, tests/test_01m8rja4kvbfvn2kktyk71zbm3_merge_route.py, tests/test_01m8sy8bhp1ze2mdbvdpczab82_merge_gate.py, tests/test_analyst_role.py, tests/test_auto_cycle.py, tests/test_auto_escalated_return_rework_gate.py, tests/test_canary.py, tests/test_fsm_merge_gate_remote_branch_cleanup.py, tests/test_git_fixation.py, tests/test_main_ci_line.py, tests/test_merge_ci.py, tests/test_merge_outcome_module.py, tests/test_pull_conflict_marker_states.py, tests/test_stall_alerts.py; в) пути-признаки (гейты): orchestrator/fsm_merge_gate.py; г) budget_usd 55 ≥ 45; д) ТЗ ссылается на ADR: ADR-0003, ADR-0007, ADR-0031, ADR-0033."
spec_sha: f6663c6b49dbe3fba271b07988f79694a44a2ebb
schema_version: 5
---

# SPEC-AUDIT: окончательный цвет CI main после слияния — таблица наблюдения, доведение циклом `auto` и надзором эпика, алерт `merge.main_ci`

Проверен SPEC.md с sha `f6663c6b49dbe3fba271b07988f79694a44a2ebb`: `git hash-object` совпал,
`scripts/guard.py SPEC.md` — «GUARD: ок». Это второй круг аудита (прежний — sha 72f1d6f9,
вердикт fail). ANSWER-n нет. Раздела «Решения Оператора на гейте SPEC» в брифе нет. Строки
`SPEC:N` ниже — по `tasks/01M91HJWSKEQRK9F21A8Q7N3ZY/SPEC.md`.

Отклонения прошлого круга сверены с новой редакцией. Все закрыты:
- В1 (алерт на зелёном): шаг 10:08:30 проверяет «алертов источника нет».
- В2 и В3 (алерт на timeout, на пустом sha, условие «только если `True`»): после
  `alerts.ack` есть отдельные шаги 10:31:30 и F, а также гонка D.
- В4 (вывод и перечень `settle`): `capsys` и возврат проверяются на каждом шаге.
- В5 (глушение исключения `raise_alert`): одновременная подмена `merge_ci_due` и
  `raise_alert`.
- В6 (пустая голова): второе состояние AC-4.
- В8 (`Exception` против `BaseException`): требования 5 и 7, AC-2, AC-3 (в).
- В9 (границы `<=` и значение 90 с): шаги 10:05:00, 10:06:29, «другой процесс», 10:08:00.
- А2 (пустой вызов пишет в базу): `total_changes` в 10:04:59.
- Ф1 (перечня AC-6 нет в артефактах): перечень из 38 файлов вписан в SPEC.

## ТЗ и SPEC

Требования ТЗ 1–10 перенесены в SPEC 1–10. Где SPEC уточняет ТЗ, он ему не противоречит:
`recorded_at = now()`, деталь `final_detail` у «green», `ACTOR` в `record_merge`, вызов
`record_merge` и при пустой голове. Расхождения:

- **А1. Четыре решения аналитика ждут согласия Оператора** (SPEC:460–476). Это не решения
  Оператора: ANSWER нет, на гейте SPEC Оператор их ещё не видел.
  1. Строка E AC-3 ТЗ прочитана вопреки букве: подменён `ci.main_line_status`, а не
     `read_colour`.
  2. «Любое исключение» прочитано как класс `Exception`.
  3. На переходную занятость базы тоже поднимается `warning`.
  4. Перечень AC-6 — 38 файлов вместо 36.

  Обоснования разумны и сверены с кодом. Опыт по пункту 4 — в «Проверяемости», AC-6.
  Утверждать их — Оператору на гейте.
- **А2 (мелкое). Требование 2 расходится с AC-3 о повторном sha.** Требование 2 у
  `merge_ci_watch_add` (SPEC:40–42) говорит: «строка таблицы … (повтор sha — таблица без
  изменений) и запись журнала задачи». Запись журнала при повторе тем самым не исключена.
  AC-3 (SPEC:191–193) и AC-3 ТЗ ждут одну запись `PENDING_ACTION` у A. Решает здесь
  критерий, но требование читается двояко. Нужно свойство: при повторе sha нет ни новой
  строки, ни новой записи журнала.
- **А3 (мелкое, без последствий).** Из требования 10 ТЗ не перенесена фраза о пределе
  чтений `gh` (≤ раз в 90 с, порядка 25 чтений на слияние). Она выводится из констант
  требования 3, их держит AC-1.

## Факты против кода

Подтверждено по рабочему каталогу (`bb55033f2`):
- `orchestrator/fsm_merge_gate.py`:
  - `:64` — `MAIN_CI_AFTER_MERGE_ACTION = "CI main после мержа"`;
  - `:761` — `_await_main_ci`;
  - `:773` — `status = ci.main_line_status(head, repo=ctx.path) if head else None`. Ветвь
    пустой головы пишет «CI main не дождался: голова main после мержа не определена»;
    подстрока, которую ждёт AC-4, в этой записи есть;
  - `:1661` — `final_sha`; `:1669` — вызов `_await_main_ci`.
- `orchestrator/auto.py`:
  - `:1096` — `_auto_cycle`;
  - `:1138` — `while`;
  - `:1156` — ветвь `verifying`. Она зовёт `_advance_verifying_poll`, тот спит
    `VERIFYING_POLL_INTERVAL_SEC` и возвращает `False` (`auto.py:550–551`);
  - `:1198` — финальная остановка после `while`;
  - `:1753` — `_supervise`. Выходы до сна: `:1768` (SIGTERM), `:1774–1775`
    (`_end_supervision`), `:1782` (сбой запуска дочернего);
  - `:1786` — `_epic_sleep`.
- `orchestrator/schema.py`: `:201` — `SUITE_COSTS_DDL`, `:269` — он же в `SCHEMA`, `:597` —
  он же в `migrate`.
- `orchestrator/store.py`:
  - `:37` — `now()` формата `%Y-%m-%d %H:%M:%SZ`;
  - `:180` — `claim_observation` с `BEGIN IMMEDIATE`;
  - `:404` — `db()`: `migrate` на каждом открытии, `timeout` sqlite по умолчанию;
  - `:577` — `insert_task`;
  - `:616` — `begin_immediate` (commit + `BEGIN IMMEDIATE`, тот же приём, что в
    требовании 2);
  - `:1662` — `journal`: зовёт модульный `now()`, поэтому подмена `store.now` действует и
    на журнал.
- `orchestrator/alerts.py`: `:93` — `raise_alert`; `:105` — дедуп среди неподтверждённых;
  `:290` — `ack`.
- `orchestrator/ci.py`: `:30` — `GREEN`; `:1677–1680` — `MAIN_*`; `:1694` —
  `MainLineStatus(NamedTuple)` (поля `kind`, `sha`, …, `note`); `:1850` —
  `main_line_status(sha, repo=None)`.
- `orchestrator/config.py`: `:68` — `DEFAULT_TARGET = "artel"`; `:258` —
  `ACCEPTANCE_TIMEOUT_SEC = 300`.

Проверено опытом (Python 3, sqlite в памяти, `timeout 30/60`, вне репозиториев пульта):
- **Ход AC-3.** Модель таблицы и логики требований 2, 4, 7 на константах 300/90/1800/2
  дала чтения по шагам:
  - 10:04:59 — ничего;
  - 10:05:00 — `a`;
  - 10:06:29 — ничего;
  - «другой процесс» — `a`;
  - 10:06:30 — ничего;
  - 10:08:00 — `a`, `b`;
  - 10:08:30 — `c` → «C green»;
  - 10:09:30 — `a`, `b` → «B red»;
  - 10:11:00 — `a` (SPEC утверждает только «`b…` не прочитан» — верно);
  - 10:30:00 — `a` → late;
  - 10:31:29 — ничего;
  - 10:31:30 — `a` → timeout;
  - 10:45:00 — `d`;
  - 10:55:00 — `e` → `None`.

  Все утверждения SPEC о чтениях и возвратах сходятся.
- **AC-7.** На коде базы сравнил свежую базу (`create_schema`) с догнанной (`create_schema`,
  затем `DROP TABLE` таблицы из середины `SCHEMA` — `model_tariffs`, `verify_marks`,
  `observations` — и `migrate`). Строки `(type, name, tbl_name, rootpage, sql)`,
  отсортированные по `type, name`, равны. Порядок строк `sqlite_master` по rowid
  (`SELECT name FROM sqlite_master` без `ORDER BY`) — не равен. Для `suite_costs`,
  последней в `SCHEMA`, равен и порядок. Следствие — пункт В4 вердикта.

## Проверяемость критериев

| Критерий | Проверяем | Ловимая мутация |
|---|---|---|
| AC-1 | да | `<=` у предела (1799/1800); timeout после одного чтения (1800, 0); неизвестный как зелёный (UNKNOWN, 4000, 0); timeout раньше проверки возраста (UNKNOWN, 10, 5); красный ждёт предела; любая константа, кроме названных. Поверхность названа |
| AC-2 | да | 8 знаков sha; «красный» в зелёной детали; «30 мин» не из константы; исключение чтения уходит наружу; `except BaseException`. Поверхности названы |
| AC-3 | да, с пробелами В3, В5 | `MIN_AGE_SEC` ±; `<` вместо `<=` у обеих границ; интервал ≠ 90 (60 → читает в 10:06:29, 120 → не читает в 10:08:00 — по модели); частота в памяти; исход по голове; алерт на зелёном; timeout или пустой sha без алерта; алерт без `True`; повтор исхода; печать; запись при пустом вызове; `warning` на сбое чтения; плодящиеся `warning`; неглушимый `raise_alert`; проглоченный `KeyboardInterrupt`; открытая транзакция у `watch_add` |
| AC-4 | да | `record_merge` у внешнего проекта; `if head:`; лишнее чтение; порядок записей; 8 знаков. Все три состояния названы |
| AC-5 | частично — В1, В2 | `settle` пропущен в начале проходов роли, перед финальной остановкой, в надзоре эпика. **Не ловит** пропуск в проходах `verifying` (В1); итог по надзору зависит от неназванного входа (В2) |
| AC-6 | да (manual) | `settle` читает цвет в существующих тестах слияния и `auto`; `settle` порождает процесс. Перечень задан |
| AC-7 | да, форма сравнения не задана — В4 | таблица только в `SCHEMA` или только в `migrate`; правка существующего `tests/` |

Систематический перебор (отрицание, ослабление, перестановка) по каждому условию
требований 2, 5–9:
- Требование 2:
  - «`conn.commit()` перед `BEGIN IMMEDIATE`» — общее для всех четырёх функций. Открытую
    транзакцию проверяет только шаг (г) AC-3, через `record_merge` → `merge_ci_watch_add`
    (SPEC:258–261). Мутацию «`merge_ci_due`/`merge_ci_late`/`merge_ci_finish` без `commit`
    перед `BEGIN IMMEDIATE`» не ловит ни один шаг: перед `settle` в AC-3 у соединения нет
    открытой транзакции. В реальном `auto` такая мутация обернётся `warning` на каждом
    проходе, если вызывающий оставил транзакцию открытой. → **В3**.
  - «Выбор и отметка `last_read_at` в одной транзакции `BEGIN IMMEDIATE`» (SPEC:43–47).
    Шаг «другой процесс» последовательный, поэтому мутацию «SELECT, затем UPDATE без
    транзакции» не отличает. Два процесса между SELECT и UPDATE прочтут одну строку
    дважды: предел «раз в 90 с на весь пульт» ослаблен, хотя исход защищён
    `merge_ci_finish`. → **В5**.
  - `merge_ci_finish` «откат и `False`» — ловит гонка D и прямой повтор.
  - `merge_ci_late` — ловит шаг 10:31:30: без инкремента был бы ещё один late.
- Требование 7, перехват `Exception`: ловят E, `OperationalError` и двойная подмена.
  `KeyboardInterrupt` ловит AC-3 (в).
- Требование 8: все три состояния AC-4 есть.
- Требование 9:
  - Три места названы. AC-5 проходит ветви «роль» и «финальная остановка»
    (`spec_writing` → `spec_audit` → `spec_gate`). Ветвь `verifying` (`auto.py:1156–1163`,
    после `continue` уходит на следующий проход) — тоже «начало прохода» по требованию 9 и
    самое долгое ожидание цикла. Мутацию «`settle` поставлен после ветви `verifying`»
    (например, рядом с `_step_limit_stop`, `auto.py:1165`) AC-5 не ловит. → **В1**.
  - «Надзор эпика с одним опросом вызывает заглушку ровно один раз» (SPEC:313–314). Чем
    кончается опрос, не сказано. Кончится он `_end_supervision` (`auto.py:1774–1775`) —
    `return` до `_epic_sleep`, и верный код даст 0 вызовов. Кончится остановкой на
    следующем верху цикла — `settle` в начале опроса, а не перед `_epic_sleep`, даст 2.
    Критерию нужно свойство: опрос доходит до `_epic_sleep`, и надзор кончается внутри
    `_epic_sleep` или сразу после него. → **В2**.

Красная фаза (тесты до кода):
- AC-1–AC-3 падают на отсутствующем модуле или имени (`hasattr`/`find_spec`, ADR-0033 А3).
- AC-4 — нет записи `PENDING_ACTION`.
- AC-5 — подмена `merge_ci.settle` невозможна.
- AC-7 — нет литерала.

Рекурсии, порождения процессов и меняющих команд против настоящего репозитория формы не
задают. AC-6 исполняется вне роли под `timeout 3600` в своей группе процессов.
Наблюдение: подмены в AC-2 и AC-3 (`ci.main_line_status`, `store.merge_ci_due`,
`alerts.raise_alert`) действуют, только если модуль зовёт их через атрибут модуля, — так и
написано в требованиях 5 и 7. Если `merge_ci` импортирует `main_line_status` через
`from … import`, тест AC-2 пойдёт в настоящий `ci.main_line_status`: это только чтение
git/gh, не меняющая команда. Не отклонение.

Поверхности решения: у AC-1 и AC-2 строки есть, простые значения. У AC-3–AC-7 сказано,
почему поверхности нет.

Долгоживущих тестов, которые обходят `tests/` или запускают pytest, нет. AC-6 — manual,
AC-7 — разовый.

«Зелёный с рождения»: раздела в SPEC нет, то есть перечень пуст (так же и в ТЗ). Ни один AC
на базе не проходит: AC-7 падает на литерале, AC-4 — на отсутствии записи. Расхождения нет.

Перечень AC-6: правило SPEC (SPEC:345–352) воспроизведено опытом — 23 + 16 файлов,
объединение 38, совпадает с перечнем дословно. Нюанс: «слово `approve`» — именно слово.
Поиск подстроки даёт 41 файл. Лишние 3 (`test_artifact_escalation_marker.py`,
`test_fsm_review_rework_sha_gate.py`, `test_workspace.py`) содержат `approve` только внутри
других слов. Проверены и файлы вне перечня:
- зовут `auto` через CLI (`test_01m5tbf7jrz6fgrr4k53kpajds_epic_supervisor.py`,
  `test_01m6ezxvfg405y1btfdsgbks8e_pair_support.py`, `test_01m6n7cykdamakenx60cbk7vqx_pair_open.py`,
  `test_01m5w27cy7k7nr9347nkd8f0nx_unsupported_project.py`) — задачу пульта не сливают:
  `approve` подменён либо проект внешний;
- сливают через `tests/merge_outcome_sandbox.py` (7 файлов) — `auto` не зовут, `settle` там
  не исполняется.

Перечень достаточен.

## Зоны

Требования 1–9 меняют ровно `orchestrator/schema.py`, `orchestrator/store.py`,
`orchestrator/merge_ci.py` (новый), `orchestrator/fsm_merge_gate.py`, `orchestrator/auto.py`
и `tests/test_merge_ci.py` — все они в `zones:`. Карта кодовой базы — общая зона пульта.
Защищённых путей задача не трогает. Модуль-счётчик AC-6 лежит в документах задачи. Песочница
ролей не расширяется. Отклонений нет.

## Матрица неослабления

| Что меняется | Какое свойство сейчас держит (тест, гейт, лимит, проверка — файл:строка) | Остаётся ли свойство после изменения | Чем покрыто после (тест файл:строка) или «не покрыто» | Решение |
|---|---|---|---|---|
| `_await_main_ci` (`fsm_merge_gate.py:761`): + `record_merge`, в том числе при пустой голове | одно чтение без паузы после мержа (ADR-0031 п.6) — `tests/test_01m6trm2ekzjv2fxp6c5yne9fc_main_ci_wait.py:282`, `:475` | да | те же тесты + AC-4 (ровно одно чтение, ноль на пустой голове) | ок |
| то же | запись «CI main после мержа» — `tests/test_main_ci_line.py:300–327` (прямой вызов, `ctx = Mock`, выборка по точному действию), `tests/test_01m5rwnjezt6ya2vp7jk6f3rxs_one_push_per_command.py:727–733` (счёт пушей) | да: новые действия отличаются, пушей и печати `record_merge` не делает; пустую голову в существующих тестах никто не зовёт (поиск «после мержа не определена» в `tests/` — ни одного вызова) | прежние тесты без правки | ок |
| `SCHEMA`/`migrate` | свежая и догнанная база равны | да при одном литерале | AC-7 (с формой сравнения — В4) | ок |
| `_auto_cycle`, `_supervise`: + `settle` | вывод, журнал и алерты цикла в существующих тестах | да: на пустой таблице `settle` ничего не пишет и не печатает. Подмены `store.now` в тестах с `auto` (`verify_flow` `Clock`, `mr_sync` `Clock.now`) дают формат `store.now`, сбоя разбора нет. Тестов, держащих запись в базу при `auto` (поиск `BEGIN IMMEDIATE`/`database is locked` в `tests/`), нет | AC-5, AC-6 | ок |
| частота чтений `gh` | `_refuse_if_main_red` пропускает неизвестный цвет при исчерпанном лимите | да | AC-1 (константы), AC-3 (границы 89/90 с) | ок; атомарность выбора — В5 |
| `_refuse_if_main_red`, `pin.py:77`, `doctor/main_ci.py:13`, стоп-кран волны `runner.py:61` | отказ на красном main; останов шагов по своему источнику | да, не меняются | существующие тесты | ок |

Существующих тестов, которые сломаются без мандата, по коду не найдено. Раздела «Меняемое
поведение» нет, и он не нужен.

## Пути обхода гейтов

- **П1 (В1).** `settle` стоит только перед шагом роли, после ветви `verifying`. AC-5 зелёный,
  а цикл, который часами ждёт CI ветки, исход не доводит.
- **П2 (В5).** `merge_ci_due` как SELECT + UPDATE без транзакции. Все критерии зелёные, а
  интервал «на весь пульт» держится только при последовательных вызовах.
- **П3 (В2).** Автор разового теста выбирает исход единственного опроса так, что
  проходит именно его реализация. Без названного входа «ровно один» подгоняется.

## Вердикт

**concerns.** Отклонения прошлого круга закрыты. Оставшиеся — пробелы критериев
подключения и одной формы сравнения, плюс решения, ждущие согласия Оператора. Возврат
аналитику не нужен, решить их можно на гейте.

Отклонения:
1. **В1** — SPEC:305–317 (AC-5), `orchestrator/auto.py:1156–1163`. Проход `verifying` — тоже
   «начало прохода» требования 9 (SPEC:122–126), но AC-5 его не проходит. Мутация
   «`settle` после ветви `verifying`» не ловится. Нужно свойство: критерий различает вызов
   на проходе `verifying` и его отсутствие.
2. **В2** — SPEC:313–314 (AC-5, надзор эпика). Вход «один опрос» не задан. Опрос, который
   кончается `_end_supervision` (`orchestrator/auto.py:1774–1775`), даёт 0 вызовов на
   верном коде; остановка на верху следующего опроса отличает «в начале опроса» от «перед
   `_epic_sleep`». Нужно назвать, что единственный опрос доходит до `_epic_sleep`.
3. **В3** — SPEC:34–36, SPEC:258–261. Правило «`commit` перед `BEGIN IMMEDIATE`»
   проверено только у `merge_ci_watch_add`. У `merge_ci_due`, `merge_ci_late`,
   `merge_ci_finish` мутация «без `commit`» не ловится.
4. **В4** — SPEC:392–400 (AC-7). Форма сравнения `sqlite_master` не задана. Опыт на коде базы
   (выше): после `DROP` таблицы из середины `SCHEMA` и `migrate` порядок строк по rowid
   отличается от свежей базы, а отсортированные по `type, name` строки равны. Если
   `merge_ci_watch` встанет в `SCHEMA` не последней, сравнение без сортировки покраснеет на
   верном коде. Нужно сравнивать отсортированный перечень (`ORDER BY type, name`).
5. **В5 (мелкое)** — SPEC:43–49. Атомарность «выбор + отметка `last_read_at` в одной
   транзакции» критерием не проверяется. Шаг «другой процесс» последовательный и не
   отличает транзакцию от SELECT + UPDATE без неё. Оператор вправе принять это как
   непроверяемое критерием и оставить ревью по коду.
6. **А2 (мелкое)** — SPEC:40–42 против SPEC:191–193. Требование 2 не исключает записи
   журнала при повторном sha, а AC-3 ждёт одну. Формулировку требования стоит привести к
   критерию.
7. **А1 (согласие Оператора на гейте)** — SPEC:460–476, четыре решения аналитика:
   - строка E — подмена `ci.main_line_status` вместо `read_colour`;
   - «любое исключение» = `Exception`;
   - `warning` и на переходной занятости базы (`database is locked`; `store.db()` берёт
     `timeout` sqlite по умолчанию, `settle` открывает `BEGIN IMMEDIATE` на каждом проходе
     `auto` и раз в 15 с в надзоре эпика);
   - перечень AC-6 — 38 файлов. Правило перечня проверено опытом и достаточно.

Конкретные значения я предлагаю только в В4: форма сравнения исполнена опытом и записана
в «Фактах против кода». Для В1–В3 и В5 названы свойства. Входы опытом не исполнялись,
выбор — за аналитиком или Оператором.
