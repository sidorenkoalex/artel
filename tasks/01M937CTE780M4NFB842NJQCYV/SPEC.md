---
task: 01M937CTE780M4NFB842NJQCYV
type: spec
author_role: analyst
status: ready
schema_version: 5
zones: orchestrator/advance_gates/scenario_limit.py, orchestrator/advance_gates/refusal_classes.py, orchestrator/fsm.py, orchestrator/fsm_advance.py, orchestrator/preflight.py, tests/test_scenario_limit.py
budget_usd: 55
---

# SPEC: предел сценариев — гейт на выходе из tests_writing и на in_dev → verifying, запись на гейте SPEC, классы отказов (ТА1б)

## Контекст
Поправка 02.12.2026 к ADR-0033 (пункты А2 и А4) вводит предел долгоживущих
сценариев в тестах задачи. Задача ТА1а (слита) дала функции правил без git и
журнала в `orchestrator/advance_gates/scenario_limit.py`: `record_rules`,
`spec_declaration`, `declared`, `scenario_findings`, `counted_detail`,
`gate_refusal` и константы отказов. Сейчас эти функции никто не зовёт: А2
держится только текстом скилов. Эта задача (часть 2 из 2) добавляет чтение
ветки, запись объявления на гейте SPEC, гейт на выходе из `tests_writing` и на
`in_dev → verifying` и классы отказов. Мера «число сценариев тестов слитой
задачи» начинает писаться с этой задачи.

Адреса (HEAD ветки): `orchestrator/fsm_advance.py:640` (`_tests_writing_long_lived_gate`),
`:648` (`_tests_writing_dry_collect_gate`), `:887` (`form_gate`), `:892`
(`_outcome_integrity_gate_refuses`); `orchestrator/fsm.py:1450`
(`_approve_spec_gate`), `:1532` (`declaration_text`), `:1550`
(`_division_check`), `:1560` (`DECLARED_CHANGE_ACTION`);
`orchestrator/preflight.py:59` (`NOT_CHECKED`);
`orchestrator/advance_gates/refusal_classes.py:109` (`REFUSAL_CLASSES`);
образец чтения ветки — `orchestrator/advance_gates/test_form.py:86`
(`form_gate`), пары путей — `orchestrator/advance_gates/test_integrity.py:257`
(`_pair`).

## Требования

1. `orchestrator/advance_gates/scenario_limit.py` получает открытые константы
   `DECLARED_ACTION` = «объявлены долгоживущие сценарии» и `COUNTED_ACTION` =
   «сценарии тестов задачи посчитаны» и функции требований 2–5. Сравнения с
   `config.DEFAULT_TARGET` в модуле по-прежнему нет; каждый вызов `gitcmd` — с
   явным `repo=` (сторож
   `tests/test_01m42pencs26d0656x8fr7dfa7_gitcmd_explicit_repo.py`).
2. Чтение ветки — `scenario_limit.branch_verdict(branch, repo, rules,
   declaration)`: база сравнения `gitcmd.diff_base`, записи
   `gitcmd.diff_name_status` под `tests`, тексты `gitcmd.show`. Пары путей
   записи диффа берутся узлом `test_integrity._pair` (своей копии правила нет):
   запись удаления и путь головы вне `tests/` либо не `.py` не читаются; у
   переименования голова — новый путь, база — старый; у добавления и копии
   базы нет. `load` для правил классов и фикстур читает модуль с головы ветки,
   только если путь есть в перечне `gitcmd.ls_tree_files` дерева `tests`
   головы; пути в перечне нет — `None`. Любой отказ git (база не определена,
   дифф не прочитан, текст стороны либо перечень дерева не прочитан, модуль из
   перечня не прочитан) — исход «git не ответил» с названием того, что не
   прочитано, без находок: не пропуск (ADR-0002). Иначе — находки, строки
   сценариев и число судимых функций узла `scenario_findings`. Исход —
   кортеж `(git_failure, findings, scenarios, judged)`: `git_failure` —
   непустая строка-название непрочитанного либо `None`; при `git_failure`
   `findings` и `scenarios` пусты.
