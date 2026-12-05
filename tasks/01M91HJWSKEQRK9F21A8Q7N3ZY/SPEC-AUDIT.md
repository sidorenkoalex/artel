---
task: 01M91HJWSKEQRK9F21A8Q7N3ZY
type: spec_audit
author_role: spec_auditor
status: ready
verdict: concerns
signals: в) пути-признаки (тесты): tests/, tests/fixtures.py, tests/test_01m3sx69e8p64d77j1xthmhe40_observation.py, tests/test_01m3xtf1cebxt4j7p0ekg5j342_plan_escalation_marker.py, tests/test_01m3xtf5506gf43hd51ece230t_role_refusal.py, tests/test_01m443hv9sjyvyqthjsq87qv68_merge_gate_applied.py, tests/test_01m44enw1b73z80pr73hp1c9cg_answer_args_no_answer.py, tests/test_01m44ep0d47f498tee08mngbyt_merge_gate_merge_after.py, tests/test_01m45fk56dwmnbrka1vwm12h19_merge_gate.py, tests/test_01m46c776szemypbqgpnjn1txy_appendix_gates.py, tests/test_01m46d5t8sz9d6s34tzfx8s46v_full_suite_lock.py, tests/test_01m484rnv3qbdy3b0m16j916zp_external_flow.py, tests/test_01m48wre8bhfdy011q0hqgq91b_full_suite_limit_runs.py, tests/test_01m4jd3srn66sd6bm63xaghb11_merge_gate_in_base.py, tests/test_01m4jmmh70nwjg72g422bfy1kc_postmerge_map_interpreter.py, tests/test_01m4kaymw2yrfb7g0442wfvsha_answer_in_dev_gate.py, tests/test_01m4mqagrwmwr0gfdm9086p3td_spec_audit_flow.py, tests/test_01m52eehsrd93wmphwb5vjyrkd_profile_callers.py, tests/test_01m5t19041xe2kb6a52f0at0nf_wrapper_gates.py, tests/test_01m5wcxbm7wcmrwcbwnchmar3t_gitlab_forge.py, tests/test_01m5wdb7jy0vjghvkcaba2qc5t_rewrite_flow.py, tests/test_01m5xz9z68xe2ekpdhycak25kf_mr_delivery.py, tests/test_01m6ab4ve2r0q2v5d4mmjgngh7_mr_sync.py, tests/test_01m6f3dkm3kb2jymd0j50yrbpe_verify_flow.py, tests/test_01m6hvpmyy2q56jz64kd28ftwk_epic_restart.py, tests/test_01m6m1799ycy5hxmhhd71shjet_github_mr_gate.py, tests/test_01m6n7cykdamakenx60cbk7vqx_people_flow.py, tests/test_01m6trm2ekzjv2fxp6c5yne9fc_main_ci_wait.py, tests/test_01m8rja4kvbfvn2kktyk71zbm3_merge_route.py, tests/test_01m8sy8bhp1ze2mdbvdpczab82_merge_gate.py, tests/test_analyst_role.py, tests/test_auto_cycle.py, tests/test_auto_escalated_return_rework_gate.py, tests/test_canary.py, tests/test_fsm_merge_gate_remote_branch_cleanup.py, tests/test_git_fixation.py, tests/test_main_ci_line.py, tests/test_merge_ci.py, tests/test_merge_outcome_module.py, tests/test_pull_conflict_marker_states.py, tests/test_stall_alerts.py; в) пути-признаки (гейты): orchestrator/fsm_merge_gate.py; г) budget_usd 55 ≥ 45; д) ТЗ ссылается на ADR: ADR-0003, ADR-0007, ADR-0031, ADR-0033.
spec_sha: 395d70d802b26ce9f08f431689fa24830a774a37
schema_version: 5
---

# SPEC-AUDIT: окончательный цвет CI main после слияния — таблица `merge_ci_watch`, доведение в `auto` и надзоре эпика, алерт `merge.main_ci`

Проверено на ветке задачи `bb55033f2`, Python 3.13.12, SQLite 3.51.0.

## ТЗ и SPEC

