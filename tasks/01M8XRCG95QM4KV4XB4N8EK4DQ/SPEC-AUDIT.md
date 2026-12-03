---
task: 01M8XRCG95QM4KV4XB4N8EK4DQ
type: spec_audit
author_role: spec_auditor
status: ready
verdict: concerns
signals: в) пути-признаки (тесты): tests/, tests/fixtures.py, tests/sandbox.py, tests/test_01m8q3y2vwrmr3qrsp3rkvebe4_amend_functions.py, tests/test_01m8q3y2vwrmr3qrsp3rkvebe4_manifest_boundaries.py, tests/test_01m8rmm0e4vhef5cdce1nrey70_module_code_gate.py, tests/test_01m8rvd3atst7ns041nse3wmxf_amend_shared.py, tests/test_01m8se352g4bym2tdh4ghyyn86_module_exit.py, tests/test_git_fixation.py, tests/test_long_lived_transitions.py; в) защищённые пути: docs/invariants.md; г) budget_usd 70 ≥ 45; д) ТЗ ссылается на ADR: ADR-0002, ADR-0033.
spec_sha: 0bbb0c820ba29c35075d4659fde7e74f64d103d8
schema_version: 5
---

# SPEC-AUDIT: семейство RealPultGitTest на стенде копией шаблона

Глубина — полный разбор. Код сверен на рабочей копии ветки (HEAD 1e813f7fb).
Sha содержимого SPEC.md пересчитан: `0bbb0c820ba2…` — совпадает с миссией.

## ТЗ и SPEC
Требования 1–6 ТЗ, абзац «Состояние стенда…», AC-1…AC-5, зоны, «Не входит»
и мандат перенесены в SPEC без потерь и без добавлений сверх ТЗ. SPEC
дополнительно называет то, что ТЗ оставило аналитику: имя помощника
`_pult_stand_template` (SPEC.md:44) и имена атрибутов `BASE_FILES`,
`BASE_MESSAGE`, `INITIAL_STATE`, хук `before_base` (SPEC.md:69-79), а также
способ обновления индекса (SPEC.md:52-54). ANSWER-n.md нет; раздела «Решения
Оператора на гейте SPEC» в брифе нет.

Расхождений по содержанию нет. Дефекты, которые SPEC унаследовала от ТЗ
дословно (размещение AC-5, эталон AC-1, ссылка на перечень части «а»),
разобраны ниже: SPEC их не исправляет, а исправить их без отступления от
ТЗ аналитик не может — поэтому вердикт concerns, а не fail.

## Факты против кода
Подтвердилось:
- `tests/sandbox.py:1376` `_stand_env_key`, `:1390` `_template_dir`,
  `:1447` `no_stand_templates` (декоратор на 1446), `:1461`
  `count_git_launches`; `_SANDBOX_CONFIG_DIR` — `tests/sandbox.py:434`,
  `tempfile.mkdtemp` в системном временном каталоге, удаляется `atexit`;
  `_REAL_RUN`/`_REAL_POPEN` — `:959-960`; `_clone_stub_template` — `:1785`;
  `_project_stand_template` — `:1404`; копии части «а» с
  `ignore_patterns("*.lock")` — `:1293-1297`.
- `RealPultGitTest` — `tests/test_git_fixation.py:529`, `setUp` — `:541`,
  шаги `git init`…`git commit` — `:549-575`, `_provision_stub_venv` —
  `:495` (пишет `requirements.lock` и `.artel/venv/bin/python{,3}` с
  абсолютными путями, `mkdir(parents=True)` без `exist_ok`),
  `PATCHED_ATTRS` — `:162`. Классы инварианта 25: `ApproveByShaTest` `:809`,
  `IntegrityIncidentBlocksRunTest` `:913`, `FsmDecidesOnlyOnFixedHashesTest`
  `:940` (наследники `RealPultGitTest`), `ExternalApproveDoesNotCommitOthersWorkInProgressTest`
  `:402` (наследник `TmpRootTest`); докстринг `:10-14`.
- `_TransitionSandbox.setUp` — `tests/test_long_lived_transitions.py:150-171`
  (`git add tests`, сообщение `"база: существующие tests/"`, состояние
  `tests_writing`, `assertIsNone` на отказе `workspace.ensure`).
