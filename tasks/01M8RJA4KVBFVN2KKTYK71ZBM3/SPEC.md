---
task: 01M8RJA4KVBFVN2KKTYK71ZBM3
type: spec
author_role: analyst
status: ready
schema_version: 5
zones: orchestrator/fsm_merge_gate.py, docs/codebase-map.md, tests/test_01m8rja4kvbfvn2kktyk71zbm3_*.py, tests/test_01m5mvsp9yw0dya4yq1ksg0ahf_test_lint.py, tests/test_01m4jn2edqp8q3wvyk0ts95zvc_network_address.py, tests/test_01m5aqh8m2dkbv30nby86j34a7_fail_to_pass.py, tests/test_01m5k11k3vv23vk177ywmwkj14_kill_reason.py, tests/test_merge_gate_ci_wait.py, tests/test_full_suite_reuse.py, tests/test_01m4x4wfb01a18x6srs0jf3g2y_delivery_preserved.py, tests/test_01m70ryn0gmsvjrfk5y96n8mwp_wait_lock_clock.py
budget_usd: 35
---

# SPEC: гейт формы и сетевых адресов на гейте мержа; снятие постоянных тестов о тестах

## Контекст
Решение Оператора 30.11.2026 (ADR-0033 п.13): постоянных тестов о тестах нет,
форму добавленных и изменённых функций `tests/` проверяет пульт. Сейчас гейт
формы тестов (`orchestrator/advance_gates/test_form.py`, `form_gate`) и гейт
сетевых адресов (`_network_address_gate`,
`orchestrator/advance_gates/tests_writing.py:214-259`) стоят только на
переходе `in_dev → verifying`. Ветка доходит до гейта мержа и в обход этого
перехода с последней головой: возврат из эскалации (`approve` в
`escalated_from`, `orchestrator/fsm.py:1877`), коммит Оператора или принятая
голова сервера (`orchestrator/fsm.py:1882`) — тот же довод уже записан у гейта
неослабления на гейте мержа (`orchestrator/fsm_merge_gate.py:126-133`). Такую
ветку сегодня ловят обходы всего дерева `tests/` в `tests/test_invariants.py`
(инвариант 35 `NoNetworkAddressesInTestsTest` и обход
`DeterministicTestsLintTest` с перечнем `_EXCEPTIONS`) через CI; коммит
Оператора после слияния этой задачи их снимет. Задача ставит оба гейта на
гейт мержа и снимает тесты, которые от снимаемого зависят или лишь
перепрогоняют чужие настоящие тесты (их свойство держит сам исполняемый тест
и гейт неослабления).

## Требования

1. На гейте мержа задачи артели, кроме канареечной, пульт проверяет ветку теми
   же гейтами формы тестов (`form_gate` модуля
   `orchestrator/advance_gates/test_form.py`) и сетевых адресов
   (`_network_address_gate` модуля `orchestrator/advance_gates/tests_writing.py`),
   что стоят на переходе `in_dev → verifying`, — вызовом этих функций, без
   копий правил и разбора диффа. Проверка — функцией модуля гейта мержа
   `orchestrator/fsm_merge_gate.py` `_test_form_diff_gate(conn, task_id, state) -> bool`
   (`True` — задача остановлена). Гейтам передаётся строка задачи из базы
   (`store.get_task(conn, task_id)`), а не аргумент `t` тела гейта мержа: в
   существующих тестах он несёт только ключ `branch`
   (`orchestrator/fsm_merge_gate.py:1522-1525`,
   `tests/test_merge_gate_ci_wait.py:640`, `tests/test_plan_appendix.py:320`).
2. Место: в теле `_cmd_approve_merge_gate` (`orchestrator/fsm_merge_gate.py:1486`)
   сразу за гейтом неослабления (`_test_integrity_diff_gate`, вызов `:1568`) и
   до публикации головы ветки (`_ensure_branch_head_published`, `:1570`),
   подтяжки `main` и попытки слияния (`_perform_carpentry_merge`, `:1583`).
   Маршрут проекта с мержем людьми (`_approve_for_project_people`, `:1630`)
   не меняется. Порядок и тексты прежних гейтов мержа не меняются.
