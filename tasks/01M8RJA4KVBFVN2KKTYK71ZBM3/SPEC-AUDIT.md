---
task: 01M8RJA4KVBFVN2KKTYK71ZBM3
type: spec_audit
author_role: spec_auditor
status: ready
verdict: concerns
signals: в) пути-признаки (тесты): tests/, tests/test_01m45fk56dwmnbrka1vwm12h19_merge_gate.py, tests/test_01m4jn2edqp8q3wvyk0ts95zvc_network_address.py, tests/test_01m4p4zp37wv81410ytzhkqc8d_preflight.py, tests/test_01m4s0k2mjrmvmqwkatame3rhr_knowledge_command.py, tests/test_01m4s0k2mjrmvmqwkatame3rhr_knowledge_journal.py, tests/test_01m4x4wfb01a18x6srs0jf3g2y_delivery_preserved.py, tests/test_01m5aqh8m2dkbv30nby86j34a7_fail_to_pass.py, tests/test_01m5k11k3vv23vk177ywmwkj14_kill_reason.py, tests/test_01m5mvsp9yw0dya4yq1ksg0ahf_test_lint.py, tests/test_01m70ryn0gmsvjrfk5y96n8mwp_wait_lock_clock.py, tests/test_01m8rja4kvbfvn2kktyk71zbm3_*.py, tests/test_invariants.py, tests/test_kill_live_cycle_refusal.py, tests/test_merge_gate_ci_wait.py, tests/test_plan_appendix.py, tests/test_suite_lock.py, tests/test_suite_run_deferred_journal.py, tests/test_test_integrity_gate.py; в) пути-признаки (гейты): orchestrator/advance_gates/test_form.py, orchestrator/advance_gates/tests_writing.py, orchestrator/fsm_merge_gate.py; в) защищённые пути: skills/coding-standards.md, tests/test_invariants.py; д) ТЗ ссылается на ADR: ADR-0033.
spec_sha: d32644bee79680518e8fd6be790a56eb75735944
schema_version: 5
---

# SPEC-AUDIT: гейт формы и сетевых адресов на гейте мержа; снятие постоянных тестов о тестах

## ТЗ и SPEC
Требования 1–8 SPEC почти дословно совпадают с ТЗ «Требуется» 1–8. Требование 9
SPEC повторяет абзац ТЗ «Критерии приёмки». AC-1…AC-9 совпадают с ТЗ. Раздел
«Мандат» ТЗ перенесён в «Материалы», «Не входит» ТЗ — в «Не входит» SPEC
(вместе с проверкой Оператора на гейте мержа). Решения Оператора от 01.12
(сбой git — отказ без эскалации; инвариант 42 остаётся; самопроверка
защищённых файлов — коммитом Оператора) отражены: требование 4 и «Не входит».
ANSWER-n.md и решений на гейте SPEC пока нет: мандат, как пишут ТЗ и SPEC,
подаётся ответом на гейте.

Требований сверх ТЗ в SPEC нет. Расхождения:
- **О1.** Требование 9 SPEC (SPEC.md, «Требования» п.9) и абзац ТЗ «Тесты — в новых
  долгоживущих файлах задачи» кладут в постоянные файлы и AC-7, и AC-9. Это
  противоречит решению, которое реализует сама задача: ADR-0033
  `docs/adr/0033-test-suite-rules.md:7` определяет «тест о тестах» как
  постоянный тест, предмет которого — текст настоящих файлов `tests/` или
  исполнение другого настоящего теста; п.13 (`:31`) говорит «Постоянных тестов
  о тестах нет»; п.14 (`:32`) — «Мутация доказывается при приёмке, а не
  постоянным файлом». AC-7 исполняет настоящие `test_ac6`/`test_ac7`/`test_ac16`
  под мутацией и прогоняет чужие тесты — тот же класс, что удаляемые
  требованием 5 `tests/test_01m70ryn0gmsvjrfk5y96n8mwp_wait_lock_clock.py` и
  `tests/test_01m4x4wfb01a18x6srs0jf3g2y_delivery_preserved.py` (ТЗ, факты 7–8).
  AC-9 сверяет текст `tests/test_merge_gate_ci_wait.py` с базой. Задача удалила
  бы два теста о тестах и тут же добавила два новых. Расхождение идёт от ТЗ,
  поэтому решает Оператор: AC-7 и AC-9 — только планкой приёмки или
  `mutation-run` (итог в документах задачи), без долгоживущего файла.