3. Условия проверки — `scenario_limit.gate_setup(is_canary, is_pult, details,
   entry)` по признаку канарейки, признаку «проект задачи — пульт», текстам
   записей журнала с действием `DECLARED_ACTION` в порядке журнала (список
   строк) и словарю записи проекта, в этом порядке: канарейка — не
   проверяется; проект не пульт — не проверяется, даже если его запись несёт
   поле; записей нет — не проверяется (гейт SPEC пройден до включения либо у
   записи тогда не было перечня); поля `RECORD_FIELD` в записи нет — не
   проверяется; поле негодно (`record_rules`) — причина; иначе — объявление из
   последней записи (`declared`) и правила. Исход — кортеж `(reason,
   declaration, rules)`: «не проверяется» — `(None, None, None)`; причина —
   `(<текст record_rules>, None, None)`; проверяется — `(None, <текст
   последней записи>, <правила record_rules>)`.
4. Гейт — `scenario_limit.scenario_gate(conn, task_id, t)`, возвращает
   `GateRefusal` либо `None`; гейт только читает входы и пишет исход, решения —
   в `gate_setup` и `gate_refusal`. Порядок: канарейка, проект не пульт
   (`repo_context.is_artel` по проекту задачи `store.task_target`) либо нет
   записей `DECLARED_ACTION` (`store.task_steps`) — `None` без чтения записи
   проекта и git и без записи в журнал; запись проекта `targets.target`, при
   `targets.TargetsError` текст ошибки идёт причиной записи; причина записи
   (ошибки чтения либо `gate_setup`) — исход `gate_refusal` с этой причиной,
   без чтения git; перечня нет — `None`; `branch_verdict` по ветке задачи в
   `workspace.task_repo`; исход гейта — `gate_refusal` по исходу чтения ветки;
   если он `None` — запись журнала `COUNTED_ACTION` от имени «fsm» с текстом
   `counted_detail` и `None`. При отказе запись `COUNTED_ACTION` не пишется.
   Мера поправки «число сценариев тестов задачи» — последняя запись
   `COUNTED_ACTION` задачи.
5. Запись на гейте SPEC — `scenario_limit.approve_declaration(is_canary,
   is_pult, entry, spec_text)`: канарейка, проект не пульт, запись проекта не
   прочитана (`entry` — `None`) либо поля `RECORD_FIELD` в ней нет — записи нет
   и отказа нет; поле негодно — причина отказа (текст `record_rules`); ошибки
   раздела (`spec_declaration`) — причина отказа (ошибки через «; »); иначе —
   текст записи (в том числе `DECLARED_NONE`). Исход — кортеж `(record,
   reason)`: записи и отказа нет — `(None, None)`; отказ — `(None, <причина>)`;
   запись — `(<текст записи>, None)`. В `orchestrator/fsm.py`, функция гейта
   SPEC (`_approve_spec_gate`):
   - текст SPEC для разбора — `declaration_text`: тот же текст, из которого
     разбираются «Меняемое поведение» и «Заменяемые тесты», на дисковом пути —
     текст с диска, а не пустая `spec_text`;
   - запись проекта читается `targets.target`; при `targets.TargetsError` у
     задачи пульта, не канарейки, `entry` — `None` и печатается строка
     «объявление сценариев не записано: запись проекта не прочитана —
     <ошибка>; предел сценариев для задачи не действует» (печать без записи в
     журнал);
   - вызов стоит после сверки раздела «Заменяемые тесты» и до заявки на
     деление; причина — тот же мягкий отказ «approve отклонён», задача остаётся
     на гейте SPEC;
   - текст записи пишется `store.journal` от имени «operator» с действием
     `DECLARED_ACTION` и печатается там же, где записи остальных объявлений, —
     после всех отказов, включая отказ заявки на деление: отклонённый
     `approve` записи не оставляет. Повторный `approve` пишет новую запись;
     действует последняя.
6. Подключение в `orchestrator/fsm_advance.py`: на выходе из `tests_writing`
   гейт добавляется в список гейтов, когда кодовая ветка прочитана, — после
   гейта долгоживущих файлов (`_tests_writing_long_lived_gate`) и до сухого
   сбора (`_tests_writing_dry_collect_gate`); на `in_dev → verifying` гейт
   зовётся через `_run_gates` после гейта формы (`form_gate`) и до гейта
   неослабления по исходам (`_outcome_integrity_gate_refuses`). На гейте
   слияния проверки нет.
