---
task: 01M8RJA4KVBFVN2KKTYK71ZBM3
type: spec_audit
author_role: spec_auditor
status: ready
verdict: concerns
signals: в) пути-признаки (тесты): tests/, tests/test_01m45fk56dwmnbrka1vwm12h19_merge_gate.py, tests/test_01m4jn2edqp8q3wvyk0ts95zvc_network_address.py, tests/test_01m4p4zp37wv81410ytzhkqc8d_preflight.py, tests/test_01m4s0k2mjrmvmqwkatame3rhr_knowledge_command.py, tests/test_01m4s0k2mjrmvmqwkatame3rhr_knowledge_journal.py, tests/test_01m4x4wfb01a18x6srs0jf3g2y_delivery_preserved.py, tests/test_01m5aqh8m2dkbv30nby86j34a7_fail_to_pass.py, tests/test_01m5k11k3vv23vk177ywmwkj14_kill_reason.py, tests/test_01m5mvsp9yw0dya4yq1ksg0ahf_test_lint.py, tests/test_01m70ryn0gmsvjrfk5y96n8mwp_wait_lock_clock.py, tests/test_01m8rja4kvbfvn2kktyk71zbm3_*.py, tests/test_full_suite_reuse.py, tests/test_invariants.py, tests/test_kill_live_cycle_refusal.py, tests/test_merge_gate_ci_wait.py, tests/test_plan_appendix.py, tests/test_suite_lock.py, tests/test_suite_run_deferred_journal.py, tests/test_test_integrity_gate.py; в) пути-признаки (гейты): orchestrator/advance_gates/_base.py, orchestrator/advance_gates/test_form.py, orchestrator/advance_gates/tests_writing.py, orchestrator/fsm_merge_gate.py; в) защищённые пути: docs/adr/0033-test-suite-rules.md, skills/coding-standards.md, tests/test_invariants.py; д) ТЗ ссылается на ADR: ADR-0033.
spec_sha: 8c782929dd0f589b8d5a608d2a69a0f87c22c16d
schema_version: 5
---

# SPEC-AUDIT: гейт формы и сетевых адресов на гейте мержа; снятие постоянных тестов о тестах

Четвёртый визит аудита. Проверяется редакция SPEC после третьего решения
Оператора на гейте SPEC (решение 1 по К3 прошлого аудита). Прошлый визит
проверял spec_sha aa5b98c1…. Дифф редакций в ссылке документов
(`9994b783f..e474bbf8f`) меняет только AC-4 и добавляет пункт «Третье решение»
в «Материалы»; остальной текст SPEC тот же, и выводы прошлого визита по нему
остаются в силе (ниже — повторно сверены с кодом на голове 86a1d95df).

## ТЗ и SPEC
Требования 1–8 SPEC совпадают с ТЗ «Требуется» 1–8. Требование 9 повторяет
абзац ТЗ «Критерии приёмки» с уточнением по решению №1.2. AC-1…AC-9
совпадают с ТЗ, расхождения внесены решениями Оператора. Мандат ТЗ перенесён в
«Материалы», «Не входит» ТЗ — в «Не входит» SPEC.

Как решения Оператора отражены в SPEC:
- №1.1 (`tests/test_full_suite_reuse.py`) — в `zones`, требовании 6, AC-9 и
  перечне мандата «Материалов».
- №1.2 (AC-7 и AC-9 — планка «разовый» и `mutation-run`) — требование 9, AC-7,
  AC-9.
- №1.3 (порядок «сетевые адреса — форма» через `_run_gates`) — требование 3,
  AC-3, AC-4.
- №1.4 (признак второй половины AC-8) — AC-8.
- №2.1 (обёртка гейта; одна запись журнала, её пишет каркас; без совета
  `advance` на гейте мержа):
  - требование 3, последний абзац — обёртка на находке;
  - требование 4 — приём при сбое git, одна запись каркаса, строка каркаса
    печатается в дополнение к строке действия;
  - AC-3 — «вывод не содержит «повтори artel.py advance»»;
  - AC-4 — «ровно одна новая запись журнала, и её действие — …», без совета
    `advance`, мутация «две записи журнала или совет `advance`».