- Наследники: `FunctionsSandbox` `tests/test_01m8q3y2vwrmr3qrsp3rkvebe4_manifest_boundaries.py:146`,
  `ModuleCodeSandbox` `tests/test_01m8rmm0e4vhef5cdce1nrey70_module_code_gate.py:180`
  (состояние `in_dev`, `:209`), `AmendSharedSandbox`
  `tests/test_01m8rvd3atst7ns041nse3wmxf_amend_shared.py:253`,
  `AmendFunctionsSandbox` `tests/test_01m8q3y2vwrmr3qrsp3rkvebe4_amend_functions.py:131`
  (`tests/test_base.py`, `"база: tests/"`, `functions`/`own_text` — `:162-163`,
  до `set_row` `:164`); у всех — `RealPultGitTest.setUp(self)`,
  `random.randrange(1 << 30)`, `RuntimeError` на отказе `ensure`. Генератор до
  `functions` не используется — подтверждено.
- `ModuleSandbox` — `tests/test_01m8se352g4bym2tdh4ghyyn86_module_exit.py:190`,
  зовёт `super().setUp()` и дальше `self.rng` — после правки получает зерно-литерал
  через `FunctionsSandbox`, сам не меняется.
- Правило зерна: `_seeded_call` — `orchestrator/test_lint.py:312-317`,
  `random_input_findings` — `:355-393` (судит только функции, отличные от
  базы по `ast.dump`); методы объекта-генератора находок не дают.
- Пороги деления: `SPLIT_SIGNAL_ZONE_FILES = 5` (`orchestrator/config.py:686`),
  `SPLIT_SIGNAL_BUDGET_USD = 60` (`:704`); `tests/` — `COMMON_ZONES` (`:993`).
- Факт 8 ТЗ: `orchestrator/gitcmd.py:1611/1624`, `orchestrator/fixation.py:330`
  — верно; `functools.cache`/`lru_cache` в `orchestrator/` нет.
- Инварианты 37/42 — `docs/invariants.md:67`, `:72`; тест
  `tests/test_invariants.py:2920` сверяет узел `PATCHED_ATTRS` по имени класса.

Опыт (Факт 7, способ требования 2) — во временном каталоге вне репозитория,
`timeout` на каждом git: репозиторий с коммитом скопирован `shutil.copytree(...,
dirs_exist_ok=True)` поверх каталога с игнорируемым `.artel/` и
неотслеживаемым `targets.yaml`, затем `requirements.lock` переписан (как
`_provision_stub_venv`). `git diff-files --quiet` → 1, `git diff-index --quiet
HEAD` → 1; после одного `git update-index -q --refresh` (код 0) — оба 0;
`git status --porcelain --ignored` → только `!! .artel/`; файлов `.git/objects`
с `st_nlink > 1` нет. Утверждение SPEC.md:50-54 подтверждено.

Не подтвердилось / не определено SPEC:
- Ф-1. Форма AC-5 «отдельный класс в конце `tests/test_git_fixation.py`»
  (SPEC.md:219-233) несовместима с действующими гейтами — см. «Пути обхода
  гейтов», отклонение О-1. Проверено вызовом `guard.appended_test_functions`
  на базе файла: добавленный класс с одним тестовым методом даёт
  `tests/test_git_fixation.py: код вне тестовых функций изменён`; добавленная
  функция модуля — без ошибки.
- Ф-2. Подпись и возврат `_pult_stand_template` не заданы (SPEC.md:44-49), хотя
  AC-3 и AC-5 обязаны знать каталог шаблона (О-4).

## Проверяемость критериев
Красная фаза: у каждого случая первая строка — `assert hasattr(test_git_fixation,
"_pult_stand_template")`; до кода тест падает провалом проверки, ничего не
запуская. Рекурсии, порождения процессов и меняющих команд против настоящего
репозитория нет: AC-3 читает настоящий репозиторий только `for-each-ref`/
`status` (инвариант 33 — не пишет). Раздела «Зелёный с рождения» нет, и он не
нужен: до кода не проходит ни один критерий. «Поверхность решения» —
у каждого AC есть фраза, почему её нет (форма тестового стенда), — соответствует
skills/spec-authoring.md. Раздела «Меняемое поведение» нет — смен ожидаемых
литералов утверждений задача не делает (верно по коду).