- Для сведения, не отклонение SPEC: `docs/adr/0033-test-suite-rules.md:77`
  («п.6 и инвариант 42 снимаются (п.13, Т8)») расходится с решением Оператора
  от 01.12 «инвариант 42 остаётся» (ТЗ, факт 1). SPEC следует решению
  Оператора; правка ADR вне зон задачи.

## Факты против кода
Подтверждено по рабочему каталогу (голова 86a1d95df):
- `orchestrator/advance_gates/test_form.py:67` `form_gate(conn, task_id, t)`: сначала
  `t["is_canary"]` (`:71`), затем `is_artel` (`:73`), ветка — `t["branch"]` (`:75`),
  репозиторий — `workspace.task_repo` (`:76`). Действия:
  «переход отклонён: форма тестов» (`:22`) и
  «переход отклонён: форма тестов — git не ответил» (`:23`). `form_findings`
  вызывается через глобальное имя модуля (`:107`), поэтому подмена в AC-3 действует.
- `orchestrator/advance_gates/tests_writing.py:214-259` `_network_address_gate`:
  та же проверка канарейки и артели, действие сбоя git
  «переход отклонён: сетевые адреса tests/ — git не ответил» (`:210-211`),
  находку решает `guard.network_address_errors_from_files` (`:254`) — подмена в
  AC-3 действует.
- `orchestrator/fsm_merge_gate.py`: `_test_integrity_diff_gate` `:126`, перечень
  маршрутов `:130-133`; тело `_cmd_approve_merge_gate` `:1486`, строка
  документации про `t` с одним `branch` `:1522-1525`; порядок
  `_protected_path_diff_gate` `:1566` → `_test_integrity_diff_gate` `:1568` →
  `_ensure_branch_head_published` `:1570` → `_sync_main_or_wait` `:1572` → … →
  `_perform_carpentry_merge` `:1583`; `_approve_for_project_people` `:1630`
  (вызывается на `:1562` до гейтов артели). `_ensure_branch_head_published`
  `:730-753`: журнал «approve отклонён: голова не в origin», печать, `"refused"`
  без смены состояния — приём требования 4 существует.
- Возврат в `in_dev`: `store.set_state(..., "escalated", expected_state=state)` не
  пишет `escalated_from` (пишет только ветка сдвига ссылки,
  `orchestrator/store.py:1378`), `approve` берёт `t["escalated_from"] or "in_dev"`
  (`orchestrator/fsm.py:1877`), `accept_server_head` — `:1882`. Требование 3
  выполнимо тем же приёмом, что `merge_gate_escalates`
  (`orchestrator/advance_gates/test_integrity.py:1817-1843`).
- `tests/test_plan_appendix.py:320` — `self.t = {"branch": self.BRANCH}`;
  `tests/test_merge_gate_ci_wait.py`: `MovedMainRetryInCycleTest` `:373`, `setUp` `:391`,
  восемь методов `:451…:610`, `FreshPathDefersToWaitLoopTest` `:629`, метод `:640` —
  всё сходится. `orchestrator/config.py:861-867` — `PROTECTED_PATHS` с `skills/`
  и `tests/test_invariants.py`. `GateWiringTest` — класс
  `tests/test_test_integrity_gate.py:793`, метод `:840` проверяет только порядок
  «защищённые пути — неослабление — слияние».
- Правило guard на изменённых функциях проверено опытом:
  `guard.lint_errors_from_files` с `lint_base` даёт
  `tests/test_x.py::test_b: строка 7: time.sleep с ненулевой паузой` только
  для добавленной функции, а пауза в неизменённой `test_a` молчит. Деталь
  называет функцию и правило — AC-1 выполним.