ТЗ → SPEC. Требования 1–10 ТЗ перенесены в требования 1–10 SPEC. Отличия от буквы ТЗ — только по решениям Оператора:
- Порядок в надзоре: ТЗ говорит «перед `_epic_sleep`», SPEC — «в начале опроса, до `_epic_stop_requested`». Основание — решение №1.2.
- Строка E AC-3, «любое исключение» = `Exception`, `warning` на `database is locked`, перечень AC-6 из 38 файлов. Основание — решение №1.5 (А1).
- Откат на исключении в транзакции (SPEC, требование 2). Основание — решение №2.5.
- `record_merge` при любом исходе первого чтения. Основание — ANSWER-1, вариант A.

Других расхождений с ТЗ нет:
- Требование 10 ТЗ о пределе чтений `gh` («не больше порядка 25 на слияние») отдельным пунктом в SPEC не повторено. Это следствие констант `MIN_AGE_SEC`, `READ_INTERVAL_SEC`, `FINAL_LIMIT_SEC` и `LATE_READS`, а их держит AC-1. Не отклонение.
- Раздела «## Зелёный с рождения» в SPEC нет, в ТЗ стоит «Нет». По skills/spec-authoring.md:148 «Раздела нет — все критерии ждут красноты», то есть смысл тот же. Красноту на базе у каждого теста даёт первое утверждение (`find_spec`/`hasattr`).

SPEC → ТЗ. Сверх ТЗ добавлено только то, что вводят решения Оператора: требование 5 и `KeyboardInterrupt` в требовании 7 (решение №1.5), откат в требовании 2 (решение №2.5). Требований без основания нет.

Решения на гейте согласованы между собой. Решение №2.1(а) отменено ANSWER-1, и SPEC за ним не следует: требование 8 и AC-4 называют пять ветвей первого чтения. Решение №2.1(б) отражено в AC-4 сценарием полного `approve` со строкой `"9" * 40`.

## Факты против кода

Подтверждено по рабочему каталогу:
- `orchestrator/fsm_merge_gate.py`:
  - `:64` — `MAIN_CI_AFTER_MERGE_ACTION = "CI main после мержа"`;
  - `:761` — `_await_main_ci`; `:770` — `send_pending`; `:771-772` — ранний выход у внешнего проекта; `:773` — единственное чтение `ci.main_line_status(head, repo=ctx.path) if head else None`;
  - `:774-785` — пять ветвей исхода (пустая голова, `MAIN_GREEN`, `MAIN_RED`, `MAIN_UNKNOWN`, иначе «идёт»);
  - `:1661` — `final_sha`; `:1669` — вызов `_await_main_ci`, уже после `_finalize_done_state` и `_commit_closing`.
- `orchestrator/auto.py`:
  - `:1096` — `_auto_cycle`; `:1138` — `while`; `:1156` — ветвь `verifying`; `:1198` — финальная остановка после цикла;
  - `:1753` — `_supervise`; `:1764` — проверка `_epic_stop_requested` в начале опроса; `:1786` — `_epic_sleep`;
  - `:1271` — глобальный флаг `_epic_stop_requested`. Подмена через `monkeypatch.setattr(auto, …)` видна `_supervise`.
- `orchestrator/store.py`:
  - `:37` — `now()` в формате `%Y-%m-%d %H:%M:%SZ`; `:180` — образец `BEGIN IMMEDIATE`; `:404` — `db()` (`row_factory = Row`, `migrate` при каждом открытии); `:577` — `insert_task`;
  - `:616` — `begin_immediate` (уже `commit` + `BEGIN IMMEDIATE`, им можно воспользоваться);
  - `:1662` — `journal`; `:1956` — `insert_alert` с `commit`.
- `orchestrator/schema.py`: `:201` — `SUITE_COSTS_DDL`; `:209` — `SCHEMA`; `:269` и `:597` — тот же литерал в `SCHEMA` и в `migrate`; `:187`, `:235`, `:596` — `VERIFY_MARKS_DDL` в середине `SCHEMA` и в `migrate`. `migrate` не пишет в `steps`, поэтому триггер `BEFORE INSERT ON steps` в AC-3 (д) не ломает `store.db()`.
- `orchestrator/ci.py`:
  - `:30` — `GREEN`; `:1677-1680` — `MAIN_*`; `:1850` — `main_line_status(sha, repo=None)`;
  - `:1694` — `MainLineStatus`: шесть полей (`kind`, `sha`, `failed`, `running`, `red_since`, `note`). Литеральный ответ в тестах задаётся всеми шестью — так и сделано в `tests/test_main_ci_line.py:311`.