3. Находка любого из двух гейтов — эскалация задачи из `merge_gate` с деталью,
   где есть действие гейта и его деталь (для формы — функция, строка и правило;
   для сетевых адресов — файл и адрес); слияния нет. Возврат из такой
   эскалации — в `in_dev`, как у гейта неослабления на гейте мержа.
   Порядок двух гейтов (решение Оператора 3 на гейте SPEC): сначала гейт
   сетевых адресов, затем гейт формы — цепочкой через каркас `_run_gates`
   (`orchestrator/advance_gates/_base.py:21-39`), первый отказ останавливает
   цепочку. Находка гейта сетевых адресов — эскалация по этому требованию,
   гейт формы не вызывается; сбой git гейта сетевых адресов — отказ без
   эскалации по требованию 4, гейт формы не вызывается; находка гейта формы
   после чистого гейта сетевых адресов — эскалация. Исход «находка одного и
   сбой git другого» в одном вызове невозможен.
   Сбой git и находка различаются действием отказа (решение Оператора 1 второго
   решения гейта SPEC): каждый из двух гейтов в цепочке `_run_gates` обёрнут;
   на находке обёртка сохраняет действие и деталь гейта, а его подсказку
   («повтори artel.py advance …», `orchestrator/advance_gates/test_form.py:63-64`,
   `orchestrator/advance_gates/tests_writing.py:257-258`) не передаёт — на гейте
   мержа совет `advance` не печатается.
4. Сбой git (отказ любого из двух гейтов с действием, оканчивающимся на
   «— git не ответил») — отказ без эскалации тем же приёмом, что
   `_ensure_branch_head_published` (`orchestrator/fsm_merge_gate.py:730`):
   одна запись журнала с действием
   «approve отклонён: проверка формы невозможна: git не ответил» и деталью
   гейта, строка вывода с тем же текстом, задача остаётся в `merge_gate`,
   слияния нет, возврат `True`; повторный `approve` после починки git
   проверяет ветку заново. Без находок проверка ничего не пишет в журнал и не
   печатает. Приём (решение Оператора 1 второго решения гейта SPEC): обёртка
   гейта переводит отказ сбоя git в отказ с действием «approve отклонён:
   проверка формы невозможна: git не ответил», деталью гейта и пустой
   подсказкой (подсказки гейтов о git — `orchestrator/advance_gates/test_form.py:77-78`,
   `orchestrator/advance_gates/tests_writing.py:231-232` — не печатаются);
   запись журнала пишет только каркас `_run_gates`
   (`orchestrator/advance_gates/_base.py:34-37`), одна на отказ. Строка
   каркаса «[<id>] переход отклонён: <деталь>» не заменяет строку вывода с
   текстом действия — она печатается в дополнение к ней, без второй записи
   журнала.
5. По мандату Оператора удалить тесты, зависящие от снимаемого коммитом
   Оператора или перепрогоняющие чужие настоящие тесты:
   - в `tests/test_01m5mvsp9yw0dya4yq1ksg0ahf_test_lint.py` — метод
     `LintBaseParameterTest::test_ac8_exceptions_list_not_read`, помощник
     `exception_keys` и ставший лишним импорт `Path`;
   - в `tests/test_01m4jn2edqp8q3wvyk0ts95zvc_network_address.py` — помощник
     `invariant_catches`, импорт модуля `tests/test_invariants.py`, ставшие
     лишними импорты; в `test_ac6_guard_and_invariant_agree` и
     `test_ac7_guard_sees_dns_address` — половину, сверяющую инвариант
     (проверка ответа guard с ожиданием каждого случая остаётся);
   - файлы `tests/test_01m4x4wfb01a18x6srs0jf3g2y_delivery_preserved.py` и
     `tests/test_01m70ryn0gmsvjrfk5y96n8mwp_wait_lock_clock.py` целиком;
   - метод `tests/test_01m5aqh8m2dkbv30nby86j34a7_fail_to_pass.py::Ac18BanPlacesTest::test_ac18_preflight_sentinel_green_unchanged`;
   - в `tests/test_01m5k11k3vv23vk177ywmwkj14_kill_reason.py::KillDispatchReasonTest::test_ac16_reason_kwarg_only_with_the_flag`
     — часть, исполняющую тесты `tests/test_kill_live_cycle_refusal.py`
     (проверки диспетчера остаются).
   Строки документации этих файлов, где названы снятые проверки,
   исправляются. Других правок существующих тестов, кроме требования 6, нет.