- **О2 (факт опровергнут опытом).** ТЗ, факт 5: «отказ при сбое git краснит ровно эти
  девять». SPEC в «Не входит» обещает, что других правок существующих тестов
  нет. Прототип `_test_form_diff_gate` по требованиям 1–4 (строка из
  `store.get_task`, вызов обоих гейтов, сбой git — журнал и `True`) я подставил
  в тело гейта в памяти процесса и прогнал файлы, которые зовут тело гейта
  мержа в том же процессе:
  - `tests/test_merge_gate_ci_wait.py` — ровно девять красных из факта 5
    (здесь ТЗ верно);
  - `tests/test_full_suite_reuse.py::MergeGateFreshSuiteTest::test_fresh_flag_reaches_appendix_suite_through_cycle`
    (`tests/test_full_suite_reuse.py:60-91`) — **красный**,
    `AttributeError: 'object' object has no attribute 'execute'`
    (`orchestrator/store.py:1515`). Тест подменяет каждый шаг тела
    поимённо (`:65-80`, включая `_test_integrity_diff_gate` и
    `_ensure_branch_head_published`) и передаёт `object()` вместо `conn`
    (`:87-89`). Новый шаг вызывает `store.get_task(conn, …)`, которого требует
    требование 1, и падает. На голове без прототипа файл зелёный (5 passed).
    Обойти это без правки теста нельзя: `store.task_target` там подменён
    на `"artel"`, значит строку задачи гейт формы читает всё равно.
  - Зелёные с прототипом: `tests/test_plan_appendix.py`,
    `tests/test_fail_closed_on_read_failure.py`,
    `tests/test_fsm_merge_gate_done_snapshot.py`,
    `tests/test_fsm_merge_gate_remote_branch_cleanup.py`,
    `tests/test_artifact_ref_sync.py`, `tests/test_repo_context.py`,
    `tests/test_report_outcome_module.py`, `tests/test_long_lived_transitions.py`,
    `tests/test_01m6ab4ve2r0q2v5d4mmjgngh7_mr_sync.py`,
    `tests/test_task_component_places.py`, `tests/test_protected_paths_gate.py`,
    `tests/test_test_integrity_gate.py`. В последнем `GateWiringTest` красный
    только из-за самого опыта: `inspect.getsource` на функции, собранной
    `exec`; по тексту место требования 2 с этим тестом совместимо.
  - Предел опыта: тесты, которые ведут гейт мержа подпроцессом CLI, подмену в
    памяти не видят. Проверен 21 файл из 40 файлов, которые зовут `approve` на
    гейте мержа; сторож роли запрещает и полный прогон, и `-n`.

## Проверяемость критериев

| Критерий | Проверяем | Ловимая мутация |
|---|---|---|
| AC-1 | да | `_test_form_diff_gate` не зовёт `form_gate`; проверка всего файла без `lint_base` (пауза в неизменённой `test_a` даёт находку — опытом выше); находка печатается без `set_state(escalated)`. Красная фаза: `AttributeError` на отсутствующей функции — безопасно |
| AC-2 | да | не вызван `_network_address_gate`; адрес `127.0.0.1` принят за находку. Адрес собирается по частям — файл теста проходит и инвариант 35, и сам гейт |
| AC-3 | да | своя копия правил или разбора диффа в `fsm_merge_gate`: метка подменённой `form_findings` или `guard.network_address_errors_from_files` не доходит до детали |
| AC-4 | да | сбой git пропущен (`False`); сбой git эскалирует; отказ без записи журнала; повторный вызов после снятия подмен не проверяет заново |
| AC-5 | да, слабо | ловит только мутацию, которая подменяет строку задачи (например, `dict(t, is_canary=0)`); условия артели и канарейки живут в `form_gate`/`_network_address_gate` вне зон, поэтому в зоне задачи ломать там почти нечего. Отклонением не считаю |
| AC-6 | да | вызов снят или стоит после `_perform_carpentry_merge`. Сквозной сценарий на песочнице с настоящим git; в красной фазе слияние идёт в `origin` песочницы — безопасно при подмене CI по образцу `tests/test_01m45fk56dwmnbrka1vwm12h19_merge_gate.py` |
| AC-7 | да, но см. О1 | подмена guard на сравнение хоста префиксом краснит `test_ac6` (ожидание у строки `127.0.0.1.evil.example` — `True`); пустой ответ guard краснит `test_ac7`; `reason=None` всегда краснит `test_ac16` по `kill.call_args_list` (`tests/test_01m5k11k3vv23vk177ywmwkj14_kill_reason.py:421-430`). В красной фазе критерий зелёный (мутации ловятся и до сужения) — это критерий сохранения свойства. Как долгоживущий файл он — тест о тестах (О1) |
| AC-8 | да, с оговоркой | гейтам передан `t` тела — `KeyError: 'is_canary'`. **О4:** вторая половина «на чистой ветке тот же вызов идёт по маршруту дальше» не называет наблюдаемый признак (например, вызван `_ensure_branch_head_published`, задача в `merge_gate`, новых записей проверки нет) |
| AC-9 | да, но см. О1 | подмена новой проверки в девяти тестах; правка их утверждений. Как постоянный тест — сверка текста настоящего файла `tests/` с базой, то есть тест о тестах; после мержа «база» включает правку, и проверка вырождается |