- №3.1 (случаи сбоя git задаются поведенчески подменами `gitcmd`, без подмены
  имён гейтов; форма импорта — на выбор разработчика) — AC-4, случаи (а)–(г),
  мутация «сбой git одного гейта не отличается от сбоя другого», пункт
  «Материалов». Решение снимает К3 прошлого аудита.

  ТЗ (AC-4) называло случай «гейт сетевых адресов (подменой) отказал»; SPEC
  заменил его случаем (в) — подменой `show` на голове ветки — по решению
  №3.1. Это уточнение способа, а не потеря требования: исход тот же (отказ
  сетевого гейта с суффиксом «— git не ответил»).

  Решение №2.1 называет строки подсказки сетевого гейта `:229-230`. SPEC
  поправил их на `:231-232` и прямо это оговорил («Материалы»). Это верно по
  коду (ниже).

Сверх ТЗ и решений в SPEC требований нет. Строка каркаса «переход отклонён:
<деталь>» на гейте мержа при сбое git — прямое следствие решения №1.3, а
SPEC явно оставляет её в выводе (требование 4). Отклонением не считаю.

Мандата (ANSWER-n со строкой мандата) в каталоге документов по-прежнему нет
(в каталоге и в `refs/artifacts/01M8RJA4KVBFVN2KKTYK71ZBM3` — только TZ, SPEC,
SPEC-AUDIT, PASSPORT и записки). Решения №2 и №3 говорят, что пункт К2
закроет ответ Оператора при одобрении SPEC.
По скилу аудита решение гейта мандатов не создаёт, поэтому К2 остаётся
пунктом вердикта.

## Факты против кода
Проверено по рабочему каталогу (голова 86a1d95df):
- `orchestrator/fsm_merge_gate.py`:
  - тело `_cmd_approve_merge_gate` — `:1486`;
  - вызовы: `_test_integrity_diff_gate` — `:1568`,
    `_ensure_branch_head_published` — `:1570`, `_perform_carpentry_merge` —
    `:1583`;
  - `_approve_for_project_people` — `:1630`, маршрут к нему уходит раньше
    (`:1562`), до гейтов артели;
  - `_ensure_branch_head_published` (`:730-753`): одна запись журнала,
    печать, `"refused"`;
  - `_test_integrity_diff_gate` — `:126`, перечень маршрутов — `:130-133`.

  Всё подтверждено.
- `orchestrator/advance_gates/_base.py:21-39` `_run_gates`:
  - первый отказ останавливает цепочку;
  - на отказе каркас пишет одну запись `store.journal(..., refusal.action,
    refusal.detail)`, печатает `[<id>] переход отклонён: <detail>`, а
    `дальше: <hint>` — только при непустой подсказке (`:34-37`).

  Утверждение решения №2.1 о каркасе верно. Обёртка, которая отдаёт
  `GateRefusal(<действие требования 4>, <деталь>, "")`, даёт ровно одну
  запись и не печатает подсказку. Значит, требование 4 выполнимо буквально.
- Подсказки:
  - сбой git — `orchestrator/advance_gates/test_form.py:77-78` и
    `orchestrator/advance_gates/tests_writing.py:231-232` (не `:229-230`, как
    сказано в решении №2.1; SPEC это оговорил);
  - находка — `test_form.py:56-64` (совет `advance` — `:63-64`) и
    `tests_writing.py:257-258`.

  Детали отказов обоих гейтов совета `advance` не содержат
  (`test_form.py:81-83`, `:110-112`; `tests_writing.py:237-240`, `:249-252`,
  `:259`). Поэтому «вывод не содержит «повтори artel.py advance»» в AC-3 и
  AC-4 выполним при пустой подсказке обёртки.
