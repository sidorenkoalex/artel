---
task: 01M8RMM649BJKFCAQ894XBYFW5
type: spec
author_role: analyst
status: ready
schema_version: 5
zones: scripts/guard.py, orchestrator/advance_gates/acceptance.py, orchestrator/pull.py, orchestrator/fsm_autogate.py, orchestrator/plank_run.py, tests/
merge_after: 01M8Q3Y2VWRMR3QRSP3RKVEBE4
budget_usd: 30
---

# SPEC: прогоны и проверка критериев по перечню функций задачи

## Контекст
ADR-0033 п.7 разрешает новому долгоживущему тесту задачи быть функцией в
файле тестов модуля (`tests/test_<модуль>.py`), п.9 — принадлежность теста
задаче определяется перечнем функций задачи (задача Т5,
01M8Q3Y2VWRMR3QRSP3RKVEBE4: `acceptance.long_lived_functions_manifest`,
`guard.long_lived_function_digests`). Читатели перечня файлов сегодня берут
его ключи как список целых файлов: прогон на `in_dev → verifying`
(`_acceptance_run_body`), прогон после подтяжки main (`orchestrator/pull.py`),
тексты автогейта приёмки (`orchestrator/fsm_autogate.py`), файлы критериев
(`acceptance.criterion_files`, долгоживущие — по шаблону имени и чтением
`run_cwd / rel`) и аргумент `plank-run` (`plank_run._long_lived_arg`, только
по шаблону имени). Функции задачи в общем файле этими местами либо не
видны (критерий молча выпадает из проверки), либо, если дать файл целиком,
чужие функции файла покрывают критерии задачи и вносят свои пометки. Задача —
часть Т6б деления Т6 (решение Оператора Т6-4).

Термин: **общий файл задачи** — файл с функциями перечня функций задачи,
которого нет в перечне файлов задачи.

## Требования

1. **Цели прогона.** Публичная функция
   `acceptance.long_lived_targets(task_id, t, target) -> tuple[list[str] | None, str]`
   в `orchestrator/advance_gates/acceptance.py` возвращает отсортированный
   список: пути перечня файлов и идентификаторы перечня функций, чей путь
   (часть до первого `::`) не в перечне файлов; идентификатор
   `путь::функция` или `путь::Класс::метод` — он же узел pytest. Ошибка любого
   из двух чтений (перечня файлов, перечня функций) — `(None, причина)`.
   Ответ «перечня функций нет» — ровно ключи перечня файлов, как сегодня.
   Каждое место, которое зовёт эту функцию или функцию требования 2,
   обрабатывает `(None, причина)` так же, как сегодня ошибку чтения перечня
   файлов в нём: прогон на `in_dev → verifying` — как при ошибке чтения
   перечня в `_acceptance_run_body` (раньше него отказывает сверка Т5 в
   `orchestrator/fsm_advance.py`, читающая тот же перечень функций);
   подтяжка — отказ, как сегодня в `orchestrator/pull.py` при непрочитанном
   перечне; автогейт — ошибка источников, как сегодня при непрочитанном
   перечне файлов.
2. **Тексты для критериев.** Публичная функция
   `acceptance.long_lived_texts(task_id, t, target) -> tuple[list[tuple[str, str]] | None, str]`
   возвращает пары (цель, текст) с головы кодовой ветки: у файла перечня
   файлов — весь текст файла, у функции общего файла — текст её строк по ТЗ
   Т5, требование 2 (от первого декоратора, без декораторов — от строки
   `def`, по `end_lineno` узла включительно). Номера критериев и пометки
   функции общего файла считаются только по её тексту. Ошибка чтения —
   `(None, причина)` с обработкой по требованию 1.
3. **Прогон на `in_dev → verifying` и после подтяжки main** берёт цели
   требования 1: функции общих файлов идут узлами, а не файлами целиком;
   отчёт о времени — по файлу узла; повторы с зерном — по тем же целям;
   карточка итога называет цели. Проверка критериев по записям прогона
   (`criterion_files`) у функции общего файла берёт номера из её текста и её
   записи прогона по её узлу: компонент узла — компонент проекта задачи, в
   долгоживущем каталоге (`long_lived_dir`) которого лежит файл узла (часть
   до первого `::`); текст — строки функции (требование 2) с головы кодовой
   ветки, файл узла — по пути без `::…`. Узел, для которого компонент не
   найден или текст функции не прочитан, — не пропуск, а отказ действием
   `BRANCH_CRITERION_REFUSAL_ACTION` с узлом и причиной. У файлов перечня
   файлов и файлов планки — прежний выбор компонента и прежний пропуск. У
   задачи без общих файлов прогоны, записи журнала и тексты прежние.