ADR-0032: строки «Поверхность решения» нет, причина в SPEC названа (абзац перед
AC-1: правила решают существующие публичные функции вне зон, критерии
AC-1…AC-6 и AC-8 — подключение, AC-7 и AC-9 — факты о правленых тестах).
Форма соблюдена.

**О3 (неоднозначность).** Требования 3 и 4 не задают порядок двух гейтов и
исход, когда один гейт нашёл нарушение, а другой упал на git: «находка любого —
эскалация» и «сбой git любого — отказ без эскалации» в этом случае
противоречат друг другу. AC-4 (случай 4: «гейт формы прошёл, а гейт сетевых
адресов отказал») неявно предполагает, что форма идёт первой, но правила нет.

## Зоны
- `orchestrator/fsm_merge_gate.py`, `docs/codebase-map.md`, новые
  `tests/test_01m8rja4kvbfvn2kktyk71zbm3_*.py`, пять правленых и два удаляемых
  файла требований 5–6 покрыты полем `zones`. Гейты, guard и `test_lint` —
  только чтение, правка им не нужна: подключение идёт вызовом.
- `skills/coding-standards.md` — защищённый путь, его меняет только приложение
  PLAN (требование 7). Песочница ролей не расширяется.
- **О2 (зоны).** `tests/test_full_suite_reuse.py` в зонах нет, а требование 1
  его ломает (раздел «Факты»). Без расширения зон и мандата разработчик
  гарантированно встанет в эскалацию посреди работы. SPEC («Не входит»)
  предусматривает такой исход, но здесь он известен заранее.

## Матрица неослабления

| Что меняется | Какое свойство сейчас держит (тест, гейт, лимит, проверка — файл:строка) | Остаётся ли свойство после изменения | Чем покрыто после (тест файл:строка) или «не покрыто» | Решение |
|---|---|---|---|---|
| Удаление `test_ac8_exceptions_list_not_read` + `exception_keys` | гейт формы не читает `_EXCEPTIONS` (`tests/test_01m5mvsp9yw0dya4yq1ksg0ahf_test_lint.py:297-338`) | после коммита Оператора перечня нет, свойство теряет предмет | не нужно; гейт формы зовёт guard без перечня (`orchestrator/advance_gates/test_form.py:34-53`) | мандат Оператора (в перечне) |
| Сужение `test_ac6`/`test_ac7` (снять половину об инварианте 35) | guard и инвариант 35 согласованы (`tests/test_01m4jn2edqp8q3wvyk0ts95zvc_network_address.py:93-105, :185-244`) | правило guard — да; согласие с инвариантом теряет предмет после снятия инварианта | половина про guard остаётся в тех же методах; дерево `tests/` после снятия инварианта 35 — новый гейт на гейте мержа (AC-2) и гейт `in_dev` (`tests_writing.py:214`) | мандат Оператора (в перечне) |
| Удаление `tests/test_01m4x4wfb01a18x6srs0jf3g2y_delivery_preserved.py` | исполнение `DeferredJournalTest`, `DeliveryLimitTest`, метода knowledge_command | да | сами исполняемые тесты в наборе + гейт неослабления | мандат Оператора (в перечне) |
| Удаление `test_ac18_preflight_sentinel_green_unchanged` | исполнение `SentryTest::test_ac9_…` (`tests/test_01m4p4zp37wv81410ytzhkqc8d_preflight.py:1079`) | да | сам сторож в наборе | мандат Оператора (в перечне) |
| Сужение `test_ac16_reason_kwarg_only_with_the_flag` | исполнение `KillDispatchYesFlagTest` (`tests/test_01m5k11k3vv23vk177ywmwkj14_kill_reason.py:432-440`) | да | `tests/test_kill_live_cycle_refusal.py::KillDispatchYesFlagTest` в наборе; собственные проверки `:421-430` остаются | мандат Оператора (в перечне) |
| Удаление `tests/test_01m70ryn0gmsvjrfk5y96n8mwp_wait_lock_clock.py` | доказательство мутациями силы `test_suite_lock.py:77` | сила теста — при приёмке (ADR-0033 п.14) | `tests/test_suite_lock.py::WaitAcquireTest` в наборе; `mutation-run` при приёмке | мандат Оператора (в перечне) |
| `setUp` девяти тестов `tests/test_merge_gate_ci_wait.py` | цикл гейта мержа: moved/wait/потолок (`:451-640`) | да, утверждения не меняются (AC-9) | те же методы | мандат Оператора (в перечне) |
| **`tests/test_full_suite_reuse.py::MergeGateFreshSuiteTest::test_fresh_flag_reaches_appendix_suite_through_cycle`** | `--fresh-suite` доходит до прогона приложений через цикл (`tests/test_full_suite_reuse.py:60-91`) | ломается от требования 1 (`conn=object()`) | **не покрыто: правки нет ни в мандате, ни в зонах** | **О2 — нужен мандат на правку (добавить подмену `_test_form_diff_gate` в перечень `:65-80`) и расширение зон** |
| Новый шаг на гейте мержа | форма и адреса `tests/` ветки в обход `in_dev → verifying` сегодня держит CI через `tests/test_invariants.py:2214`, `:2519-2530` | да, после коммита Оператора — новым шагом | AC-1…AC-6, AC-8 | добавление, не ослабление |
| Снятие фразы в `skills/coding-standards.md` | текст скила | — | — | приложение PLAN (защищённый путь) |

