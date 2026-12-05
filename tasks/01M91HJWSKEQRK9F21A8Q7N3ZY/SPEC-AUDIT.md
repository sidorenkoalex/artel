---
task: 01M91HJWSKEQRK9F21A8Q7N3ZY
type: spec_audit
author_role: spec_auditor
status: ready
verdict: concerns
signals: "в) пути-признаки (тесты): tests/, tests/fixtures.py, tests/test_01m3sx69e8p64d77j1xthmhe40_observation.py, tests/test_01m3xtf1cebxt4j7p0ekg5j342_plan_escalation_marker.py, tests/test_01m3xtf5506gf43hd51ece230t_role_refusal.py, tests/test_01m443hv9sjyvyqthjsq87qv68_merge_gate_applied.py, tests/test_01m44enw1b73z80pr73hp1c9cg_answer_args_no_answer.py, tests/test_01m44ep0d47f498tee08mngbyt_merge_gate_merge_after.py, tests/test_01m45fk56dwmnbrka1vwm12h19_merge_gate.py, tests/test_01m46c776szemypbqgpnjn1txy_appendix_gates.py, tests/test_01m46d5t8sz9d6s34tzfx8s46v_full_suite_lock.py, tests/test_01m484rnv3qbdy3b0m16j916zp_external_flow.py, tests/test_01m48wre8bhfdy011q0hqgq91b_full_suite_limit_runs.py, tests/test_01m4jd3srn66sd6bm63xaghb11_merge_gate_in_base.py, tests/test_01m4jmmh70nwjg72g422bfy1kc_postmerge_map_interpreter.py, tests/test_01m4kaymw2yrfb7g0442wfvsha_answer_in_dev_gate.py, tests/test_01m4mqagrwmwr0gfdm9086p3td_spec_audit_flow.py, tests/test_01m52eehsrd93wmphwb5vjyrkd_profile_callers.py, tests/test_01m5t19041xe2kb6a52f0at0nf_wrapper_gates.py, tests/test_01m5wcxbm7wcmrwcbwnchmar3t_gitlab_forge.py, tests/test_01m5wdb7jy0vjghvkcaba2qc5t_rewrite_flow.py, tests/test_01m5xz9z68xe2ekpdhycak25kf_mr_delivery.py, tests/test_01m6ab4ve2r0q2v5d4mmjgngh7_mr_sync.py, tests/test_01m6f3dkm3kb2jymd0j50yrbpe_verify_flow.py, tests/test_01m6hvpmyy2q56jz64kd28ftwk_epic_restart.py, tests/test_01m6m1799ycy5hxmhhd71shjet_github_mr_gate.py, tests/test_01m6n7cykdamakenx60cbk7vqx_people_flow.py, tests/test_01m6trm2ekzjv2fxp6c5yne9fc_main_ci_wait.py, tests/test_01m8rja4kvbfvn2kktyk71zbm3_merge_route.py, tests/test_01m8sy8bhp1ze2mdbvdpczab82_merge_gate.py, tests/test_analyst_role.py, tests/test_auto_cycle.py, tests/test_auto_escalated_return_rework_gate.py, tests/test_canary.py, tests/test_fsm_merge_gate_remote_branch_cleanup.py, tests/test_git_fixation.py, tests/test_main_ci_line.py, tests/test_merge_ci.py, tests/test_merge_outcome_module.py, tests/test_pull_conflict_marker_states.py, tests/test_stall_alerts.py; в) пути-признаки (гейты): orchestrator/fsm_merge_gate.py; г) budget_usd 55 ≥ 45; д) ТЗ ссылается на ADR: ADR-0003, ADR-0007, ADR-0031, ADR-0033."
spec_sha: b590dd5ebc1a8fa16ec11cd5e2ae0488f5532128
schema_version: 5
---

# SPEC-AUDIT: окончательный цвет CI main после слияния (круг 5)

Проверена редакция b590dd5e. Против прошлой (395d70d8, аудит 4) она
отличается только AC-5 и двумя пунктами «Не входит»/«Материалы». Дифф:
`git diff 3126ddb76 19ba7babb -- tasks/01M91HJWSKEQRK9F21A8Q7N3ZY/SPEC.md`.
Остальное заново сверено с кодом базы ветки `bb55033f2`.

## ТЗ и SPEC
- Требования 1–10 ТЗ отражены в требованиях 1–10 SPEC. Уточнения
  (`Exception` вместо «любого исключения», подмена `main_line_status`
  в строке E, 38 файлов в AC-6 вместо 36, откат транзакции при
  исключении) приняты решениями гейта №1.5 и №2.5.