6. По мандату Оператора — правка `setUp` девяти тестов
   `tests/test_merge_gate_ci_wait.py`: `setUp` класса `MovedMainRetryInCycleTest`
   и новый `setUp` класса `FreshPathDefersToWaitLoopTest` готовят рабочий git —
   в клоне задачи песочницы коммит `main` и ветка задачи `task/t001-zadacha` без
   изменений `tests/` (допустим помощник модуля). Тела тестовых методов, их
   утверждения, подмены прежних шагов гейта и общий `setUp` класса
   `MergeGateCiWaitUnitTest` не меняются; новую проверку не подменять.
   В `tests/test_full_suite_reuse.py::MergeGateFreshSuiteTest::test_fresh_flag_reaches_appendix_suite_through_cycle`
   (решение Оператора 1 на гейте SPEC; тест подменяет поимённо каждый шаг
   тела гейта и передаёт `object()` вместо `conn`, поэтому краснеет от
   требования 1 — `store.get_task(object(), …)` даёт `AttributeError`,
   `orchestrator/store.py:1515`) — только перечень подмен
   (`tests/test_full_suite_reuse.py:65-80`): добавляется подмена
   `(fsm_merge_gate, "_test_form_diff_gate", False)`; тело теста и его
   утверждения не меняются. Подмена новой проверки здесь — штатная форма
   этого теста, а не обход.
7. Приложением к PLAN: в разделе «Тесты» `skills/coding-standards.md` снять
   фразу о перечне исключений обхода дерева (`_EXCEPTIONS` в
   `tests/test_invariants.py`), который гейт формы не читает; других правок
   файла нет (путь защищён, `orchestrator/config.py:861-867`).
8. Карта `docs/codebase-map.md` перегенерирована (`python3 scripts/codebase_map.py`).
9. Тесты критериев AC-1…AC-6 и AC-8 — в новых долгоживущих файлах задачи
   (`tests/test_01m8rja4kvbfvn2kktyk71zbm3_*.py`). AC-7 и AC-9 — не
   долгоживущие файлы, а планка приёмки задачи (`acceptance_tests/`, группа
   «разовый») и доказательство мутацией при приёмке (`mutation-run`) — по
   ADR-0033 пп.13–14 (`docs/adr/0033-test-suite-rules.md`: постоянных тестов о
   тестах нет; мутация доказывается при приёмке; решение Оператора 2 на гейте
   SPEC). Проверка требований 1–4 —
   на функции `_test_form_diff_gate` с подменами `diff_base`,
   `diff_name_status`, `show` модуля `orchestrator/gitcmd.py` по образцу
   `tests/test_test_integrity_gate.py` (класс `MergeGateTest`), без настоящей
   базы пульта и сети; маршрут целиком — на песочнице с настоящим git по
   образцу `tests/test_01m45fk56dwmnbrka1vwm12h19_merge_gate.py`. Образцы
   нарушений — строками-литералами внутри теста; сетевой адрес собирается по
   частям. Каждый новый тест несёт строку «Ловит мутацию: …».

## Критерии приёмки