4. **Автогейт приёмки** берёт тексты долгоживущих тестов из требования 2
   (поиск пометок manual и skip — по этим текстам).
5. **`plank-run`.** Аргумент допустим как свой долгоживущий тест задачи,
   если он: (а) долгоживущий файл задачи по шаблону имени, как сегодня;
   (б) идентификатор из перечня функций задачи; (в) путь файла модуля задачи
   или его узел `<путь>::…`. Файлы модуля задачи — публичная функция
   `guard.module_test_files(zones: list[str]) -> list[str]`: элементы зон
   (`zones` и `zones_extension` строки задачи), которые являются путём ровно
   одного файла `tests/test_<имя>.py` с `<имя>` из `[a-z0-9_]+`, не защищены
   (`config.is_protected_path`) и чьё `<имя>` не начинается с идентификатора
   задачи (26 знаков алфавита идентификаторов задач и `_`). Каталог
   (`tests/`) и маска файлом модуля не являются. (б) и (в) — только у задач
   артели; у внешнего проекта — прежний выбор.
6. **Не меняются:** перечень файлов, функция его чтения
   (`acceptance.long_lived_manifest`) и её ответы; пакет ревью
   (`orchestrator/review.py`) — общий файл остаётся в диффе; правило «только
   добавление», чекпоинт и выход из `tests_writing`; `amend-tests`.
   `criterion_files` сохраняет подпись. Закрытые функции модулей зон, которые
   зовут или подменяют существующие тесты, сохраняют имена и подписи, в том
   числе: в `orchestrator/advance_gates/acceptance.py` —
   `_acceptance_lock_refuses`, `_acceptance_run_body`,
   `_acceptance_run_refuses`, `_long_lived_manifest_refuses`; в
   `orchestrator/pull.py` — `_materialize_and_run_plank`,
   `_auto_resolve_conflict`, `_clean_worktree_before_merge`,
   `_conflicting_files`, `_doc_only_main_advance`, `_is_doc_path`,
   `_line_count`, `_map_journal_detail`, `_merge_conflict_note`,
   `_resolve_map_stage`, `_run_merge`, `_side_added_lines`; в
   `orchestrator/fsm_autogate.py` — `_maybe_autogate_acceptance`,
   `_autogate_conditions`, `_acceptance_manual_criteria`,
   `_acceptance_pull_merge_commits`, `_acceptance_checklist_detail`,
   `_log_acceptance_checklist`, `_plank_rule_refusal`, `_plank_sources`;
   закрытые функции `scripts/guard.py`, которые зовут тесты, — без
   изменений. Закрытые функции, которых тесты не зовут, но через которые идут
   названные пути (`_seed_repeats_escalate`, `_branch_criteria_refuses`,
   `orchestrator/plank_run.py::_long_lived_arg`), меняются внутри, имена и
   подписи сохраняют.
7. **Форма тестов.** Тесты — в новых долгоживущих файлах задачи, стиль
   pytest, через публичные имена `acceptance.long_lived_targets`,
   `acceptance.long_lived_texts`, `acceptance.criterion_files`,
   `guard.module_test_files`, `plank_run.request_file_refusal`,
   `fsm.cmd_advance`. Правило файла модуля — малыми тестами без git;
   остальное — на песочнице с настоящим git по образцам
   `tests/test_long_lived_transitions.py` и
   `tests/test_outcome_components_module.py`; лок с общим файлом тест строит
   сам. Настоящая база пульта, записи проектов и сеть не используются. Каждый
   тест несёт строку «Ловит мутацию: …».

## Критерии приёмки