7. `orchestrator/advance_gates/refusal_classes.py`: `REFUSAL_ACTION` — «чинит
   роль»; `GIT_REFUSAL_ACTION` и `RECORD_REFUSAL_ACTION` — «чинит Оператор»;
   тексты повторены литералами, как у прочих гейтов.
8. `orchestrator/preflight.py`: перечень `NOT_CHECKED` получает пункт с именем
   «предел сценариев (scenario_limit.scenario_gate)» и пустым перечнем функций
   guard; иных правок предпроверки нет.
9. Не меняются: функции ТА1а; существующие гейты, их порядок, тексты и
   условия; `scripts/guard.py`; `orchestrator/targets.py`;
   `orchestrator/test_lint.py`; `orchestrator/advance_gates/test_form.py`;
   `orchestrator/advance_gates/test_integrity.py`;
   `orchestrator/advance_gates/tests_writing.py`; гейт слияния; `amend-tests`.
   У задачи без записи `DECLARED_ACTION`, у канарейки, у внешнего проекта и у
   записи пульта без поля оба перехода и `approve` гейта SPEC — прежние, без
   новых записей журнала и без чтения git.

## Критерии приёмки

Долгоживущие тесты AC-1 — AC-6 — функции pytest, дописанные в существующий
файл тестов модуля `tests/test_scenario_limit.py` (ADR-0033 пп.7–8; файл создан
задачей ТА1а): только добавление тестовых функций, код уровня модуля, импорты
и функции ТА1а не меняются. Всё, что нужно дописанной функции, берётся внутри
неё: импорты — локальные; общие песочницы — фикстурами `tests/fixtures.py` по
имени параметра; класс-стенд из другого файла тестов импортируется в теле
функции, его `setUp` и уборка исполняются там же (уборка — в `finally`), своей
фикстуры уровня модуля задача не заводит. AC-1 — AC-4 — малые: входы —
литералы, без `parametrize`, без песочницы пульта, без фикстур
`tests/fixtures.py`, без git и дочерних процессов, без базы задач, без функций
модуля `random`. В AC-1 функции `gitcmd.diff_base`, `gitcmd.diff_name_status`,
`gitcmd.show`, `gitcmd.ls_tree_files` подменены фикстурой `monkeypatch`
функциями над литералами. Только открытые имена. Модуль `scenario_limit` на
коде базы уже есть, поэтому первое утверждение каждого теста — `hasattr`
имени, которое вводит эта задача: `scenario_limit.branch_verdict` (AC-1),
`scenario_limit.gate_setup` (AC-2), `scenario_limit.approve_declaration`
(AC-3), `scenario_limit.scenario_gate` (AC-4, AC-6),
`scenario_limit.DECLARED_ACTION` (AC-5) — на коде базы тест падает провалом
проверки. Каждый тест несёт строку «Ловит мутацию: …». Долгоживущих
сценариев у задачи два — AC-5 и AC-6, каждый — на одном состоянии, названном
критерием (пункт А4); прочие состояния держат малые тесты. Стенды —
существующие, без случайного входа без зерна: гейт SPEC с настоящим
`fsm.cmd_approve` — `tests/sandbox.py` `LightTransitionSandbox`, фикстура
`light_transition` (`tests/fixtures.py`), пример
`tests/test_fsm_spec_gate_path_check.py` `SpecGatePathCheckTest`; выход из
`tests_writing` с файлом модуля в зонах —
`tests/test_01m8se352g4bym2tdh4ghyyn86_module_exit.py` `ModuleSandbox`; переход
из `in_dev` на настоящем git — `tests/test_01m5aqh8m2dkbv30nby86j34a7_fail_to_pass.py`
`FailToPassSandbox` (только для разового теста). Стенд
`ApproveLiteralSandbox` для долгоживущего теста не годится (зерно
`random.randrange` в `setUp`). Новых стендов задача не заводит. AC-7 — AC-10 —
разовые тесты в документах задачи.