- `orchestrator/alerts.py`: `:73` — в `KINDS` есть `incident` и `warning`; `:93` — `raise_alert`; `:104-105` — дедупликация по точному тексту среди неподтверждённых; `:290` — `ack`. `config.DEFAULT_TARGET` = "artel" (`orchestrator/config.py:68`).
- `docs/adr/0031-test-runs-strategy.md:39` — п. 6.

Проверено опытом во временной базе `:memory:` (вне репозиториев пульта, `timeout 30`):
- `BEGIN IMMEDIATE` после `BEGIN` даёт `OperationalError: cannot start a transaction within a transaction`.
- `RAISE(ABORT)` в триггере бросает `IntegrityError` (подкласс `sqlite3.DatabaseError`); транзакция остаётся открытой (`in_transaction` истинно). `commit` без отката фиксирует первую запись.
- Триггер `WHEN EXISTS (… last_read_at = NEW.last_read_at)`: при построчных `UPDATE` первая отметка остаётся до отката; одиночный `UPDATE` откатывается оператором целиком, но транзакция и тогда открыта. После `rollback` у `e` прежнее значение.

Все утверждения SPEC об SQLite подтвердились.

Перечень AC-6 воспроизводится правилом SPEC при чтении «слово `approve`» (`\bapprove\b`) и подстрок `cmd_auto`/`_auto_cycle`/`_supervise`: 23 + 16, в объединении ровно 38 файлов, совпадают с перечнем. При подстроке `approve` выходит 41 файл: лишние три — без слова `approve`, их можно не брать. Файл `tests/test_artifact_escalation_marker.py:32` наследует `AutoCycleTest`, но его методы уже прогоняет `tests/test_auto_cycle.py` из перечня.

## Проверяемость критериев

| Критерий | Проверяем | Ловимая мутация |
|---|---|---|
| AC-1 | да | `MAIN_UNKNOWN` принят зелёным или красным (вход 10, 5 → `None`; 4000, 0 → «late»); `>` вместо `>=` у предела (1799/1800); `late_reads >= LATE_READS` без `+1` (1800, 1 → «timeout»); красный ждёт предела; константы — равенством. До кода: `find_spec` → `AssertionError`. |
| AC-2 | да | 8 знаков sha (детали сравниваются целиком); предел литералом или вычислен при импорте (подмена на 3600 → «60 мин»); чтение не того sha (заглушка бросает на чужом); исключение уходит наружу; `except BaseException`. |
| AC-3 | частично — см. В2 | Границы `<=` у `recorded_before` (10:05:00, 10:08:00) и у `read_before` (прямой `merge_ci_due` в 10:06:30); частота держится процессом или соединением; возраст от `last_read_at` вместо `recorded_at` (10:30:00 → не «late»); алерт на зелёном; алерт без проверки `True` (гонка D); повтор исхода; повтор журнала у A; нет `commit` перед `BEGIN IMMEDIATE` (г); нет отката (д): `in_transaction` ловит и порядок вставок «журнал первым». Не ловит: исключение на шаге строки внутри `settle` (В2). |
| AC-4 | да | `record_merge` только при «идёт» или только при непустой голове; у внешнего проекта; лишнее чтение; `settle` в `approve` (строка `"9" * 40` прочитана); запись раньше прежней; 8 знаков sha. |
| AC-5 | да по вызовам; сравнение вывода и журнала не задано — В1 | `settle` пропущен в начале проходов, перед финальной остановкой, в надзоре; стоит после ветви `verifying` или перед паузой опроса. |
| AC-6 | manual | Чтение цвета в существующих тестах слияния и `auto`; дочерний процесс из `settle`. |
| AC-7 | да | Таблица только в `SCHEMA` или только в `migrate`; правка существующего теста. Сравнение по `type, name` не краснит верный код при удалённой из середины `verify_marks`. |

