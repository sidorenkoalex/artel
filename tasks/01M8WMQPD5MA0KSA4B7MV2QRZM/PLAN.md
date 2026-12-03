---
task: 01M8WMQPD5MA0KSA4B7MV2QRZM
type: plan
author_role: developer
status: ready
schema_version: 5
---

# PLAN: стенды тестов копией шаблона вместо построения настоящим git

## Подход
Три помощника `tests/sandbox.py` (`make_project_repo`,
`RealGitSandbox.add_synced_origin`, `GitignoreCommittedRealGitSandbox.setUp`)
получают стенд копией шаблона, построенного настоящим git один раз на процесс
и ключ окружения в `_SANDBOX_CONFIG_DIR` (каталоги `tempfile.mkdtemp(dir=…)`,
префиксы `project-stand-`, `gitignore-`, `synced-origin-`).

- Рецепт каждого стенда вынесен в функцию, которую зовут и прежний путь, и
  постройка шаблона: `_init_project_stand`, `_push_synced_origin`,
  `_commit_gitignore` (требование 1 — «один рецепт на оба пути»).
- Ключ `_stand_env_key()`: `MAIN_BRANCH`, все `GIT_*` и `TZ`, содержимое
  глобальных настроек git (`GIT_CONFIG_GLOBAL` либо `~/.gitconfig` +
  XDG); `None` — прежний путь (`no_stand_templates()`, `[include` в
  глобальных настройках, файл есть, но не прочитан). Шаблоны кэшируются
  словарями по ключу; провал постройки кэшируется как `None` → прежний путь
  (он и воспроизведёт прежнее исключение).
- `make_project_repo`: прежний путь при непустом каталоге клона, уже
  существующем `origin.git`, особых знаках в пути bare. Копия — `copytree`
  клона и bare, затем в `.git/config` клона строка `\turl = <bare шаблона>`
  заменяется путём bare этого вызова (при постройке шаблона проверено, что
  такая строка в config ровно одна, иначе шаблон непригоден).
- `add_synced_origin`: состояние репозитория песочницы читается файлами
  `.git` (`HEAD`, `config`, отдельный файл ссылки базы, хуки); перечень
  прежнего пути требования 2 — в `_LOCAL_CONFIG_FALLBACK`,
  `_GLOBAL_CONFIG_FALLBACK`, `_ENV_FALLBACK`, `_PUSH_HOOKS`, плюс
  reftable (`refstorage` в config, `HEAD` не на `refs/heads/<база>`),
  упакованная ссылка (нет loose-файла), особые знаки пути origin, любой
  сбой чтения. HEAD обязан совпасть с головой `_real_git_template` или
  одного из шаблонов `GitignoreCommittedRealGitSandbox`; шаблон origin
  кэшируется по (ключ, HEAD). Копия: `copytree` bare, дописка в
  `.git/config` того хвоста, который `git remote add` дописал при постройке
  шаблона (с подменой адреса), и файл `refs/remotes/origin/<база>` = HEAD.
  После нового коммита HEAD не совпадает ни с одним шаблоном → прежний
  путь (`init`, `remote`, `push`).
- `GitignoreCommittedRealGitSandbox.setUp`: после `super().setUp()` (ключ —
  после `isolate_keychain_and_role`) `.git` корня удаляется целиком и
  заменяется копией `.git` второго шаблона, `.gitignore` копируется.
- Помощники проверки: `no_stand_templates()` (счётчик вложенности),
  `count_git_launches()` (подмена `_REAL_POPEN.__init__`), `stand_state`
  (по разделу SPEC «Состояние стенда»), `stand_git`.
- Код копии не запускает процессов: только `shutil`/`Path`/`open`.

Расхождения с бюджетом SPEC нет.

## Шаги
1. Механизм шаблонов и три помощника + помощники проверки в
   `tests/sandbox.py`; карта `docs/codebase-map.md` регенерирована.
   Проверка: `python3 -m pytest tests/test_sandbox.py` — 17 passed, 11
   subtests (AC-1, AC-2 зелёные); `artel.py plank-run` — 13 passed
   (AC-3, AC-4 все 12 случаев); выборка потребителей помощников
   (`test_doctor_fix_ignored_artifacts`, `test_gitcmd_check_ignore`,
   `test_pin`, `test_pull`, `test_amend`, `test_plan_appendix`,
   `test_01m48wtp12vc8my2bne5jsvxka_sandbox_copies`, `test_invariants`,
   `test_01m42nbcadgsgtcbzb8nkbvdvh_workspace_fetch`,
   `test_01m4rrw7ft1ee77ey9y462azkc_project_target`,
   `test_01m484rnv3qbdy3b0m16j916zp_external_flow`,
   `test_01m6rn8ey72k25gz60nsjvvegg_template_commits`,
   `test_01m5n9v4s984grrxsmbk5jx7v1_fixtures`) — 307 passed, 1248 subtests.
2. Ответ Оператора ANSWER-1 (мандат `Ослабление тестов разрешено:
   tests/sandbox.py` на находки гейта неослабления — литералы команд git
   ушли из тела `make_project_repo` в построение шаблона, файлы тестов не
   менялись). Код в объёме мандата: правка только помощников построения
   стенда в `tests/sandbox.py` под требования SPEC, вызывающие тесты и их
   утверждения не тронуты — новых правок кода не требуется. Повторная
   проверка на текущей голове ветки (40c864ca7): `python3 -m pytest
   tests/test_sandbox.py` — 17 passed, 11 subtests; `artel.py plank-run` —
   13 passed.