- Действия отказов:
  - сбой git — `test_form.py:23` и `tests_writing.py:210-211`, оба
    оканчиваются на «— git не ответил»;
  - находка — `test_form.py:22` «переход отклонён: форма тестов» и
    `tests_writing.py:208` «переход отклонён».

  Различение по суффиксу (требование 4) однозначно.
- Эскалация и возврат в `in_dev`. `store.set_state` (`orchestrator/store.py:1274-1344`)
  при обычной эскалации не пишет `escalated_from`: его пишет только
  `_escalate_on_moved_ref` (`:1378`). `approve` из `escalated` берёт
  `t["escalated_from"] or "in_dev"` (`orchestrator/fsm.py:1877`). Требование 3
  выполнимо тем же приёмом, что у `merge_gate_escalates`
  (`orchestrator/advance_gates/test_integrity.py:1817-1847`). `set_state`
  печатает только `[<id>] -> escalated  (<деталь>)` (`store.py:1365`), совета
  `advance` там нет.
- Утверждения решения №3.1 и нового AC-4:
  - `orchestrator/advance_gates/tests_writing.py:247` — гейт сетевых адресов
    читает только голову (`gitcmd.show(branch, rel, …)`), базу не читает.
    Подтверждено.
  - `orchestrator/advance_gates/test_form.py:96` читает голову, `:102` —
    базу изменённого файла (`gitcmd.show(base, base_path, …)`, `base_path`
    есть только у изменённого/переименованного файла через `_pair`).
    Подтверждено.
  - `orchestrator/fsm_merge_gate.py:37-38` — импорт модулем и `from …
    import`. Подтверждено.
  - Случаи (а)/(б): сетевой гейт на `diff_base`/`diff_name_status` = `None`
    отдаёт `NETWORK_ADDRESS_GIT_ACTION` с деталью «… проверка сетевых адресов
    tests/ невозможна» (`tests_writing.py:237-240`) — гейт формы не вызывается,
    `diff_base` вызван один раз. Верно.
  - Случай (в): отказ `show` на голове — `tests_writing.py:248-252`, деталь
    называет проверку сетевых адресов. Верно.
  - Случай (г): сетевой гейт проходит (голова читается, адреса нет); гейт формы
    зовёт `diff_base` второй раз, голову читает, базу — нет: деталь «<путь> не
    прочитан в базе <base> … проверка формы tests/ невозможна»
    (`test_form.py:80-83`, `:104-105`). Верно.
  - Подмена `show` «по ревизии» различима: голова — имя ветки (`t["branch"]`),
    база — значение, которое вернула подменённая `diff_base`.
  - Красная фаза AC-4 работает только на подменах `gitcmd`, без настоящего
    git и без порождения процессов — безопасна.
- `orchestrator/store.py:1515` — `conn.execute` в `resolve_task_id`, который
  `get_task` (`:1522`) зовёт первым. Значит, `AttributeError` на `object()`
  возникает там, как и сказано (решение №1.1).
- `docs/adr/0033-test-suite-rules.md:31-32`, `tests/test_full_suite_reuse.py:60-91`
  (подмены — `:65-80`) прошлый визит подтвердил, с тех пор не менялись.
- `origin/main` (74e45265) ушёл вперёд от головы ветки:
  - `orchestrator/advance_gates/tests_writing.py` сдвинулся на +2 строки
    (`_network_address_gate` — `:216`, подсказки — `:233`, `:259`);
  - `orchestrator/fsm_merge_gate.py`, `_base.py`, `test_form.py`, `gitcmd.py`
    не менялись; в `_network_address_gate` на `origin/main` чтение головы —
    `:249`, поведение то же (сверено этим визитом).

  Номера строк SPEC верны для головы ветки (ТЗ адресует 86a1d95d). Это не
  отклонение, а сведение для разработчика после подтяжки `main`.

## Проверяемость критериев