Красная фаза: первое утверждение каждого теста — `find_spec`/`hasattr`, поэтому на базе тест падает `AssertionError`. Рекурсии, порождения процессов и меняющих команд против настоящего репозитория в формах критериев нет. В AC-4 настоящий git идёт только в песочнице по образцу `MergeEnv.setup` (`tests/test_01m6trm2ekzjv2fxp6c5yne9fc_main_ci_wait.py:105-149`, bare `origin` песочницы).

Поверхность решения: у AC-1 и AC-2 строки есть. У AC-3 названо, почему её нет; AC-4 и AC-5 — критерии подключения; AC-6 и AC-7 — факты задачи. Долгоживущий файл не обходит `tests/` и не запускает pytest; полный прогон 38 файлов вынесен в manual-критерий AC-6.

**В1 (AC-5, сравнение «вывод и журнал совпадают с прогоном без подмены»).** Буквальное равенство двух прогонов на верном коде недостижимо, а нормализацию критерий не задаёт:
- `runner` печатает абсолютный путь лога под корнем песочницы (`orchestrator/runner.py:1910`) и пишет его же в `detail` записи «agent run started» (`orchestrator/runner.py:1913-1917`);
- путь содержит id задачи (`orchestrator/agent_log.py:97-103`), а строки вывода начинаются с `[<id>]`.

Два прогона — это либо две задачи в одной песочнице (разные id и имена логов), либо две песочницы (разные корни). Автор тестов будет вынужден сам выбрать, что выбрасывать из сравнения. Слишком широкая нормализация теряет мутацию «подключение печатает или пишет запись», слишком узкая краснит верный код. Критерий должен назвать, как сопоставляются прогоны, чтобы различие могло дать только подключение `settle`.

**В2 (AC-3 (в), требование 7 «любое исключение внутри перехватывается»).** Сбой проверен только у `store.merge_ci_due` (OperationalError, `KeyboardInterrupt`) и у пары `merge_ci_due` + `raise_alert`. Ни один вход не бросает исключение на шаге строки: в `store.merge_ci_late`, `store.merge_ci_finish` или в `alerts.raise_alert` вида `incident`. Поэтому проходит правдоподобная ошибочная реализация: `try/except` стоит только вокруг `merge_ci_due`, а цикл по строкам не защищён, и исключение из `merge_ci_finish` (например, `database is locked`) роняет `settle`, а с ним весь проход `auto` или надзора. Проходит и `except BaseException` внутри цикла: `KeyboardInterrupt` с шага строки не проверяется. Критерию нужен вход, где исключение возникает после выбора строк — на записи исхода или поднятии `incident`, — и утверждения «без исключения, `warning`, строка без исхода».

## Зоны

Зоны SPEC — `orchestrator/merge_ci.py`, `store.py`, `schema.py`, `fsm_merge_gate.py`, `auto.py`, `tests/test_merge_ci.py`. Они покрывают всё, что меняют требования 1–9. Карта `docs/codebase-map.md` входит в `config.COMMON_ZONES` (`orchestrator/config.py:1000`).

Защищённых путей задача не трогает. Манифесты долгоживущих файлов лежат в `tasks/<id>/acceptance_tests/` (`orchestrator/advance_gates/acceptance.py:38`, `:64`), поэтому AC-7 («существующие `tests/` не тронуты») правке манифестов не мешает. Песочница ролей не расширяется. Модуль счётчика AC-6 кладётся в документы задачи вне `acceptance_tests/` — это не код ветки.

## Матрица неослабления

