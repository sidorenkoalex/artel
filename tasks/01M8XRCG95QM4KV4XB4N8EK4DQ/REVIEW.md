---
task: 01M8XRCG95QM4KV4XB4N8EK4DQ
type: review
author_role: reviewer
status: approved
iteration: 1
schema_version: 5
---

# REVIEW: семейство RealPultGitTest на стенде копией шаблона

## Фаза A: план
- Таблица покрытия PLAN полна (требования 1–6 → шаги 1–3), шаги размера MR.
- Подход не расходится с частью «а»: ключ `_stand_env_key()`, каталог
  `_template_dir("pult-stand-")` внутри `_SANDBOX_CONFIG_DIR`, отказ построения
  кэшируется как `None` → прежний путь (тот же приём, что у `_project_stand_template`).
- «Влияние на систему» совпадает с diff: шесть файлов зоны + карта;
  `tests/sandbox.py`, `tests/fixtures.py`, `orchestrator/`, `PATCHED_ATTRS` не тронуты.
  Откат — revert.

## Соответствие SPEC

| Требование | Вердикт | Комментарий |
|---|---|---|
| 1 | OK | `_pult_stand_template()` (tests/test_git_fixation.py:563) по ключу `_stand_env_key()`, один раз на процесс и ключ; рецепт один — `_init_pult_stand` (:531) зовут и шаблон, и прежний путь. Маска `*.lock` только у копии `.git` (:633), остальное без маски — `requirements.lock` сохраняется. Порядок: targets.yaml → `cmd_target_init`/`cmd_init` → копия → свежая `_provision_stub_venv` → прежние шаги. Игнорируемое (`.artel/` с путями шаблона) из шаблона удалено. |
| 2 | OK | Одно `git update-index -q --refresh` после заглушки (:642). Без него AC-1 краснеет (проверено мутацией). AC-2 зелёный. |
| 3 | OK | Внутри `no_stand_templates()` ключ `None` → `_init_pult_stand` настоящим git; `tests/sandbox.py` не тронут. |
| 4 | OK | `BASE_FILES`/`BASE_MESSAGE`/`INITIAL_STATE`/`before_base` у `_TransitionSandbox` (tests/test_long_lived_transitions.py:151–157); четыре наследника — атрибуты, хук и `super().setUp()`, прямого `RealPultGitTest.setUp(self)` нет. Зерно: `self.seed = 20261203`, печать, `random.Random(20261203)` с литералом. `ModuleCodeSandbox.INITIAL_STATE = "in_dev"`. У `AmendFunctionsSandbox` `functions`/`own_text` после `super().setUp()`. `git add -- *BASE_FILES` вместо `git add tests` равносилен: других файлов под `tests/` в корне песочницы в этот момент нет (AC-1/AC-4 сравнивают состояние). Отказ `ensure` теперь — `assertIsNone` родителя. |
| 5 | OK | Копия — `shutil.copytree` (настоящие файлы, без ссылок/alternates), своя на тест; шаблон в `_SANDBOX_CONFIG_DIR`. AC-3/AC-5 зелёные. |
| 6 | OK | Тела, утверждения, имена и число тестов не менялись (гейт исходов: 12001 → 12001). Кроме `setUp` и `_pult_stand_template` в tests/test_git_fixation.py добавлены `_init_pult_stand`, кэш `_PULT_STAND_TEMPLATES` и импорт `_REAL_RUN`/`_stand_env_key`/`_template_dir` — это прямое следствие требования 1 («один рецепт на оба пути»), PLAN это раскрывает в «Рисках»; тестов не добавлено. |

Изменённые утверждения тестов: три находки «параметризация изменена» вызваны
только новой строкой модуля `<Класс>.BASE_FILES = {SHARED: SHARED_SOURCE}`
(декораторы и тела не менялись — сверено по diff), покрыты мандатом ANSWER-1.
Удалённых или ослабленных `assert` в diff `tests/` нет: правки — только тела
`setUp` из матрицы неослабления. Планка: все пять файлов несут `Группа: разовый`
(факты стенда задачи, долгоживущих не требовалось — решение Оператора 1),
у каждого — заявки «Ловит мутацию» с наблюдаемым расхождением; пометок
manual/skip нет.

## Замечания
Нет blocker/major/minor.

Наблюдение (не замечание): в четырёх файлах наследников импорты
`RealPultGitTest`, `tempfile`, `shutil`, `init_bare_origin`, `config`,
`workspace`, `Path` частью стали неиспользуемыми; разработчик оставил их
сознательно, чтобы не трогать код модуля вне функций мандата (иначе — отказ
гейта кода вне тестовых функций). CI зелёный, вреда нет.

## Реестр замечаний

| id | статус | файл/строка | суть | последствие | решение |
|---|---|---|---|---|---|

## Вердикт
approved

## Проверено исполнением
- `artel.py plank-run 01M8XRCG95QM4KV4XB4N8EK4DQ` — 15 passed, код выхода 0.
- `python3 -m pytest -p no:cacheprovider -q -p no:xdist tests/test_git_fixation.py tests/test_long_lived_transitions.py tests/test_01m8q3y2vwrmr3qrsp3rkvebe4_manifest_boundaries.py tests/test_01m8rmm0e4vhef5cdce1nrey70_module_code_gate.py tests/test_01m8rvd3atst7ns041nse3wmxf_amend_shared.py tests/test_01m8q3y2vwrmr3qrsp3rkvebe4_amend_functions.py tests/test_01m8se352g4bym2tdh4ghyyn86_module_exit.py` — 192 passed, 15 subtests passed (880 с; с `-n 4` xdist в песочнице роли падает «node down», поэтому последовательно).
- Отдельно `tests/test_long_lived_transitions.py` + amend_functions + manifest_boundaries — 45 passed, 15 subtests passed.
- Временная мутация: `git update-index --refresh` в `RealPultGitTest.setUp` (tests/test_git_fixation.py:642) заменён на `pass` → `plank-run … test_ac1_stand_equal.py`: 2 failed (`diff-files копии не 0`, случай `RealPultGitTest` и случай окружения), 5 passed; код возвращён, `git status --porcelain` пуст. (Первая попытка мутации заменой на `git status` не покраснела — `git status` сам переписывает отметки индекса, это неравносильная мутация, а не дыра теста.)

## Предложения системе
- Миссия ревью (`orchestrator/role_prompt.py`): последовательный прогон семи файлов семейства RealPultGitTest занимает ~15 мин, а xdist в песочнице роли падает «node down» — ревьювер не укладывается в предписанные 10 минут на команду; стоит либо разрешить xdist в песочнице, либо назвать в миссии допустимый подбор файлов.