| Критерий | Проверяем | Ловимая мутация |
|---|---|---|
| AC-1 | да | `form_gate` не вызван; проверяется весь файл (пауза в неизменённой функции даёт находку); находка без `set_state(escalated)`. Красная фаза — `AttributeError` на отсутствующей функции, безопасно |
| AC-2 | да | `_network_address_gate` не вызван; `127.0.0.1` принят за находку. Адрес собирается по частям |
| AC-3 | да | метка подменённой `form_findings`/`guard.network_address_errors_from_files` не доходит до детали (значит, копия правил); порядок перевёрнут; второй гейт вызван после отказа первого; подсказка гейта передана каркасу и печатается совет `advance` |
| AC-4 | да | сбой git пропущен (`False`); сбой git эскалирует; отказ без записи журнала; вторая запись (действие гейта плюс действие требования 4); печать совета `advance`; порядок перевёрнут (в (а)–(в) `diff_base` вызван дважды); после отказа первого вызван второй; деталь не отличает гейт (в (г) нет «проверка формы» и пути базы). Подмены только `gitcmd` — устройство (форма импорта) не навязано. Красная фаза — подмены в памяти, безопасна |
| AC-5 | да, слабо | условия артели и канарейки живут в гейтах вне зон. В зоне задачи ловится подмена строки задачи. Отклонением не считаю (как и в прошлых визитах) |
| AC-6 | да | вызов снят или стоит после `_perform_carpentry_merge`; сквозной сценарий — `origin` песочницы не сдвинулся. Красная фаза мержит в `origin` песочницы, безопасно |
| AC-7 | да | префиксное сравнение хоста краснит `test_ac6`; пустой ответ правила краснит `test_ac7`; `reason=None` краснит `test_ac16`. Канал — `mutation-run` и планка «разовый» |
| AC-8 | да | гейтам передан `t` тела (`KeyError: 'is_canary'`); на чистой ветке маршрут обрывается, подменённая `_ensure_branch_head_published` не вызвана |
| AC-9 | да | подмена новой проверки в девяти тестах; правка утверждений; без подмены в `test_full_suite_reuse` тест краснеет |

ADR-0032: строки «Поверхность решения» нет, но абзац перед AC-1 объясняет
почему. Форма соблюдена.

**К3 прошлого аудита снят** решением №3.1: AC-4 теперь задаёт оба сбоя git
только подменами `gitcmd` (`diff_base`, `diff_name_status`, `show` по
ревизии), без подмены имён гейтов. Форма импорта гейтов в
`orchestrator/fsm_merge_gate.py` (`:37-38`, оба стиля) тестом не навязывается.
Подмены AC-3 тоже не зависят от неё: `form_gate` зовёт `form_findings`
глобалом своего модуля (`test_form.py:107`), сетевой гейт — атрибутом модуля
`guard` (`tests_writing.py:254`, `from scripts import guard`, `:8`), так что
подмена `test_form.form_findings` и `scripts.guard.network_address_errors_from_files`
срабатывает при любом импорте гейтов в модуле гейта мержа.

Новых отклонений по проверяемости нет.

## Зоны
- В `zones` есть:
  - `orchestrator/fsm_merge_gate.py`;
  - `docs/codebase-map.md`;
  - новые `tests/test_01m8rja4kvbfvn2kktyk71zbm3_*.py`;
  - шесть правленых файлов (вместе с `tests/test_full_suite_reuse.py`);
  - два удаляемых файла.

  Обёртка гейтов (решение №2.1) живёт в `orchestrator/fsm_merge_gate.py`.
  Каркас `_run_gates` и гейты только вызываются, правка им не нужна. Зоны
  покрывают требования 1–9.
- `skills/coding-standards.md` — защищённый путь (`orchestrator/config.py:861-867`),
  меняется только приложением PLAN (требование 7). Песочница ролей не
  расширяется.
- Планка AC-7 и AC-9 и патчи `mutation-run` — в документах задачи. Верно.

## Матрица неослабления

