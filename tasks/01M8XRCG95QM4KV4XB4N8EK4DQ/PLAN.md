---
task: 01M8XRCG95QM4KV4XB4N8EK4DQ
type: plan
author_role: developer
status: ready
schema_version: 5
---

# PLAN: семейство RealPultGitTest на стенде копией шаблона

## Подход
Рецепт репозитория пульта (`git init` … `git commit -m init` вместе с копией
`templates/`, `skills/`, `.gitignore`, `docs/codebase-map.md`, `CLAUDE.md` и
заглушкой окружения) вынесен из `RealPultGitTest.setUp` в функцию
`_init_pult_stand(root, git)` модуля `tests/test_git_fixation.py` — один рецепт
на оба пути (требование 1). `_pult_stand_template()` по ключу
`sandbox._stand_env_key()` строит шаблон один раз на процесс в
`sandbox._template_dir("pult-stand-")` (внутри `_SANDBOX_CONFIG_DIR`): пишет
`targets.yaml` (как `setUp` до рецепта), гонит рецепт настоящим git, затем
удаляет игнорируемое (`git ls-files --others --ignored --exclude-standard
--directory` — это `.artel/` с заглушкой venv, несущей пути шаблона). Шаблон =
`.git` + отслеживаемые файлы. Неудача построения кэшируется как `None` —
прежний путь, как у `_project_stand_template` части «а».

`setUp`: при шаблоне — `copytree(template/.git)` с маской `*.lock` только
внутри `.git`, затем остальное содержимое шаблона без маски (сохраняется
`requirements.lock`), свежая `_provision_stub_venv(config.ROOT)` и одно
`git update-index -q --refresh`. Внутри `no_stand_templates()` ключ `None` —
прежний путь (требование 3). Копия — `shutil.copytree` (настоящие файлы, без
ссылок и alternates), каждый тест — своя копия (требование 5).

`_TransitionSandbox`: атрибуты `BASE_FILES`, `BASE_MESSAGE`, `INITIAL_STATE`,
пустой хук `before_base()` между `super().setUp()` и origin/базой. Наследники
задают атрибуты и хук (зерно: `self.seed = 20261203`, печать, `self.rng =
random.Random(20261203)`), `setUp` = `super().setUp()` (у
`AmendFunctionsSandbox` после него — `functions`/`own_text` из того же
генератора). Отказ `ensure` — `assertIsNone` родителя.

## Шаги
1. `tests/test_git_fixation.py`: `_init_pult_stand`, `_PULT_STAND_TEMPLATES`,
   `_pult_stand_template`, `RealPultGitTest.setUp` с копией шаблона; импорт
   `_REAL_RUN`, `_stand_env_key`, `_template_dir` из `tests.sandbox`.
2. `tests/test_long_lived_transitions.py`: параметры и хук `_TransitionSandbox`.
3. Четыре наследника на `super().setUp()` + атрибуты + хук.
4. Карта (`scripts/codebase_map.py`), планка `plank-run`, тесты затронутых модулей.

## Покрытие требований

| Требование | Шаг |
|---|---|
| 1 | 1 |
| 2 | 1 |
| 3 | 1 |
| 4 | 2, 3 |
| 5 | 1 |
| 6 | 1, 2, 3 |

## Влияние на систему
Меняются только тестовые стенды (шесть `setUp` из матрицы неослабления
SPEC, мандат CR-3б) и вспомогательный код шаблона; тела тестовых методов,
утверждения, имена и число тестов не меняются. `PATCHED_ATTRS`,
`tests/fixtures.py`, `tests/sandbox.py`, `orchestrator/` не тронуты. Равенство
стенда копией и прежнего пути доказывает планка AC-1 (шесть классов + случай
окружения `GIT_AUTHOR_*`), изоляцию — AC-3/AC-5. Локально: `plank-run` — 15
passed; шесть файлов зоны и `tests/test_01m8se352g4bym2tdh4ghyyn86_module_exit.py`
(`ModuleSandbox`) — 192 passed, 15 subtests passed. Откат — revert коммита задачи.

ANSWER-1 (мандат тестов) отработан: находки гейта неослабления «параметризация
изменена» у `test_ac4_changed_function_refused_at_every_boundary`
(manifest_boundaries), `test_ac3_second_def_of_base_function_outside_manifest` и
`test_ac4_second_def_of_task_function_refused` (module_code_gate) вызваны только
новой строкой модуля `<Класс>.BASE_FILES = {SHARED: SHARED_SOURCE}` (требование 4);
декораторы, значения параметров, тела и имена функций не менялись — правки кода
по ответу не требуется, мандат покрывает эти три функции. После подтяжки main
карта регенерирована (`scripts/codebase_map.py`, сменился только `built_at_sha`).

## Риски
- Требование 6 называет в `tests/test_git_fixation.py` только `setUp` и
  `_pult_stand_template`; ради «одного рецепта на оба пути» добавлены ещё
  модульные `_init_pult_stand` (перенос тела прежних шагов дословно) и кэш
  `_PULT_STAND_TEMPLATES` — новых тестов нет.
- В четырёх файлах наследников импорты (`RealPultGitTest`, `tempfile`,
  `shutil`, `init_bare_origin`, `config`, `workspace`, `Path`) частью стали
  неиспользуемыми; оставлены, чтобы не менять код модуля вне элементов
  мандата.

## Предложения системе
- Песочница роли отклоняет `ls` и `cd <путь> && sed …` в Bash (правило
  чтения по относительному пути) — разведка шага идёт только Read/grep с
  абсолютными путями; стоит упомянуть в миссии разработчика.