## Пути обхода гейтов
- Буквальное исполнение «без находок — ничего не пишет» вместе с подменой
  нового шага в чужих тестах закрыто требованием 6 («новую проверку не
  подменять») и AC-9 — но только для `tests/test_merge_gate_ci_wait.py`. Если
  Оператор даст мандат на `tests/test_full_suite_reuse.py` (О2), там
  подмена `_test_form_diff_gate` — естественная и допустимая форма: тест
  подменяет поимённо все шаги тела. Это стоит прямо записать в мандате, чтобы
  ревьювер не принял её за обход.
- Возврат `True` на сбой git без записи (молчаливая остановка) ловит AC-4.
  Эскалацию вместо отказа ловит AC-4. Пропуск сбоя (`False`, как у
  `merge_gate_escalates`, `orchestrator/advance_gates/test_integrity.py:1834-1835`) ловит AC-4.
- Вызов гейтов на аргументе `t` тела вместо строки из базы ловит AC-8.
- Копию правил ловит AC-3.
- Подсказки (`hint`) обоих гейтов говорят «повтори artel.py advance»
  (`test_form.py:77-78`, `tests_writing.py:229-230`) — на гейте мержа это
  неверный совет. SPEC печатает только действие и деталь, так что это не
  отклонение, если разработчик не выведет `hint`.
- Другого пути в `main` для артели, минуя `_cmd_approve_merge_gate`, в
  требованиях нет: `_approve_for_project_people` отсекается на `:1561-1563`
  только для внешних проектов.

## Вердикт
**concerns.** Все отклонения снимает решение Оператора на гейте SPEC (мандат,
расширение зон, уточнение канала AC-7/AC-9); фактическую основу SPEC о коде
опыт подтвердил, кроме О2.

1. **О2 (блокирующее для разработки без решения).**
   `tests/test_full_suite_reuse.py:60-91`
   `MergeGateFreshSuiteTest::test_fresh_flag_reaches_appendix_suite_through_cycle`
   краснеет от требования 1 (`store.get_task(object(), …)` →
   `AttributeError`, `orchestrator/store.py:1515`); на голове он зелёный.
   Утверждение ТЗ, факт 5 («ровно эти девять»), и обещание SPEC «Не входит»
   («других правок нет») по этому тесту неверны. Его нет ни в перечне
   мандата (SPEC «Материалы»), ни в `zones` (SPEC frontmatter). Нужны строка
   мандата Оператора (правка только перечня подмен `:65-80` — добавить
   `(fsm_merge_gate, "_test_form_diff_gate", False)`) и расширение зон на
   этот файл, либо иное решение Оператора.
2. **О1.** SPEC «Требования» п.9 (вслед за ТЗ, «Критерии приёмки») кладёт AC-7 и
   AC-9 в долгоживущие файлы. Это тесты о тестах в смысле
   `docs/adr/0033-test-suite-rules.md:7`, запрещённые п.13 (`:31`); мутацию
   п.14 (`:32`) велит доказывать при приёмке. Задача сама удаляет такие файлы
   (требование 5). Предложение: AC-7 и AC-9 — планка приёмки и `mutation-run`,
   без долгоживущего файла.
3. **О3.** Требования 3–4 (SPEC «Требования») не задают порядок двух гейтов и
   исход «находка одного + сбой git другого».
4. **О4.** AC-8, вторая половина («идёт по маршруту дальше»), — без
   наблюдаемого признака.