AC-1. (требование 2) `branch_verdict` на подменах `gitcmd`: записи —
добавление `tests/test_new.py`, правка `tests/test_mod.py`, удаление
`tests/test_gone.py`, переименование `tests/test_was.py` в `tests/test_now.py`,
добавление `tests/data.txt`; в голове `tests/test_new.py` два класса с
тестовым методом — первый наследует стенд, импортированный из
`tests.test_stand` (этого пути в перечне дерева нет), второй — стенд из
`tests.stand_two` (путь в перечне есть) — и функция `test_f(stand)` с
фикстурой, импортированной из `tests.fx_mod` (путь в перечне есть, тело
фикстуры зовёт `subprocess.run`). Чтения головы — `tests/test_new.py`,
`tests/test_mod.py`, `tests/test_now.py`, `tests/stand_two.py`,
`tests/fx_mod.py`; чтения базы — `tests/test_mod.py`, `tests/test_was.py`;
`tests/test_gone.py`, `tests/data.txt` и `tests/test_stand.py` не читаются;
каждая подмена получила `repo` именованным аргументом; исход — без «git не
ответил» (`git_failure` — `None`), `test_f` — в строках сценариев. По одному
отказу подмены — исход «git не ответил» (непустой `git_failure`) с непустым
названием и без находок: база не определена; дифф не прочитан; текст головы
не прочитан; текст базы не прочитан; перечень дерева не прочитан; модуль из
перечня не прочитан.
Поверхность решения: orchestrator.advance_gates.scenario_limit.branch_verdict(branch, repo, rules, declaration) -> (git_failure, findings, scenarios, judged)
Ловит мутацию: отказ git даёт пустой исход (проход); запись удаления
читается; у переименования база — новый путь; модуль, которого нет в дереве,
даёт «git не ответил» (ложный отказ); модуль импортированной фикстуры не
читается; вызов `gitcmd` без `repo=` (чтение не того репозитория).

AC-2. (требование 3) `gate_setup` — канарейка при записи журнала и годном
поле: не проверяется; проект не пульт при записи журнала и годном поле в его
записи: не проверяется; без записей журнала: не проверяется; запись журнала
есть, поля в записи нет: не проверяется; две записи журнала: объявление — из
второй; негодное поле: причина с «scenarios».
Поверхность решения: orchestrator.advance_gates.scenario_limit.gate_setup(is_canary, is_pult, details, entry) -> (reason, declaration, rules)
Ловит мутацию: канарейка проверяется; внешний проект с полем проверяется;
берётся первая запись; отсутствие поля даёт отказ; негодное поле читается как
отсутствующее.

AC-3. (требование 5) `approve_declaration` — канарейка: записи и отказа нет;
проект не пульт с полем в записи и разделом в SPEC: записи и отказа нет;
`entry` — `None`: записи и отказа нет; поля нет: записи и отказа нет; негодное
поле: причина с «scenarios»; раздел со строкой «AC-1» без связки: причина с
«Долгоживущие сценарии»; годный раздел из двух пунктов: текст записи равен
пунктам; поле есть, раздела нет: `DECLARED_NONE`.
Поверхность решения: orchestrator.advance_gates.scenario_limit.approve_declaration(is_canary, is_pult, entry, spec_text) -> (record, reason)
Ловит мутацию: SPEC без раздела не даёт записи (предел для него не
действует); ошибка формы раздела не останавливает `approve`; отсутствие поля
даёт отказ; запись пишется у внешнего проекта.

AC-4. (требования 6–8) `refusal_classes.refusal_class` для
`scenario_limit.REFUSAL_ACTION` — `refusal_classes.ROLE_FIXES`, для
`GIT_REFUSAL_ACTION` и `RECORD_REFUSAL_ACTION` — `refusal_classes.OPERATOR_FIXES`,
все три действия — ключи `refusal_classes.REFUSAL_CLASSES`; в
`preflight.NOT_CHECKED` есть пункт с «предел сценариев»; в тексте
`inspect.getsource(fsm_advance.in_dev)` вызов `scenario_gate(conn` стоит после
вызова `form_gate(conn` и до вызова `_outcome_integrity_gate_refuses(conn`; в
тексте `inspect.getsource(fsm_advance.tests_writing)` вызов
`scenario_gate(conn` стоит после `_tests_writing_long_lived_gate(` и до
`_tests_writing_dry_collect_gate(`. Проверка перечней и порядка подключения —
форма критерия подключения, отдельного решения у неё нет; строка поверхности
дана для части о классах.
Поверхность решения: orchestrator.advance_gates.refusal_classes.refusal_class(action) -> str
Ловит мутацию: действия нет в перечне классов (цикл `auto` встаёт на отказе,
который чинит роль); сбой git отнесён к роли (шаги роли сгорают); вызов гейта
снят с `in_dev → verifying` либо поставлен после полных прогонов гейта по
исходам; гейт на выходе поставлен после сухого сбора.