Правила формы и сетевых адресов решают существующие публичные функции вне
зон задачи (`orchestrator.advance_gates.test_form.form_gate`/`form_findings`,
`scripts.guard.network_address_errors_from_files`, только чтение); критерии
AC-1…AC-6 и AC-8 — подключение этих решений к маршруту мержа (последовательность
действий с БД, журналом и git) через закрытую функцию, имя которой задаёт ТЗ
по образцу `_test_integrity_diff_gate`, поэтому строки поверхности решения у них
нет. AC-7 и AC-9 — факты задачи о правленых тестах (разовая группа планки
приёмки и `mutation-run`, требование 9), тоже без поверхности.

AC-1. Форма на гейте мержа: ветка добавила функцию с `time.sleep(1)` в
существующий файл `tests/` — `_test_form_diff_gate` возвращает `True`, задача в
`escalated`, деталь называет функцию и правило; та же ветка, где пауза — в
неизменённой функции, а добавленная функция чистая, — `False`, задача в
`merge_gate`, новых записей журнала нет. Ловит: проверка не зовёт гейт формы;
проверяется весь файл вместо изменённых функций; находка докладывается без
эскалации.

AC-2. Сетевые адреса на гейте мержа: ветка добавила файл `tests/` с адресом
`http(s)://<DNS-имя>` — `True`, задача в `escalated`, деталь называет файл и
адрес; с адресом `127.0.0.1` — `False`. Ловит: проверка сетевых адресов не
подключена к гейту мержа.

AC-3. Одна реализация: подмена `form_findings` модуля гейта формы, отдающая одну
находку-метку, даёт эскалацию с этой меткой в детали; подмена функции guard
`network_address_errors_from_files`, отдающая метку, — то же. Порядок
(требование 3): при находке гейта сетевых адресов (подменой guard) гейт формы
не вызывается — подменённая `form_findings` не вызвана, в детали нет её метки;
при чистом гейте сетевых адресов находка гейта формы даёт эскалацию. В каждом
случае находки (требование 3) деталь эскалации содержит действие и деталь
гейта, а вывод не содержит «повтори artel.py advance». Ловит:
копия правил или разбора диффа в модуле гейта мержа. Ловит мутацию: порядок
гейтов перевёрнут; после отказа первого вызывается второй; на находке на гейте
мержа печатается совет `advance`.

AC-4. Сбой git — только подменами `diff_base`, `diff_name_status` и `show`
модуля `orchestrator/gitcmd.py` (по ревизии, переданной `show`), без подмены
самих гейтов и без опоры на форму их импорта в `orchestrator/fsm_merge_gate.py`
(решение Оператора 1 третьего решения гейта SPEC). Случаи: (а) `diff_base`
вернул `None`; (б) `diff_name_status` вернул `None`; (в) сбой гейта сетевых
адресов — `show` не прочитал файл `tests/`, названный диффом, на голове ветки;
(г) сбой гейта формы — в ветке изменён (не добавлен) существующий файл `tests/`,
`show` читает его на голове ветки, но не читает в базе сравнения (гейт сетевых
адресов читает только голову ветки и проходит). В каждом случае
`_test_form_diff_gate` возвращает `True`, задача в `merge_gate` (не
`escalated`), ровно одна новая запись журнала, и её действие — «approve
отклонён: проверка формы невозможна: git не ответил» (решение Оператора 1
второго решения гейта SPEC), вывод содержит тот же текст и не содержит
«повтори artel.py advance». Деталь записи — деталь отказавшего гейта: в
случаях (а)–(в) она называет проверку сетевых адресов `tests/`, и гейт формы не
вызван — `diff_base` вызван ровно один раз; в случае (г) она называет проверку
формы `tests/` и путь, не прочитанный в базе. Затем подмены сняты, ветка
чистая — повторный вызов `False`, новых записей журнала нет. Ловит мутацию:
сбой git пропускается (`False`, ветка в обход перехода уходит в `main` без
проверки); сбой git эскалирует задачу; отказ не пишет журнал; при сбое git две
записи журнала или совет `advance` на гейте мержа; порядок гейтов перевёрнут;
после отказа первого вызывается второй; сбой git одного гейта не отличается от
сбоя другого.