| Что меняется | Какое свойство сейчас держит (тест, гейт, лимит, проверка — файл:строка) | Остаётся ли свойство после изменения | Чем покрыто после (тест файл:строка) или «не покрыто» | Решение |
|---|---|---|---|---|
| Удаление `test_ac8_exceptions_list_not_read` + `exception_keys` + `Path` | гейт формы не читает `_EXCEPTIONS` (`tests/test_01m5mvsp9yw0dya4yq1ksg0ahf_test_lint.py:297-338`) | после коммита Оператора перечня нет, свойство теряет предмет | `form_findings` зовёт guard без перечня (`orchestrator/advance_gates/test_form.py:34-53`) | мандат (К2) |
| Сужение `test_ac6`/`test_ac7` | guard и инвариант 35 согласованы (`tests/test_01m4jn2edqp8q3wvyk0ts95zvc_network_address.py:93-105, :185-244`) | правило guard — да; согласие с инвариантом теряет предмет | половина про guard в тех же методах; AC-7; гейт `in_dev` (`tests_writing.py:214`) и новый шаг гейта мержа (AC-2) | мандат (К2) |
| Удаление `tests/test_01m4x4wfb01a18x6srs0jf3g2y_delivery_preserved.py` | исполнение `DeferredJournalTest`, `DeliveryLimitTest`, метода knowledge_command | да | сами тесты в наборе, гейт неослабления; AC-7 | мандат (К2) |
| Удаление `test_ac18_preflight_sentinel_green_unchanged` | исполнение `tests/test_01m4p4zp37wv81410ytzhkqc8d_preflight.py:1079` | да | сам тест в наборе | мандат (К2) |
| Сужение `test_ac16_reason_kwarg_only_with_the_flag` | исполнение `KillDispatchYesFlagTest` (`tests/test_01m5k11k3vv23vk177ywmwkj14_kill_reason.py:432-440`) | да | `tests/test_kill_live_cycle_refusal.py::KillDispatchYesFlagTest` в наборе; проверки диспетчера `:421-430`; AC-7 | мандат (К2) |
| Удаление `tests/test_01m70ryn0gmsvjrfk5y96n8mwp_wait_lock_clock.py` | сила `tests/test_suite_lock.py:77` мутациями | при приёмке (ADR-0033 п.14) | `WaitAcquireTest` в наборе; `mutation-run` | мандат (К2) |
| `setUp` девяти тестов `tests/test_merge_gate_ci_wait.py` | цикл гейта мержа: moved/wait/потолок (`:451-640`) | да | те же методы; AC-9 | мандат (К2) |
| Перечень подмен `tests/test_full_suite_reuse.py:65-80` | `--fresh-suite` доходит до прогона приложений (`:60-91`) | да | тот же тест; AC-9 | решение №1.1 + мандат (К2) |
| Новый шаг на гейте мержа | форму и адреса `tests/` ветки в обход `in_dev → verifying` сегодня держит CI (`tests/test_invariants.py:2214`, `:2519-2530`) | да, после коммита Оператора — новым шагом | AC-1…AC-6, AC-8 | добавление |
| Фраза в `skills/coding-standards.md` | текст скила | — | — | приложение PLAN |

Тесты, которые сломаются от новой проверки:
- девять тестов `tests/test_merge_gate_ci_wait.py`;
- `tests/test_full_suite_reuse.py:60-91`.

Оба в перечне мандата.

Опыт этого визита: проверку цепочкой `_run_gates` (адреса, затем форма)
внедрил в память в `_cmd_approve_merge_gate` через `_docs_ref_unsynced`.
Тот ничем не подменён, а оба гейта получают строку из `store.get_task`.
- `tests/test_long_lived_transitions.py` (`merge_gate_body`, `:297-318`,
  подменяет шаги поимённо, новую проверку — нет): 10 passed.