AC-5. (сценарий; требование 5; связка «`approve` гейта SPEC — текст SPEC
задачи — запись пульта — журнал — FSM»; состояние — задача пульта на гейте
SPEC с годным разделом) На стенде гейта SPEC с настоящим `fsm.cmd_approve`
запись артели песочницы дополнена полем `scenarios`; SPEC задачи несёт раздел
«Долгоживущие сценарии» с одним пунктом критерия со связкой. Один `approve`:
задача в `tests_writing`; в журнале ровно одна запись
`scenario_limit.DECLARED_ACTION` от имени «operator», её текст равен пункту
раздела; запись стоит раньше записи перехода состояния. Критерий подключения:
исход команды на этом состоянии — запись, равная выводу
`approve_declaration` на том же входе; последовательность действий с журналом
и FSM, своего решения у критерия нет — строки поверхности нет, решение
держит критерий AC-3.
Ловит мутацию: запись не пишется вовсе (проверка молча не действует ни для
одной задачи); раздел SPEC не разбирается (записано «нет»); запись пишется от
имени роли; поле записи пульта не читается.

AC-6. (сценарий; требования 4, 6; связка «запись гейта SPEC в журнале — дифф
кодовой ветки в git — выход из `tests_writing` — FSM»; состояние — задача
пульта в `tests_writing` с тремя сценариями при пределе 2) На стенде выхода из
`tests_writing` с файлом модуля в зонах запись артели песочницы дополнена
полем `scenarios` с `fixtures: [real_git]`; в журнал задачи записано
объявление `store.journal` с действием `scenario_limit.DECLARED_ACTION` и
пунктом первого критерия SPEC стенда; кодовая ветка добавляет новый файл
модуля с функциями `test_ac1_one(real_git)`, `test_flow(real_git)` без метки
критерия, `test_ac2_three(real_git)` и `test_ac2_small()`, остальное по стенду
пропускает гейт долгоживущих файлов. Один `advance`: задача остаётся в
`tests_writing`; в журнале отказ действием `scenario_limit.REFUSAL_ACTION`;
деталь содержит «сценариев 3 при пределе 2», узлы трёх функций-сценариев с
`real_git`, находку «без метки критерия» у `test_flow`, находку о критерии
AC-2 у `test_ac2_three` и не содержит «::test_ac2_small»; вывод содержит
«разовые тесты»; записи `scenario_limit.COUNTED_ACTION` у задачи нет;
`tests_locked_sha` не записан. Критерий подключения: исход перехода на этом
состоянии равен исходу `gate_refusal` по выводу `branch_verdict`; своего
решения у критерия нет — строки поверхности нет, решения держат AC-1, AC-2 и
тесты ТА1а.
Ловит мутацию: гейт не подключён к выходу из `tests_writing`; гейт стоит
после закрепления тестов; сценарий без метки критерия в счёт не идёт либо
находкой не назван; запись счёта пишется при отказе; малая функция идёт в
счёт; исход `gate_refusal` не возвращён переходу.

AC-7. (разовый тест в документах задачи; требования 4, 6) На стенде перехода
из `in_dev` на настоящем git с полем `scenarios` в записи артели песочницы и
записью объявления в журнале: ветка несёт два сценария автора тестов с
метками названных критериев и третий, без метки критерия, добавленный
коммитом разработчика, — `advance` из `in_dev` оставляет задачу в `in_dev` с
отказом `scenario_limit.REFUSAL_ACTION`, деталь называет три узла и находку
«без метки критерия» у третьего; после удаления третьего — отказа этого
действия нет и есть запись `scenario_limit.COUNTED_ACTION` с «сценариев 2 из».
Критерий подключения перехода `in_dev → verifying` — факт задачи (разовая
группа), строки поверхности нет.
Ловит мутацию: гейт не подключён к `in_dev → verifying`; сценарий
разработчика без метки в счёт не идёт; запись счёта не пишется при проходе.