AC-1. Цели и тексты. Лок с перечнем файлов `[A]` и перечнем функций — две
функции `A` и две функции общего файла `S` (функция модуля `f` и метод `m`
класса `C`): `long_lived_targets` даёт ровно цели `A`, `S::f`, `S::C::m`
отсортированным списком и пустую причину; `long_lived_texts`
даёт весь текст `A` и тексты двух функций `S` без остального текста `S`. Лок
без перечня функций — цели равны ключам перечня файлов. Испорченный перечень
функций — `(None, причина)` у обеих функций. Ловит мутацию: `S` целиком в
целях или текстах; функции `A` повторены узлами; ошибка чтения трактуется как
«функций нет».
Поверхность решения: orchestrator.advance_gates.acceptance.long_lived_targets(task_id, t, target) -> (list[str] | None, str)
Поверхность решения: orchestrator.advance_gates.acceptance.long_lived_texts(task_id, t, target) -> (list[tuple[str, str]] | None, str)

AC-2. Прогон на `in_dev → verifying`: в `S` функция задачи и функция другой
задачи. Красная функция задачи — `fsm.cmd_advance` отказывает действием
«приёмочные тесты» с её узлом в выводе; красная функция другой задачи при
зелёной функции задачи — прогон зелёный, переход не отклонён прогоном
приёмки. Критерий подключения: исход перехода задаёт выбор целей
`long_lived_targets` (AC-1), отдельного решения у самой последовательности
прогона нет. Ловит мутацию: `S` гоняется целиком; функции общего файла не
гоняются вовсе.

AC-3. Критерии по функции: в `S` функция другой задачи `test_ac1_…` и
функция задачи `test_ac2_…`. `criterion_files` даёт у функции задачи только
критерий 2 с компонентом проекта задачи. При записи проекта песочницы, где ни
у одного компонента долгоживущий каталог не содержит `S`, и, отдельным
случаем, у узла, текст функции которого не прочитан (блоб подменён на сбой
чтения), проверка критериев по записям прогона на `in_dev → verifying`
(`fsm.cmd_advance`) отказывает действием `BRANCH_CRITERION_REFUSAL_ACTION` с
узлом в выводе, а не проходит. Ловит мутацию: номера по всему тексту `S`;
узел пропущен из-за того, что компонент ищется по шаблону имени файла или
текст читается с диска по пути с `::`.
Поверхность решения: orchestrator.advance_gates.acceptance.criterion_files(task_id, tdir, run_cwd, rule, profiles, long_lived, target) -> list[CriterionFile]

AC-4. Подтяжка main: после подтяжки main в ветку задачи прогон идёт по целям
требования 1 — красная функция задачи в `S` даёт отказ подтяжки. Критерий
подключения: исход задаёт выбор целей `long_lived_targets` (AC-1), отдельного
решения у последовательности подтяжки нет. Ловит мутацию: подтяжка гоняет
прежний список файлов.

AC-5. Автогейт: пометка `AC-2: manual` в тексте функции задачи в `S` —
автогейт приёмки (`fsm.cmd_advance`) не одобряет приёмку и называет критерий
2; та же пометка в функции другой задачи того же файла — на решение
автогейта не влияет. Критерий подключения: тексты для поиска пометок даёт
`long_lived_texts` (AC-1). Ловит мутацию: тексты целых файлов; функции
общего файла не читаются.

AC-6. Файл модуля и `plank-run`. `guard.module_test_files`:
`tests/test_amend.py` — файл модуля; `tests/`, `tests/test_*.py`,
`tests/sub/test_x.py`, `tests/sandbox.py`, `tests/test_invariants.py`,
`tests/test_<26 знаков id>_x.py` — нет (набор имён от зерна, зерно
печатается). `plank_run.request_file_refusal` возвращает пустую строку для
идентификатора перечня функций задачи и для узла файла модуля из зон задачи;
путь в `tests/`, не названный в зонах и не свой по шаблону имени, — прежний
отказ; задача внешнего проекта с тем же путём в зонах — прежний отказ. Ловит
мутацию: файл модуля по каталогу зоны; защищённый файл признан файлом
модуля; старый файл с номером задачи признан файлом модуля.
Поверхность решения: scripts.guard.module_test_files(zones: list[str]) -> list[str]
Поверхность решения: orchestrator.plank_run.request_file_refusal(conn, task_id, file_arg) -> str