3. Ответ Оператора ANSWER-2 (мандат `Ослабление тестов разрешено:
   tests/test_01m5wdb7jy0vjghvkcaba2qc5t_role_author.py::test_ac9_role_env_carries_commit_author`
   — находки «помощник word» — сдвиг сквозной нумерации литералов фикстуры
   `project` после ухода литералов из `make_project_repo`). Файл теста не
   менялся и не меняется, правок кода не требуется. Проверка на голове
   40c864ca7: `python3 -m pytest tests/test_sandbox.py
   tests/test_01m5wdb7jy0vjghvkcaba2qc5t_role_author.py` — 19 passed,
   11 subtests.
4. Возврат после подтяжки main (AC-3 красный: `refs/artifacts/01M8WG37MED5QWDVMJT07D6GA6`
   сдвинулась между снимками до и после) и ответ Оператора ANSWER-3: ссылку
   документов другой задачи передвинул пульт шагом её роли, код задачи ни
   при чём, приёмку повторить без правок. Код не менялся (приёмочные тесты
   залочены, ссылку чужой задачи код стенда не трогает — шаблоны пишутся
   только в `_SANDBOX_CONFIG_DIR`). Проверка на голове 544efafa1 (после
   подтяжки): `artel.py plank-run` — 13 passed, код выхода 0 (AC-3 зелёный);
   `python3 -m pytest tests/test_sandbox.py` — 17 passed, 11 subtests.

## Покрытие требований

| Требование | Шаг |
|---|---|
| 1 | 1 (`make_project_repo`, `_project_stand_template`, `_stand_env_key`) |
| 2 | 1 (`add_synced_origin`, `_synced_origin_template`) |
| 3 | 1 (`GitignoreCommittedRealGitSandbox.setUp`, `_gitignore_template`) |
| 4 | 1 (копия — только `shutil`/файлы; шаблоны — `_REAL_RUN`) |
| 5 | 1 (`no_stand_templates`, `count_git_launches`, `stand_state`, `stand_git`) |
| 6 | 1 (шаблоны только в `_SANDBOX_CONFIG_DIR`, отдаются копией; `fixtures.py` и `PATCHED_ATTRS` не тронуты) |
| 7 | 1 (имена и содержимое `_clone_stub_template`, `_real_git_template`, `seed_artel_clone_stub`, `init_bare_origin`, `GITIGNORE_TEXT` не менялись) |
| 8 | 1, 2, 3 (файлы тестов не правились; находки гейта неослабления закрыты мандатами ANSWER-1 и ANSWER-2) |

## Влияние на систему
Задевает механизм песочниц, на который опираются инварианты 33, 37, 42
(изоляция): шаблоны живут только во временном каталоге процесса
`_SANDBOX_CONFIG_DIR` (удаляется `atexit`), под корень `ROOT` и в
каталоги песочниц тестов не попадают (AC-3), каждый вызов получает свою
копию. `tests/test_invariants.py` прогнан — зелёный. Классов с
`PATCHED_ATTRS` нет, `tests/fixtures.py` не тронут. Тесты, гейты и
лимиты не ослабляются. Откат — revert одного коммита `tests/sandbox.py`
(+ карта); `no_stand_templates()` позволяет вернуть прежний путь точечно.

## Риски
- Полный набор не гонялся (запрет шага): тест, зависящий от даты первого
  коммита стенда или различия sha двух стендов одного теста, покажется в
  CI — по требованию 8 это эскалация, не правка.
- Тесты с окружением, меняющимся от теста к тесту (`route_url_to_bare` →
  `GIT_CONFIG_*` с путём песочницы), получают новый ключ на каждый вызов
  и строят шаблон заново: столько же запусков git, что прежде, плюс копия;
  каталоги таких шаблонов копятся до конца процесса.
- Случаи reftable и «файл не прочитан» тестом не закреплены (SPEC) —
  `_synced_origin_template`/`_global_git_config_texts` для чтения ревьюером.

## Предложения системе
- SPEC задачи требовал AC-1/AC-2 «новым классом», а guard
  (`appended_test_functions`/`code_outside_tests_digest`) считает новый
  класс кодом вне тестовых функций — test_author дописал в существующий
  класс. Стоит сверять форму «новый класс» с guard на аудите SPEC.
- Гейт неослабления (`orchestrator/advance_gates/test_integrity.py`)
  засчитал перенос литералов команд git из тела помощника
  `make_project_repo` в построение шаблона как «утверждение удалено» по 44
  функциям 11 неизменённых файлов (плюс сдвиг нумерации «помощник word»).
  Для задач, чья зона — сам помощник песочницы, такой отказ предсказуем:
  стоит учитывать литералы помощника по транзитивным вызовам или
  предупреждать о мандате ещё на гейте SPEC.
- Разовый AC-3 сравнивает все `refs/artifacts/*` живого корня пульта до и
  после построения; параллельные шаги других задач двигают эти ссылки, и
  тест краснеет без связи с кодом (возврат с ANSWER-3). Планкам, читающим
  настоящий корень, стоит сравнивать только ссылки своей задачи — правило
  для `skills/test-authoring.md`/аудита SPEC.