- Остальные файлы, зовущие тело гейта мержа: `tests/test_artifact_ref_sync.py`,
  `test_fail_closed_on_read_failure.py`, `test_fsm_merge_gate_done_snapshot.py`,
  `test_fsm_merge_gate_remote_branch_cleanup.py`, `test_merge_queue.py`,
  `test_plan_appendix.py`, `test_repo_context.py`,
  `test_report_outcome_module.py`, `test_test_integrity_gate.py`,
  `test_01m45fk56dwmnbrka1vwm12h19_merge_gate.py`.
  - Итог: 208 passed, 1 failed. Проверка вызвана 37 раз, остановила одну
    задачу.
  - Красный тест — `tests/test_artifact_ref_sync.py:245`
    `test_synced_ref_passes_to_the_next_gate`. Это артефакт места внедрения
    (до `_protected_path_diff_gate`): тест останавливает тело гейта
    подменённым `_protected_path_diff_gate` (`:223-224`). При месте
    требования 2, после `_test_integrity_diff_gate`, тест до новой проверки
    не доходит.

  Других существующих тестов, краснеющих от новой проверки, кроме перечня
  мандата, нет.

`GateWiringTest` (`tests/test_test_integrity_gate.py:840`) проверяет только
порядок, место требования 2 его не нарушает.

## Пути обхода гейтов
- Подменить новую проверку в чужих тестах:
  - в `tests/test_merge_gate_ci_wait.py` — запрещено (требование 6, AC-9);
  - в `tests/test_full_suite_reuse.py` — прямо разрешено (решение №1.1).
- Пропустить сбой git (`False`, приём `merge_gate_escalates`) — ловит AC-4.
- Передать `t` тела — ловит AC-8.
- Скопировать правила — ловит AC-3.
- Обёртка на сбое git отдаёт `None` вместо перевода отказа — цепочка идёт
  дальше, гейт формы вызывается после сбоя адресов. Это ловит AC-4 («в случае
  отказа гейта сетевых адресов гейт формы не вызван»).
- Обёртка различает находку и сбой не по суффиксу «— git не ответил», а по
  виду гейта. Сетевой гейт на находке даёт голое «переход отклонён»
  (`tests_writing.py:208`); ошибка разбора отправит находку в отказ без
  эскалации. AC-3 (подмена guard, ждут эскалацию) это ловит.
- Обёртка сама «предпроверяет» git (свой вызов `diff_base` до гейтов) — это
  разбор диффа вне гейтов (требование 1) и в случаях (а)–(в) AC-4 даёт два
  вызова `diff_base` вместо одного; ловит AC-4.
- Обёртка подменяет деталь гейта общей фразой — в случае (г) деталь не
  называет проверку формы и путь базы; ловит AC-4.

## Вердикт
**concerns.** К3 прошлого аудита снят решением №3.1: AC-4 задаёт случаи сбоя
git поведенчески, подменами `gitcmd`; утверждения решения сверены с кодом
(`orchestrator/advance_gates/tests_writing.py:247`,
`orchestrator/advance_gates/test_form.py:96`, `:102`,
`orchestrator/fsm_merge_gate.py:37-38`) и верны; ожидаемые детали случаев
(а)–(г) и счёт вызовов `diff_base` совпадают с кодом гейтов. Новых отклонений
в изменённом AC-4 нет. Остаётся один пункт, решаемый Оператором на гейте:

1. **К2 (мандат).** Строки мандата Оператора (ANSWER-n) на позиции перечня
   «Материалов» SPEC нет: в каталоге документов и в
   `refs/artifacts/01M8RJA4KVBFVN2KKTYK71ZBM3` ANSWER-файлов нет. Позиции —
   требования 5–6 и `tests/test_full_suite_reuse.py` (решение №1.1). По
   решениям №2 и №3 К2 закрывает ответ Оператора при одобрении SPEC. До этого
   удаление, сужение и правка тестов остаются отклонением, а разработка этих
   правок не начинается.

Для сведения, не отклонение SPEC: `origin/main` (74e45265) сдвинул
`orchestrator/advance_gates/tests_writing.py` на +2 строки (`show` головы в
сетевом гейте — `:249`), поведение гейта то же. Ссылки SPEC верны для головы
ветки 86a1d95d.