| Критерий | Проверяем | Ловимая мутация |
|---|---|---|
| AC-1 | да, с оговоркой О-2 | лишний/недостающий файл шаблона (`requirements.lock`, `targets.yaml`); индекс не обновлён; заглушка окружения из шаблона с чужим корнем; ключ без окружения (отдельный случай с `GIT_AUTHOR_*`/`GIT_COMMITTER_*` ловит в обоих порядках прогрева). НЕ ловит заявленную мутацию «наследник строит базу с другим файлом/сообщением/состоянием» (SPEC.md:173-174): обе стороны сравнения — новый код наследника |
| AC-2 | да | шаблона нет / ключ не совпадает (git на каждый тест); шаги `init`…`commit` остались; помощник всегда отдаёт `None` (путь обхода через «прежний путь» — ловит именно AC-2) |
| AC-3 | да, при условии О-4 | копия делит файлы/объекты с шаблоном; шаблон отдан путём и правится тестом; шаблон вне `_SANDBOX_CONFIG_DIR`. Пусто проходит, если шаблона нет (`_stand_env_key() is None`), — нужно утверждение «шаблон построен» |
| AC-4 | да, кроме одной заявленной мутации | наследник в обход родителя (счётчик вызовов `_TransitionSandbox.setUp`), неверные умолчания, зерно снова случайное. НЕ ловит заявленную «хук вызван после построения базы» (SPEC.md:215-216): зерно и генератор на базу не влияют, `functions`/`own_text` считаются после `super().setUp()` — наблюдаемое состояние то же |
| AC-5 | форма невыполнима (О-1) | жёсткие ссылки, `clone --shared`/`--reference` (alternates); пусто проходит без шаблона, как AC-3 |

## Зоны
Зоны (шесть файлов) покрывают всё, что заставляют менять требования 1–6;
все — под `tests/` (`COMMON_ZONES`). Защищённых путей (`config.PROTECTED_PATHS`,
`orchestrator/config.py:871`) задача не трогает; `docs/invariants.md`,
`tests/test_invariants.py`, `tests/sandbox.py`, `tests/fixtures.py` — только
чтение и не меняются. Песочница ролей не расширяется. Регенерация
`docs/codebase-map.md` (общая зона) — штатно.

Зонная проблема одна — О-1: AC-5 в зонном файле, где разработчик обязан менять
код вне тестовых функций, делает этот файл «общим файлом задачи» для гейта
кода вне функций.

## Матрица неослабления
Поиск по `tests/` по именам: `RealPultGitTest` наследуют классы 22 файлов
семейства; `_TransitionSandbox`/четыре наследника зовут ещё
`tests/test_amend_long_lived.py:83`, `tests/test_amend_shared_traceability.py:23`,
`tests/test_01m8w8s2rtqnm3bg6yggkm585k_no_repeats.py:79`,
`tests/test_01m8rmm649bjkfcaq894xbyfw5_targets_texts.py:86`,
`tests/test_01m8rmm649bjkfcaq894xbyfw5_advance_runs.py:96`,
`tests/test_01m8se352g4bym2tdh4ghyyn86_module_exit.py:190`. Ни один не
обращается к `_provision_stub_venv`, `ARTEL_TARGETS_YAML`, `self.seed` как к
случайному значению или к содержимому `_SANDBOX_CONFIG_DIR`; имена
`BASE_FILES`/`BASE_MESSAGE`/`INITIAL_STATE`/`before_base` в семействе не заняты
(`BASE_FILES` есть только как константа модуля чужого файла
`tests/test_01m466zerxqkxtr5rqcdyvdzjq_plan_appendix_ci_pr.py:56`). Тестов,
которые сломаются от правки без мандата, по коду не найдено. Утверждений
подготовки задача не теряет (у `RealPultGitTest.setUp` и четырёх наследников
утверждений нет, `assertIsNone` `_TransitionSandbox` остаётся и наследуется) —
гейт неослабления, по коду `guard.weakened_helpers`, находки дать не должен;
`guard.changed_classes` назовёт `_TransitionSandbox` и наследников (новый метод
`before_base`), что ведёт к поиску вызывающих, а не к находке. Мандат ТЗ
поэтому страховочный; SPEC не перечисляет его элементов (О-6).