AC-5. Вне области: для задачи внешнего проекта и для канареечной задачи
`_test_form_diff_gate` возвращает `False`, `diff_base` не вызван. Ловит: снято
условие артели или канарейки.

AC-6. Место в маршруте: в исходном тексте `_cmd_approve_merge_gate` вызов
`_test_form_diff_gate(conn` стоит после `_test_integrity_diff_gate(conn` и до
`_ensure_branch_head_published(` и `_perform_carpentry_merge(`; в
`_approve_for_project_people` его нет. Сквозной сценарий на песочнице с
настоящим git: задача артели на `merge_gate`, в ветке которой после перехода
`in_dev → verifying` появился коммит с добавленной функцией `time.sleep(1)` в
`tests/`, — `approve` переводит задачу в `escalated`, `main` в `origin` не
сдвинулся. Ловит: проверка не подключена к маршруту мержа либо стоит после
слияния.

AC-7. Правленые тесты держат свои свойства: после требования 5 тесты
`tests/test_01m4jn2edqp8q3wvyk0ts95zvc_network_address.py` зелёные; мутация
«guard сравнивает хост префиксом» делает `test_ac6_guard_and_invariant_agree`
красным; мутация «правило guard на тексте с DNS-адресом отдаёт пусто» делает
`test_ac7_guard_sees_dns_address` красным; мутация «диспетчер `kill` передаёт
`reason=None` всегда» делает `test_ac16_reason_kwarg_only_with_the_flag`
красным. Тесты, которые исполняли удалённые проверки
(`tests/test_suite_run_deferred_journal.py::DeferredJournalTest`,
`tests/test_01m4s0k2mjrmvmqwkatame3rhr_knowledge_journal.py::DeliveryLimitTest`,
исполнявшийся метод `tests/test_01m4s0k2mjrmvmqwkatame3rhr_knowledge_command.py`,
`tests/test_01m4p4zp37wv81410ytzhkqc8d_preflight.py::SentryTest::test_ac9_transition_guard_calls_equal_preflight_and_not_checked`,
методы `tests/test_kill_live_cycle_refusal.py::KillDispatchYesFlagTest`,
`tests/test_suite_lock.py::WaitAcquireTest::test_wait_reports_holder_once_per_holder_and_gives_up_at_limit`),
зелёные без правок. Проверка — планкой приёмки задачи (`acceptance_tests/`,
группа «разовый») и доказательством мутацией при приёмке (`mutation-run`), не
долгоживущим файлом (требование 9, ADR-0033 пп.13–14). Ловит мутацию: по
формулировке критерия (три мутации выше).

AC-8. Строка задачи из базы: `_cmd_approve_merge_gate` вызван с аргументом `t`,
равным `{"branch": <ветка>}` (только ветка), на задаче артели, в ветке которой
добавлена функция с `time.sleep(1)` в `tests/`, — `KeyError` нет, задача в
`escalated`, деталь называет функцию; на чистой ветке после того же вызова
(`t={"branch": <ветка>}`) в журнале задачи нет записи эскалации и записи
«approve отклонён: проверка формы невозможна: git не ответил», задача не в
`escalated`, а следующая по маршруту функция `_ensure_branch_head_published`
(подменённая в тесте) вызвана — факт вызова проверяется. Ловит мутацию:
гейтам передаётся аргумент `t` тела гейта мержа — `KeyError: 'is_canary'`;
на чистой ветке маршрут обрывается после новых проверок.

AC-9. Тесты требования 6: все тесты `tests/test_merge_gate_ci_wait.py` и
`tests/test_full_suite_reuse.py` зелёные вместе с новой проверкой; дифф
`tests/test_merge_gate_ci_wait.py` против базы — только в `setUp` классов
`MovedMainRetryInCycleTest` и `FreshPathDefersToWaitLoopTest` и в помощнике
модуля, тела тестовых методов совпадают с базой; дифф
`tests/test_full_suite_reuse.py` против базы — только добавленная подмена
`(fsm_merge_gate, "_test_form_diff_gate", False)` в перечне подмен
`MergeGateFreshSuiteTest::test_fresh_flag_reaches_appendix_suite_through_cycle`.
Проверка — планкой приёмки задачи (`acceptance_tests/`, группа «разовый») и
доказательством мутацией при приёмке (`mutation-run`), не долгоживущим файлом
(требование 9). Ловит мутацию: новая проверка в девяти тестах
`tests/test_merge_gate_ci_wait.py` подменена вместо рабочего git либо изменены
утверждения тестов; новая проверка не подменена в цикле гейта мержа — тест
свежести полного набора краснеет.