## Оценка объёма и деление
Сработавшие сигналы: число файлов зоны кода — 5 (`scripts/guard.py`,
`orchestrator/advance_gates/acceptance.py`, `orchestrator/pull.py`,
`orchestrator/fsm_autogate.py`, `orchestrator/plank_run.py`) ≥ 5;
`budget_usd` 30 ≥ $30 (рамка Оператора из ТЗ).

Материал для решения «монолит»: задача уже часть Т6б деления Т6 (решение
Оператора Т6-4). Все читатели перечня файлов переходят на одну пару функций
целей и текстов (требования 1–2); разрез по читателям оставил бы
промежуточное состояние, где одни рубежи гоняют функцию общего файла узлом,
а другие (критерии, автогейт) судят по тексту целого файла или пропускают
её — именно то расхождение, которое задача устраняет. Отделимой выглядит
только часть `plank-run` (требование 5, `scripts/guard.py` +
`orchestrator/plank_run.py`, AC-6) — она не зависит от остальных и мержима
отдельно; Оператор решает, резать ли её.

## Обоснование зависимостей мержа
- `01M8Q3Y2VWRMR3QRSP3RKVEBE4` — задача Т5 (перечень функций), названная
  строкой ТЗ «Порядок: после задачи Т5»: функции этой задачи читают её
  перечень функций и правило строк функции. Т5 уже в `done`.

## Не входит
- Защита кода вне тестовых функций — часть Т6а-1; `amend-tests` в общем
  файле — часть Т6а-2.
- Право автора тестов дописывать функции в файл модуля, чекпоинт, выход из
  `tests_writing`, обязательный артефакт шага и предпроверка роли — часть
  Т6в.
- Изменение очереди занятости зон и гейта зон (общая зона `tests/` у
  артели остаётся).
- Задачи внешних проектов (у них — прежний выбор во всех местах).
- Пакет ревью, перечень файлов и функция его чтения (требование 6).
- Неизменность существующих тестов (`tests/`, в том числе тестов Т5 —
  функции `tests/test_shared.py` её песочницы зелёные и проходят узлами)
  держит пульт полным зелёным набором; покраснение существующего теста —
  эскалация с его именем, без правки.

## Материалы
- Только чтение (из ТЗ): `docs/adr/0033-test-suite-rules.md`, `orchestrator/acceptance.py`,
`orchestrator/dry_run.py`, `orchestrator/preflight.py`,
`orchestrator/retro.py`, `orchestrator/runner.py`,
`orchestrator/suite_run.py`, `orchestrator/artel.py`,
`orchestrator/checkpoint.py`, `orchestrator/auto.py`,
`orchestrator/catalog.py`, `orchestrator/ci.py`, `orchestrator/models.py`,
`orchestrator/advance_gates/capacity.py`, `orchestrator/review.py`,
`orchestrator/advance_gates/tests_writing.py`,
`orchestrator/advance_gates/zones.py`, `orchestrator/zone_lock.py`,
`orchestrator/config.py`, `orchestrator/project_profile.py`,
`orchestrator/fsm_advance.py`, `orchestrator/fsm.py`, `orchestrator/amend.py`,
`orchestrator/schema.py`, `orchestrator/gitcmd.py`,
`orchestrator/workspace.py`, `orchestrator/artifact_branch.py`,
`orchestrator/store.py`, `targets.yaml`, `tests/sandbox.py`,
`tests/test_zone_lock.py`, `tests/test_long_lived_transitions.py`,
`tests/test_outcome_components_module.py`, `tests/test_plank_run_edges.py`.
- `tasks/01M8RMM649BJKFCAQ894XBYFW5/TZ.md`.
- `docs/adr/0033-test-suite-rules.md` пп.7, 9.
- Код Т5: `orchestrator/advance_gates/acceptance.py::long_lived_functions_manifest`,
  `scripts/guard.py::long_lived_function_digests` (правило строк функции),
  `scripts/guard.py::parse_long_lived_functions_manifest`.
- Нынешние места: `acceptance.criterion_files` (долгоживущие — цикл по
  `long_lived`), `_acceptance_run_body`, `orchestrator/pull.py`
  (прогон после подтяжки), `orchestrator/fsm_autogate.py` (тексты,
  пометки manual/skip), `orchestrator/plank_run.py::_long_lived_arg`,
  `request_file_refusal`.