| Что меняется | Какое свойство сейчас держит (тест, гейт, лимит, проверка — файл:строка) | Остаётся ли свойство после изменения | Чем покрыто после (тест файл:строка) или «не покрыто» | Решение |
|---|---|---|---|---|
| `_await_main_ci` + `record_merge` | Одно чтение без пауз после мержа — `tests/test_01m6trm2ekzjv2fxp6c5yne9fc_main_ci_wait.py:282`, `:475` | да: `record_merge` цвета не читает | те же тесты; AC-4 (чтение ровно одно, `"9" * 40` не прочитан) | остаётся |
| то же | Запись «не дождался» по отбору `action ==` — `tests/test_main_ci_line.py:320-327` | да: новое действие — другая строка | тот же тест | остаётся |
| то же | Досылка до опроса CI main — `tests/test_01m5rwnjezt6ya2vp7jk6f3rxs_one_push_per_command.py:733` | да: `send_pending` первым (`fsm_merge_gate.py:770`), новый вызов — после | тот же тест | остаётся |
| то же | Отбор `startswith("CI main после мержа |")` — `tests/test_01m3sf7dpfgez7vyeggxgtx49e_main_ci.py:803`; `assertIn` действия — `tests/test_01m4s24ebvb72b8wyj3jy96y0e_merge_reference.py:492` | да: новое действие начинается с «CI main после мержа:» | те же тесты | остаётся |
| то же, внешний проект | Нет записи «CI main после мержа» у `target-human` — `tests/test_01m5xz9z68xe2ekpdhycak25kf_mr_delivery.py:896` (подстрока) | да: `record_merge` только у пульта, после раннего выхода `:771-772` | тот же тест; AC-4 (внешний контекст) | остаётся |
| `SCHEMA`/`migrate` | Свежая и догнанная схема равны — `tests/test_01m5tbfcvfnn95bhh0e9c6kbkb_migration.py:71-73`, `tests/test_01m5tbbdfs6dwqy6ms263t1kpy_migration.py:86-88` (по `type, name`) | да: литерал в обоих местах | те же тесты; AC-7 | остаётся |
| `_auto_cycle`, `_supervise` + `settle` | Счёт чтений цвета и конечные перечни подмены в тестах слияния и `auto` | да при пустой таблице или строках моложе 300 с; часы подменены только в `verify_flow`, `mr_sync`, `external_refs`, `mr_sync_units` — у последних двух `auto` нет | AC-6 (manual, 38 файлов) | остаётся |
| то же | Стоп-кран волны, `_refuse_if_main_red`, `pin-update`, `doctor main-ci` | да: не меняются; новый источник алерта они не читают (`runner.py:61`, `doctor/auto_ack.py:39`) | существующие тесты | остаётся |

Строк «не покрыто» нет. Ни один существующий тест по коду не ломается, поэтому мандат на правку тестов не нужен. Раздела «Меняемое поведение» в SPEC нет, и он не нужен: ожидания существующих тестов не меняются.

## Пути обхода гейтов

- Атомарность «выбор и отметка» в `merge_ci_due` критерий не проверяет. По решению №1.5 её держит ревью по коду; это принятая граница, не отклонение.
- Лазейка В2: защитить только `merge_ci_due`. AC-3 буквально выполнен, а смысл требования 7 («доведение не роняет `auto`») не выполнен.
- Лазейка В1: нормализация вывода и журнала в AC-5 на усмотрение автора тестов может выбросить всё, что отличает прогоны, и тогда строка «Ловит мутацию: подключение меняет вывод или журнал» становится пустой.
- Счётчик AC-6 подменяет `read_colour` только в процессе pytest. Среди 38 файлов дочерние `artel.py` запускают только `suite-run` (`tests/test_01m46d5t8sz9d6s34tzfx8s46v_full_suite_lock.py:423`, `tests/test_01m48wre8bhfdy011q0hqgq91b_full_suite_limit_runs.py:679`), без `auto` и слияния. Обхода сегодня нет.

## Вердикт

**concerns.** Отклонений два, оба снимаются уточнением критериев на гейте:

1. **В1** — SPEC.md, AC-5, фраза «Вывод совпадает с прогоном без подмены; журнал задачи — тоже». В выводе и в `detail` записи «agent run started» стоят путь лога под корнем песочницы и id задачи (`orchestrator/runner.py:1910`, `:1913-1917`; `orchestrator/agent_log.py:97-103`). Буквальное равенство двух прогонов на верном коде недостижимо, а способ сопоставления не задан. Критерий должен назвать его так, чтобы различие давало только подключение `settle`.
2. **В2** — SPEC.md, AC-3 (в), к требованию 7. Перехват исключений проверен только у `store.merge_ci_due`. Реализация, где исключение из `merge_ci_finish`, `merge_ci_late` или `raise_alert` вида `incident` уходит из `settle` наружу (или где в цикле стоит `except BaseException`), проходит критерий. Нужен вход со сбоем после выбора строк.

Остальное — адреса кода, утверждения об SQLite, перечень AC-6 и красная фаза разовых тестов — проверено по коду и опытом и подтвердилось.