## Оценка объёма и деление

Сработавшие сигналы: число файлов зоны ≥ 5 (один модуль кода, карта, пять
правок и два удаления в `tests/`, новые долгоживущие файлы); `budget_usd` ≥ $30
(рамка Оператора $35); зона задевает механизм гейта мержа, на который опираются
инварианты 35 и 42 `docs/invariants.md`.

**Обоснование монолита** (материал для решения Оператора). Смысл задачи —
подготовить коммит Оператора, снимающий обходы дерева `tests/` из
`tests/test_invariants.py`. Для него нужны обе половины сразу: без гейта на
гейте мержа (требования 1–4, 6) снятие оставит ветку в обход перехода
`in_dev → verifying` непроверенной; без снятия зависимых тестов (требование 5)
`main` после коммита Оператора краснеет (ТЗ, факт 6: 16 красных). Правка
`setUp` девяти тестов и перечня подмен `tests/test_full_suite_reuse.py`
(требование 6) атомарна с новой проверкой: без неё эти тесты красные от самой
проверки. Объём кода невелик — одна функция и её вызов в
`orchestrator/fsm_merge_gate.py`; остальные файлы `tests/` — механические
удаления по перечню мандата. Возможная нарезка (если Оператор предпочтёт):
часть 1 — требования 1–4, 6, 8 (гейт мержа и `setUp`), часть 2 — требования
5, 7 (снятия и приложение); каждая мержима отдельно, но коммит Оператора
возможен только после обеих.

## Не входит

- Правка `tests/test_invariants.py` (снятие `NoNetworkAddressesInTestsTest`,
  обхода дерева и перечня `_EXCEPTIONS` в `DeterministicTestsLintTest`,
  самопроверка защищённых файлов `tests/`) и строки 35 `docs/invariants.md` —
  коммит Оператора после слияния этой задачи по заготовке.
- Проверка Оператора на гейте мержа (наложить пакет коммита Оператора на голову
  ветки, прогнать `tests/test_invariants.py` и файлы требований 5–6, убедиться в
  отсутствии обращений к `NoNetworkAddressesInTestsTest`,
  `DeterministicTestsLintTest`, `_EXCEPTIONS` вне `tests/test_invariants.py`) —
  не критерий роли и не постоянный тест (ADR-0033 п.13).
- Инвариант 42 и его тесты — остаются по решению Оператора 01.12.2026.
- Сторожа `tests/test_01m443hpzbmjgchvgv4jqn88rs_sleep_guard.py`,
  `tests/test_01m48wt5x7zc7332drh85vy19d_excluded_reads.py`, проверка
  `NoGlobalSleepPatchInInvariantsTest`, инвариант 37
  (`SandboxPatchedAttrsCoverWorktreesInvariantTest`), тесты линта на образцах
  (`_RULE_CORPUS`, классы `TestLintModuleTest` и `LintBaseParameterTest`, кроме
  метода требования 5).
- `tests/test_01m4fytb8qwjnhycp35k8qc4e3_db_readers.py` (класс
  `NamedTestsWithEmptyDbTest`), `tests/test_agent_failure_cli_isolation.py`,
  `tests/test_01m48wt5x7zc7332drh85vy19d_profile_timeout.py`.
- Изменение гейта формы, гейта сетевых адресов, guard и
  `orchestrator/test_lint.py`; упоминания снятых проверок в строках документации
  `scripts/guard.py` и `orchestrator/test_lint.py`.