- ANSWER-1 (вариант A, вызов `record_merge` при любом исходе первого
  чтения) отражён в требовании 8 (SPEC.md:126-133) и в пяти состояниях
  AC-4.
- Третье решение гейта (В1) отражено в AC-5: заглушка `settle` с меткой
  (SPEC.md:425-441), сравнение прогонов снято. Мутация «запись о вызове
  постоянным текстом» перенесена в «Не входит» (SPEC.md:606-608), как
  велит решение. В2 аудита 4 Оператор перенёс в чек-лист приёмки
  `ACCEPT-MUTATIONS-maincolour.md`, поэтому снова не поднимается.
- Требований сверх ТЗ и решений нет.

## Факты против кода
Все адреса подтверждены на `bb55033f2`:
- `fsm_merge_gate.py`: :64 (`MAIN_CI_AFTER_MERGE_ACTION`), :761
  (`_await_main_ci`), ветки первого чтения :773-785, :1661 (`final_sha`).
- `auto.py`: :1096 (`_auto_cycle`), цикл :1138, ветвь `verifying`
  :1156-1163, финальная остановка :1198. `_supervise` :1753; проверка
  остановки :1764 идёт после `get_epic` :1763; idle :1772; `_epic_sleep`
  :1786. Глобальный флаг `_epic_stop_requested` :1271, сон :1288-1299.
- `store.py`: :37 (`now`), :180, :577, :1662.
- `schema.py`: :201, :209, :364.
- `ci.py`: :30, :1677 (`MAIN_GREEN = "green"`), :1850.
- `alerts.py`: :93, :105 (дедупликация), :290.
- `config.py:258` (`ACCEPTANCE_TIMEOUT_SEC = 300`).

Входы нового AC-5 исполнимы по коду:
- Открытый эпик без задач даёт `idle` (:1772) и не завершает надзор.
- Заглушка `_epic_sleep`, взводящая `_epic_stop_requested`, останавливает
  надзор на :1764 следующего опроса. Имена ищутся в глобалах модуля,
  поэтому `monkeypatch.setattr(auto, …)` действует.
- Вход `verifying` с заглушкой `_advance_verifying_poll`, возвращающей
  `True`, выходит через :1158, мимо финальной остановки. Ровно один
  вызов `settle` верен.

Утверждения о SQLite (ABORT оставляет транзакцию открытой) проверены
опытом в аудите 4 и в этой редакции не менялись.

## Проверяемость критериев

| Критерий | Проверяем | Ловимая мутация |
|---|---|---|
| AC-1 | да | `<` против `<=` на 1800/1799; «timeout» после одного чтения (1800, 0 → «late»); неизвестный цвет как зелёный (`MAIN_UNKNOWN`, 4000); красный ждёт предела; значения констант. До кода — провал `find_spec`. |
| AC-2 | да | 8 знаков sha (сравнение целиком); «30 мин» литералом (подмена на 3600); `read_colour` читает чужой sha (заглушка отвечает только на свой); исключение уходит наружу; `except BaseException`. |
| AC-3 | да | Границы `<=` у `recorded_before`/`read_before`; частота в процессе, а не в таблице (новое соединение, «другой процесс»); алерт без `True` от `finish` (гонка D); повторная запись журнала; нет `commit` перед `BEGIN IMMEDIATE` в каждой из четырёх функций (г); нет отката (д); колонки `steps`; `warning`/глушение/`KeyboardInterrupt` (в). |
| AC-4 | да | `record_merge` только при «идёт» или только при непустой голове; у внешнего проекта; лишнее чтение; `settle` в `approve` (строка "9"*40). |
| AC-5 | частично | Пропуск `settle` в начале прохода, перед финальной остановкой, после ветви `verifying`, перед паузой надзора; печать или запись перечня в цикле задачи. **Не ловит** печать или запись перечня в месте вызова `_supervise` — отклонение О1. |
| AC-6 | manual | `settle` читает цвет в существующих тестах слияния и `auto`; `settle` порождает процесс. |
| AC-7 | да | Таблица только в `SCHEMA` или только в `migrate`; правка существующего теста. Сравнение без порядка `rowid`. |

Красная фаза. AC-1–AC-3 первым утверждением проверяют `find_spec`, AC-4
и AC-5 тоже, AC-7 — `hasattr(schema, …)`. До кода каждый падает
`AssertionError`. Рекурсии, порождения процессов и меняющих команд против
настоящего репозитория нет: AC-4 строит песочницу с bare `origin` по
образцу `MergeEnv.setup`. Раздел «Зелёный с рождения» — «Нет», верно:
модуля `merge_ci` на базе нет.