AC-8. (разовый тест в документах задачи; требования 4, 9) На стенде AC-6 та
же ветка у задачи без записи объявления, у задачи с `is_canary=1` и при записи
артели без поля — в журнале и выводе перехода нет ни `REFUSAL_ACTION`, ни
`COUNTED_ACTION`; ветка с одним сценарием с меткой названного критерия и
малой функцией при записи объявления и поле — отказа нет, есть запись
`COUNTED_ACTION` с «сценариев 1 из 2». Факт задачи (разовая группа), строки
поверхности нет.
Ловит мутацию: гейт проверяет задачу без объявления, канарейку либо запись
без поля; запись счёта не пишется при проходе; малая функция идёт в счёт.

AC-9. (разовый тест в документах задачи; требование 5) На стенде AC-5 — SPEC
с годным разделом «Долгоживущие сценарии» и негодной заявкой раздела
«Деление»: `approve` отклонён, записи `DECLARED_ACTION` нет; SPEC со строкой
«AC-1» без связки: `approve` отклонён, причина содержит «Долгоживущие
сценарии»; запись артели без поля: `approve` проходит, записи нет; файл
записей проектов песочницы испорчен: `approve` проходит, вывод содержит
«объявление сценариев не записано», записи нет. Факт задачи (разовая группа),
строки поверхности нет.
Ловит мутацию: запись пишется до отказа заявки на деление; ошибка раздела не
отклоняет `approve`; отсутствие поля либо нечитаемая запись проекта
отклоняют `approve`; строка о непрочитанной записи не печатается.

AC-10. (разовый тест в документах задачи; требование 9) Дифф ветки против
базы не трогает `scripts/guard.py`, `orchestrator/targets.py`,
`orchestrator/test_lint.py`, `orchestrator/advance_gates/test_form.py`,
`orchestrator/advance_gates/test_integrity.py`,
`orchestrator/advance_gates/tests_writing.py`; из файлов `tests/` изменён
только `tests/test_scenario_limit.py`, и только добавлением тестовых функций —
код вне добавленных функций и функции ТА1а в нём не изменены; в
`orchestrator/advance_gates/scenario_limit.py` строки функций ТА1а не
изменены. Факт задачи (разовая группа), строки поверхности нет.
Ловит мутацию: правка запрещённого файла; правка кода модуля либо функций
ТА1а в файле тестов; правка функций ТА1а в модуле.

## Долгоживущие сценарии

- AC-5 — `approve` гейта SPEC — текст SPEC задачи — запись пульта — журнал — FSM
- AC-6 — запись гейта SPEC в журнале — дифф кодовой ветки в git — выход из `tests_writing` — FSM

## Оценка объёма и деление

Сработавшие сигналы: файлов зоны 6 (порог 5); критериев приёмки 10 (порог
10); `budget_usd` 55 (порог $30).

Материал для решения Оператора — обоснование монолита (нарезка не
предлагается):
- ТЗ уже само — вторая часть деления прежнего ТЗ ТА1 (первая, ТА1а, слита);
  механика правил вынесена туда, здесь осталась только связка.
- Запись объявления на гейте SPEC (`fsm.py`) и гейт на переходах
  (`fsm_advance.py`, `scenario_limit.scenario_gate`) — две стороны одного
  контракта журнала `DECLARED_ACTION`: гейт без записи никогда не срабатывает
  (молча выключен), запись без гейта — мера без проверки. Классы отказов
  (`refusal_classes.py`) без гейта мертвы, а гейт без них оставляет отказ
  «чинит роль» классом «чинит Оператор» и останавливает цикл `auto`.
- Пункт `preflight.NOT_CHECKED` и тесты — по одной строке/функции на
  требование; отдельно они не мержимы осмысленно.