- Правка кода уровня модуля, из-за которой неизменённая функция начинает
  нарушать правило формы, — её видит ревьювер, механической проверки нет.
- Маршрут `_approve_for_project_people`, задачи внешних проектов и канарейка.
- Правки существующих тестов, кроме перечисленных в требованиях 5–6.
  Существующий тест вне требования 6, краснеющий от новой проверки (находка или
  сбой git), — эскалация, а не правка теста. Совместимость с `GateWiringTest`
  (`tests/test_test_integrity_gate.py:840`, порядок «защищённые пути —
  неослабление — слияние») сохраняется местом требования 2.
- Полный зелёный набор `tests/`, зелёный CI ветки и свежесть карты на `main`,
  неизменность защищённых путей, непревышение бюджета — их держит пульт.

## Материалы

- ТЗ: `tasks/01M8RJA4KVBFVN2KKTYK71ZBM3/TZ.md`, разделы «Факты» 1–11 и «Мандат».
- Мандат на удаление и сужение тестов требования 5 и правку `setUp` требования 6
  подаётся ответом Оператора на гейте SPEC; строка мандата и матрица
  неослабления — в `NOTES-T8.md` Оператора. Перечень мандата (из ТЗ):
  - `tests/test_01m5mvsp9yw0dya4yq1ksg0ahf_test_lint.py::LintBaseParameterTest::test_ac8_exceptions_list_not_read` — удаление (с помощником `exception_keys` и импортом `Path`);
  - `tests/test_01m4jn2edqp8q3wvyk0ts95zvc_network_address.py::NetworkAddressRuleTest::test_ac6_guard_and_invariant_agree`, `::test_ac7_guard_sees_dns_address` — сужение;
  - `tests/test_01m4x4wfb01a18x6srs0jf3g2y_delivery_preserved.py`, `tests/test_01m70ryn0gmsvjrfk5y96n8mwp_wait_lock_clock.py` — удаление файлов;
  - `tests/test_01m5aqh8m2dkbv30nby86j34a7_fail_to_pass.py::Ac18BanPlacesTest::test_ac18_preflight_sentinel_green_unchanged` — удаление;
  - `tests/test_01m5k11k3vv23vk177ywmwkj14_kill_reason.py::KillDispatchReasonTest::test_ac16_reason_kwarg_only_with_the_flag` — сужение;
  - `tests/test_merge_gate_ci_wait.py::MovedMainRetryInCycleTest` (восемь методов) и `::FreshPathDefersToWaitLoopTest::test_fresh_with_no_confirmed_note_returns_wait_without_polling_ci` — правка `setUp`;
  - `tests/test_full_suite_reuse.py::MergeGateFreshSuiteTest::test_fresh_flag_reaches_appendix_suite_through_cycle` — только перечень подмен (`:65-80`): добавить `(fsm_merge_gate, "_test_form_diff_gate", False)`; тело и утверждения не меняются (решение Оператора 1 на гейте SPEC). Строка мандата на этот тест входит в мандат Оператора вместе с перечнем выше; без мандата разработка этой правки не начинается.
- Каркас `_run_gates` (`orchestrator/advance_gates/_base.py:21-39`, требование 3)
  на отказе сам пишет одну запись журнала с действием `refusal.action` и
  печатает `[<id>] переход отклонён: <detail>` и подсказку отказа, если она
  непуста (`:34-37`). Поэтому действие требования 4 и пустая подсказка
  задаются обёрткой гейта до каркаса (требования 3–4), а не второй записью
  журнала после него.
- Образцы: `orchestrator/fsm_merge_gate.py:126` `_test_integrity_diff_gate`,
  `:730` `_ensure_branch_head_published`;
  `orchestrator/advance_gates/test_integrity.py:1817` `merge_gate_escalates`;
  `tests/test_test_integrity_gate.py` (`MergeGateTest`);
  `tests/test_01m45fk56dwmnbrka1vwm12h19_merge_gate.py`.