У AC-1 и AC-2 есть строки поверхности. У AC-3–AC-7 отсутствие
поверхности объяснено.

## Зоны
- Зоны SPEC (`merge_ci.py`, `store.py`, `schema.py`, `fsm_merge_gate.py`,
  `auto.py`, `tests/test_merge_ci.py`) покрывают все требования.
- Регенерация `docs/codebase-map.md` разрешена `config.COMMON_ZONES`
  (`orchestrator/config.py:1000`), и AC-7 её не запрещает (проверяет
  только `orchestrator/`, `scripts/`, `tests/`).
- Защищённых путей и расширения песочницы нет.

## Матрица неослабления

| Что меняется | Какое свойство сейчас держит (тест, гейт, лимит, проверка — файл:строка) | Остаётся ли свойство после изменения | Чем покрыто после (тест файл:строка) или «не покрыто» | Решение |
|---|---|---|---|---|
| `_await_main_ci`: новый вызов `record_merge` | Одно чтение без паузы: `tests/test_01m6trm2ekzjv2fxp6c5yne9fc_main_ci_wait.py:282`, `:475` | да: новых чтений нет | те же тесты; AC-4 (одно чтение); AC-6 | остаётся |
| `_await_main_ci`: прежняя запись и вывод | отбор по «CI main после мержа» в тестах перечня AC-6 | да: новое действие начинается «CI main после мержа:» и в равенство по действию не попадает | AC-4; AC-6 | остаётся |
| `_auto_cycle` / `_supervise`: вызов `settle` | вывод и журнал цикла: `tests/test_auto_cycle.py`, `tests/test_01m6hvpmyy2q56jz64kd28ftwk_epic_restart.py` | да: пустая таблица — один запрос без записей | AC-5 (метка); AC-6 | остаётся |
| `schema`: новая таблица | тесты миграций (`tests/test_01m5tbbdfs6dwqy6ms263t1kpy_migration.py`) | да: `CREATE TABLE IF NOT EXISTS` в обоих местах | AC-7 | остаётся |
| `_refuse_if_main_red`, `pin-update`, `doctor main-ci`, стоп-кран волны | `fsm_merge_gate.py:667`, `pin.py:77`, `doctor/main_ci.py:13`, `runner.py:61` | не меняются | AC-7 (дифф только в зонах) | остаётся |

Существующие тесты не ломаются; по коду это проверено в аудите 4, и
меняемая часть SPEC их не касается. Раздела «Меняемое поведение» нет, и
он не нужен.

## Пути обхода гейтов
- О1 (см. вердикт): в `_supervise` можно печатать или журналить перечень
  `settle`, и AC-5 это пропустит.
- Лишний вызов `settle` в теле прохода основного цикла (не в начале) на
  входе «не меньше трёх раз» не ловится. Поведенчески он безвреден:
  частоту держит таблица, а пустой вызов ничего не пишет. Отклонением
  не считается.

## Вердикт
concerns — одно отклонение.

- **О1 — AC-5, проверка метки только у двух из трёх мест вызова**
  (SPEC.md:435-441, :450-458, :466-468; `orchestrator/auto.py:1761-1786`).
  - Утверждение «метки нет в выводе и в `action`/`detail` журнала»
    стоит только во входе основного цикла задачи. Этот вход покрывает
    вызов в начале прохода (`auto.py:1138`) и вызов перед финальной
    остановкой (`auto.py:1198`).
  - Вход надзора эпика (SPEC.md:450-458) утверждает только порядок
    «settle, пауза, settle». Метку в выводе `_supervise` и в журнале
    эпика (`_epic_journal`, task_id = id эпика) он не проверяет.
  - Отдельное место вызова требования 9 (`_supervise`, перед `:1764`) с
    подключением вида «печать возвращённого перечня» проходит AC-5
    зелёным.
  - Строка «Ловит мутацию: подключение печатает или пишет в журнал
    перечень settle» (SPEC.md:466-468) верна лишь для `_auto_cycle`.
  - Свойство, которое нужно критерию: отличать верное подключение в
    надзоре эпика от подключения, печатающего или журналящего
    возвращённый перечень. Вход выберет аналитик.
  - Решить может Оператор на гейте: либо распространить утверждение о
    метке на вход надзора, либо отнести эту мутацию к ревью кода, как
    мутацию «запись о вызове постоянным текстом».