| Что меняется | Какое свойство сейчас держит (тест, гейт, лимит, проверка — файл:строка) | Остаётся ли свойство после изменения | Чем покрыто после (тест файл:строка) или «не покрыто» | Решение |
|---|---|---|---|---|
| `tests/test_git_fixation.py::RealPultGitTest::setUp` — копия шаблона вместо `init`…`commit` | свежий изолированный репозиторий пульта на тест; держатели инварианта 25 `tests/test_git_fixation.py:809`, `:913`, `:940` | да | AC-1 (равенство стенда), AC-3 (изоляция), AC-5 (нет общих файлов) + полный набор 336 тестов без правки тел | мандат CR-3б |
| то же — индекс копии | чистота дерева пульта после подготовки (`diff-files`/`diff-index` = 0) | да | AC-1 (коды возврата в состоянии стенда); способ подтверждён опытом | — |
| `_GitFixationTmpRootTest.PATCHED_ATTRS` | инвариант 37, `tests/test_invariants.py:2920` | да, литерал не меняется | тот же тест без правки | — |
| `tests/fixtures.py` | инвариант 42, `tests/test_invariants.py:3266` | да, файл не меняется | тот же тест без правки | — |
| `tests/test_long_lived_transitions.py::_TransitionSandbox::setUp` — параметры атрибутами | стенд 10+12+прочих тестов переходов: файл, сообщение базы, `tests_writing` | да, при умолчаниях SPEC.md:69-76 | AC-4 (литералы), AC-1 (только копия против прежнего пути — см. О-2) | мандат CR-3б |
| `setUp` четырёх наследников — `super().setUp()` вместо повтора тела | стенды 42+39+39+16 тестов и их наследников | да | AC-4; AC-1 — с оговоркой О-2 | мандат CR-3б |
| зерно наследников: `random.randrange` → литерал `20261203` | разнообразие входов от прогона к прогону (до А5) | меняется по правилу А5 ADR-0033: вход фиксирован, проверки прежние | AC-4 (печать и `functions`/`own_text` от литерала); полный набор на одном зерне | мандат CR-3б; ослабления нет — требование ADR-0033 А5 |
| отказ `ensure` у наследников: `RuntimeError` → `assertIsNone` | тест не проходит с текстом причины | да (в фикстуре `_sandbox` оба — ошибка подготовки, `tests/fixtures.py:42-50`) | наследуемый `assertIsNone` `tests/test_long_lived_transitions.py:164` | — |
| AC-5 в `tests/test_git_fixation.py` | гейт кода вне функций общего файла, `orchestrator/advance_gates/module_code.py:152-161`; правило дописывания, `scripts/guard.py:5299-5300` | гейты не ослабляются, но откажут задаче | — | О-1, решение Оператора |

## Пути обхода гейтов
- О-1 (основное). AC-5 в `tests/test_git_fixation.py` (SPEC.md:219-233)
  сталкивается с двумя гейтами:
  1) на выходе из `tests_writing` новый класс `unittest` меняет сумму кода вне
     тестовых функций файла: `scripts/guard.py:5299-5300`
     (`appended_test_functions`, проверено вызовом) — отказ. Функция уровня
     модуля проходит это правило, но нарушает «стиль файла» (ADR-0033 п.12,
     смешение стилей запрещено) и «отдельный класс» SPEC;
  2) любая функция AC-5 из перечня функций делает файл «общим файлом задачи»
     (`orchestrator/advance_gates/module_code.py:5-10`, `_shared_scope`
     `:66-80`), и на `in_dev -> verifying` правка `RealPultGitTest.setUp` и
     новый `_pult_stand_template` в том же файле дают находку «код вне тестовых
     функций изменён веткой против базы» (`:152-161`); снять её может только
     Оператор `amend-tests` с приёмом кода вне функций (`orchestrator/amend.py:750-763`, флаг `accept_module_code`).
  Оговорка SPEC «если такой формы не выходит — AC-5 разовый» (SPEC.md:231-233)
  ссылается только на `scripts/guard.py:4112-4369` и решается автором тестов до
  лока; вторая половина проблемы проявится после лока, у разработчика. Буквальное
  исполнение SPEC ведёт либо к остановке на гейте, либо к соблазну обойти гейт
  (правка кода вне функций через `amend-tests` ради собственной задачи).
  Варианты: (а) AC-5 сразу разовый, долгоживущих тестов задача не добавляет
  (ТЗ это допускает); (б) AC-5 — новый долгоживущий файл задачи
  `tests/test_01m8xrcg95qm4kv4xb4n8ek4dq_*.py` в стиле pytest (зона — общая
  `tests/`), требование 6 «правка — только…» дополняется им; (в) оставить
  место и заранее объявить `amend-tests` с приёмом кода вне функций.
  Дефолт аудитора — (а).