- Рамка Оператора в ТЗ — $55; при 10 критериях и 6 файлах зоны калибровка
  даёт ~45 плюс итерация ревью.

## Не входит

- Строка сверки признака с наблюдаемым числом процессов (пункт А2) и мера
  «число процессов тестов задачи»: источника числа запусков по тестам нет
  (`tests/sandbox.py` `_snapshot_processes` снимает живые процессы, счёта не
  ведёт); нужны плагин замера задачи 01M90M6KC2NZYE60J7VGYSK2H7 и его
  подключение к `orchestrator/advance_gates/acceptance.py` — отдельная задача.
- Значения перечня в записи пульта (`targets.yaml`), раздел «Долгоживущие
  сценарии» в `templates/SPEC.md`, правки `skills/spec-authoring.md`,
  `skills/test-authoring.md`, `skills/spec-audit.md`,
  `skills/review-checklist.md` по пунктам А2 и А4 — коммит Оператора в том же
  сдвиге пина.
- Перечень у внешних проектов: поле читается только у записи пульта.
- Проверка поля `scenarios` и его имени в `doctor` — отдельная малая задача
  (решение Оператора 04.12.2026); проверки при загрузке записи
  (`orchestrator/targets.py`) нет.
- Второй рубеж на гейте слияния и проверка в `amend-tests` (решение Оператора
  04.12.2026).
- Отдельный класс отказа для случая, когда сверх предела — только изменённые
  существующие функции: класс «чинит роль» остаётся (решение Оператора
  04.12.2026).
- Подъём предела после гейта SPEC (строка мандата в ANSWER либо команда):
  канала нет (решение Оператора 04.12.2026).
- Проверка формы раздела в `scripts/guard.py` на переходе
  `spec_writing → spec_gate`.
- Исполнение проверки в предпроверке автора тестов по незакоммиченному
  черновику: предпроверка только называет её в `NOT_CHECKED`.
- Правка пунктов А2 и А4 `docs/adr/0033-test-suite-rules.md` и отметка
  исполнения — коммит Оператора после слияния.
- Новые стенды и фикстуры уровня модуля в `tests/`; правка `tests/sandbox.py`,
  `tests/fixtures.py` и прочих существующих файлов `tests/`, кроме дописывания
  функций в `tests/test_scenario_limit.py`.
- Зелёный полный набор `tests/` (существующие тесты не меняются и остаются
  зелёными — по ТЗ это держится тем, что запись артели песочниц поля
  `scenarios` не несёт, `tests/sandbox.py` `seed_artel_targets`), зелёный CI
  ветки, неизменность защищённых путей и непревышение бюджета — их держит
  пульт.

Только чтение: `orchestrator/` вне зон (в том числе `orchestrator/targets.py`,
`orchestrator/repo_context.py`, `orchestrator/gitcmd.py`,
`orchestrator/store.py`, `orchestrator/workspace.py`,
`orchestrator/test_lint.py`, `orchestrator/fsm_merge_gate.py`,
`orchestrator/advance_gates/_base.py`, `orchestrator/advance_gates/test_form.py`,
`orchestrator/advance_gates/test_integrity.py`,
`orchestrator/advance_gates/tests_writing.py`,
`orchestrator/advance_gates/acceptance.py`), `scripts/` (в том числе
`scripts/guard.py`), `tests/sandbox.py`, `tests/fixtures.py`,
`tests/test_fsm_spec_gate_path_check.py`,
`tests/test_01m8se352g4bym2tdh4ghyyn86_module_exit.py`,
`tests/test_01m5aqh8m2dkbv30nby86j34a7_fail_to_pass.py`,
`tests/test_01m42pencs26d0656x8fr7dfa7_gitcmd_explicit_repo.py`,
`docs/adr/0033-test-suite-rules.md`.

## Материалы

- `tasks/01M937CTE780M4NFB842NJQCYV/TZ.md` — ТЗ ТА1б (факты 1–12, риски).
- `docs/adr/0033-test-suite-rules.md`, поправка 02.12.2026, пункты А2, А4.
- ТЗ ТА1а (`TZ-TA1a-scenario-rules.md`), отчёт `CHECK-TA1-scenario-limit.md`.