- Решения Оператора на гейте SPEC (первое решение гейта, по вердикту
  SPEC-AUDIT `concerns`, О1–О4): 1 — `tests/test_full_suite_reuse.py` в зонах,
  требование 6, AC-9; 2 — AC-7 и AC-9 планкой «разовый» и `mutation-run`,
  требование 9; 3 — порядок «сетевые адреса — форма» через `_run_gates`,
  требование 3, AC-3, AC-4; 4 — наблюдаемый признак второй половины AC-8.
  Проверка каждого — временным дублёром в тесте критерия, не настоящим
  репозиторием.
- Второе решение гейта SPEC (по вердикту SPEC-AUDIT `concerns` второй
  редакции, К1): 1 — сбой git и находка различаются действием отказа; обёртка
  гейтов, одна запись журнала только каркасом, без совета `advance` на гейте
  мержа — требования 3–4, AC-3, AC-4 (временный дублёр в тесте критерия).
  Утверждения решения сверены с кодом: `_base.py:34-37` — запись и печать
  каркаса; подсказки сбоя git — `test_form.py:77-78`, `tests_writing.py:231-232`
  (в решении — `:229-230`, смысл тот же, строки сдвинуты);
  подсказки находки — `test_form.py:63-64`, `tests_writing.py:257-258`.
  Противоречий с решениями первого гейта нет (3 уточнено). К2 (мандат)
  закрывается ответом Оператора при одобрении SPEC.
- Третье решение гейта SPEC (по вердикту SPEC-AUDIT `concerns` третьей
  редакции, К3): 1 — случаи сбоя git двух гейтов в AC-4 задаются поведенчески
  подменой `gitcmd.show` по ревизии, без подмены имён гейтов; форма импорта
  гейтов в `orchestrator/fsm_merge_gate.py` — на выбор разработчика. Проверка —
  AC-4, случаи (в) и (г), временный дублёр в тесте критерия. Утверждения
  сверены с кодом: гейт сетевых адресов читает только голову ветки
  (`tests_writing.py:247`), гейт формы для изменённого файла читает и базу
  (`test_form.py:102`); импорт в `fsm_merge_gate.py:37-38` — модулем и
  `from … import`. Решения первого (1–4) и второго (1) гейтов не противоречат —
  уточнён только способ вызвать сбой (первое решение 3, второе решение 1).
- Бюджет: рамка Оператора в ТЗ — $35.
- Приложением к PLAN (защищённый путь, требование 7): `skills/coding-standards.md`.
- Только чтение (из ТЗ): `orchestrator/advance_gates/test_form.py` и
  долгоживущие тесты задачи 01M8Q27WA37FW8M8V5B8PPRDKK, `orchestrator/mr_sync.py`,
  `orchestrator/ci.py`, `orchestrator/advance_gates/tests_writing.py`,
  `orchestrator/advance_gates/test_integrity.py`, `orchestrator/fsm_advance.py`,
  `orchestrator/fsm.py`, `orchestrator/runner.py`, `orchestrator/store.py`,
  `orchestrator/budget.py`, `orchestrator/gitcmd.py`, `orchestrator/repo_context.py`,
  `orchestrator/config.py`, `orchestrator/test_lint.py`, `scripts/guard.py`,
  `scripts/codebase_map.py`, `tests/test_invariants.py`, `tests/sandbox.py`,
  `tests/test_test_integrity_gate.py`, `tests/test_plan_appendix.py`,
  `tests/test_01m45fk56dwmnbrka1vwm12h19_merge_gate.py`,
  `tests/test_network_address_gate.py`, `tests/test_suite_run_deferred_journal.py`,
  `tests/test_01m4s0k2mjrmvmqwkatame3rhr_knowledge_journal.py`,
  `tests/test_01m4s0k2mjrmvmqwkatame3rhr_knowledge_command.py`,
  `tests/test_01m4p4zp37wv81410ytzhkqc8d_preflight.py`,
  `tests/test_kill_live_cycle_refusal.py`, `tests/test_suite_lock.py`,
  `docs/adr/0033-test-suite-rules.md`.