- О-3. AC-4 заявляет мутацию «хук вызван после построения базы», которую его
  наблюдения не ловят — исполнитель может вызвать `before_base` где угодно, и
  критерий останется зелёным. Нужна явная проверка порядка (например, хук-шпион
  фиксирует, что `main` ещё без коммита базы / `init_bare_origin` ещё не звался)
  либо снятие заявки.
- О-2. AC-1 с эталоном «внутри `no_stand_templates()`» сравнивает новый код
  наследника с ним же: исполнитель может изменить базу наследника (например,
  порядок `workspace.ensure` и коммита базы, отсутствие пуша в origin), и AC-1
  останется зелёным; AC-4 проверяет лишь голову `main`, тексты файлов,
  состояние, планку, `own` и зерно, но не origin, рабочую копию и `base_sha` как
  позицию. Фраза SPEC.md:164-165 «в эталоне прежнего пути `random.randrange`
  подменён» имеет смысл только для эталона из прежнего кода наследников —
  критерий читается двумя существенно разными способами.
- AC-3/AC-5 проходят пусто, если шаблон не построен (`_stand_env_key() is None`,
  например при `[include` в глобальных настройках git на раннере CI): тест
  обязан утверждать, что шаблон есть (часть О-4).

## Вердикт
concerns. Отклонения (решение — за Оператором на гейте SPEC):

- О-1. SPEC.md:219-233 (AC-5) и SPEC.md:118-122 (требование 6): AC-5 как класс в
  `tests/test_git_fixation.py` получит отказ `scripts/guard.py:5299-5300` на
  выходе из `tests_writing`, а любой AC-5 в этом файле — отказ
  `orchestrator/advance_gates/module_code.py:152-161` на `in_dev -> verifying`
  из-за правки `RealPultGitTest.setUp` в том же файле. Дефолт: AC-5 разовый.
- О-2. SPEC.md:160-175 (AC-1): двусмысленный эталон «прежнего пути» для пяти
  наследников; при эталоне `no_stand_templates()` заявленная мутация
  «наследник строит другую базу» (SPEC.md:173-174) не ловится. Дефолт: эталон —
  `no_stand_templates()` на новом коде, заявку мутации перенести в AC-4 и
  дополнить AC-4 литеральными ожиданиями origin (голова `main` в bare),
  рабочей копии и `base_sha` = голова `main` после коммита базы.
- О-3. SPEC.md:204-218 (AC-4): мутация «хук вызван после построения базы»
  описанными наблюдениями не ловится. Дефолт: добавить проверку порядка
  шпионом хука.
- О-4. SPEC.md:44-49 (требование 1), SPEC.md:189-203 (AC-3), SPEC.md:219-233
  (AC-5): интерфейс `_pult_stand_template` (аргументы, возврат — путь каталога
  шаблона или `None`) не задан, а AC-3/AC-5 должны получить каталог шаблона —
  тест, написанный до кода, навяжет устройство (`тест-навязывает-устройство`).
  Плюс AC-3/AC-5 проходят пусто без шаблона. Дефолт: `_pult_stand_template()` —
  без аргументов, возвращает `Path` каталога шаблона либо `None`; тест
  утверждает `is not None`.
- О-5. SPEC.md:127-137: состояние стенда задано как «сверх перечня части «а»»,
  а сам перечень части «а» (SPEC 01M8WMQPD5MA0KSA4B7MV2QRZM) в документах
  задачи не приведён — автору тестов неоткуда взять полный список. Дефолт:
  перечень вписать в SPEC.
- О-6 (мелкое). SPEC.md:30-37, 252-254: элементы мандата (`путь::Класс::setUp`
  шести функций) и матрица неослабления в SPEC не перечислены (ADR-0033 А7а:
  функции под мандат — строками матрицы SPEC); матрица выше — черновик для
  ANSWER.

Остальное подтверждено кодом и опытом: адреса, правило зерна, Факт 7 и способ
обновления индекса, зоны, отсутствие ломающихся существующих тестов,
безопасная красная фаза.
