---
task: 01M8WMQPD5MA0KSA4B7MV2QRZM
type: review
author_role: reviewer
status: approved
iteration: 1
schema_version: 5
---

# REVIEW: стенды тестов копией шаблона вместо построения настоящим git

## Фаза A: план
- Таблица покрытия PLAN полна: требования 1–8 → шаг 1 (шаги 2–3 — ответы ANSWER-1/ANSWER-2 без правок кода).
- Шаг 1 — один MR-размерный блок (механизм + помощники проверки в `tests/sandbox.py`), проверяемый AC-1…AC-4; не микрооперации.
- Подход (рецепт стенда — одна функция на прежний путь и шаблон; шаблоны в `_SANDBOX_CONFIG_DIR` по ключу окружения) повторяет уже существующий образец `_real_git_template`, конвенциям не противоречит. «Влияние на систему» совпадает с диффом: изменены только `tests/sandbox.py` и `tests/test_sandbox.py` (+ карта).

## Соответствие SPEC

| Требование | Вердикт | Комментарий |
|---|---|---|
| 1 | OK | `make_project_repo` (`tests/sandbox.py:1287-1300`): шаблон по `(_stand_env_key(), origin)`; ключ — `MAIN_BRANCH`, все `GIT_*` и `TZ`, содержимое `GIT_CONFIG_GLOBAL` либо `~/.gitconfig` + XDG без пути дома (`_global_git_config_texts`, `_stand_env_key`). Прежний путь: непустой клон/существующий bare (`os.path.lexists`), `[include` (lower), нечитаемый файл (`OSError` кроме FileNotFound/NotADirectory → `None`; каталог на месте файла — `IsADirectoryError` → `None`), особые знаки пути bare (`_plain_config_value`). Рецепт один — `_init_project_stand`. `url` клона переписан на bare вызова (`_replace_config_url`); при постройке проверено, что строка `url` в config ровно одна. |
| 2 | OK | `_synced_origin_template`: HEAD = `ref: refs/heads/<база>\n` (иначе, в т.ч. `.invalid` reftable, — прежний путь), `refstorage`/`[remote "origin"`/`[include`/`hookspath` в локальном config (lower), исполняемые `pre-push`/`reference-transaction`, `GIT_CONFIG_PARAMETERS`/`GIT_CONFIG_COUNT`/`GIT_TEMPLATE_DIR`, `hookspath`/`templatedir`/`[remote "origin"`/`[include` в глобальных файлах, упакованная ссылка (нет loose-файла), особые знаки пути origin, сбой чтения. Голова сверяется с `_real_git_template` или шаблоном gitignore; копия пишет хвост config, снятый с настоящего `remote add`/`push` при постройке, и `refs/remotes/origin/<база>`. Сдвинутый HEAD → прежний путь (AC-1 контроль). |
| 3 | OK | `GitignoreCommittedRealGitSandbox.setUp`: `super().setUp()` без изменений, затем ключ, `rmtree(.git)` и `copytree` `.git` шаблона, `copy2` `.gitignore`. Сверил `RealGitSandbox.setUp` (`tests/sandbox.py:2216-2264`): после копии шаблона в `.git` корня ничего не пишется (`link_artel_clone_to_root` — симлинк в `config.PROJECTS`), поэтому замена `.git` ничего не теряет. |
| 4 | OK | Пути копии — только `shutil`/`Path`/`open`; `grep os.system|posix_spawn|os.fork|os.exec tests/sandbox.py` — пусто. Шаблоны — через `_real_git_in` → `_REAL_RUN`. |
| 5 | OK | `no_stand_templates` (счётчик вложенности), `count_git_launches` (`mock.patch.object(_REAL_POPEN, "__init__")`), `stand_state` (по разделу «Состояние стенда»: общая нумерация коммитов, маски путей до и после `resolve()`, status `--ignored`, ls-files без игнорируемого, symlink без перехода), `stand_git` (`_REAL_RUN`, ненулевой код — `RuntimeError` с stderr). |
| 6 | OK | Каталоги шаблонов — `tempfile.mkdtemp(dir=_SANDBOX_CONFIG_DIR)`; отдаются только копией; `tests/fixtures.py`, `PATCHED_ATTRS` не тронуты; `tests/test_invariants.py` зелёный. AC-3 планки зелёный. |
| 7 | OK | `_clone_stub_template`, `_real_git_template`, `seed_artel_clone_stub`, `init_bare_origin`, `GITIGNORE_TEXT` в диффе не меняются. |
| 8 | OK | Изменены только `tests/sandbox.py` и `tests/test_sandbox.py` (дописаны два метода). Находки гейта неослабления по 11 неизменённым файлам — сдвиг литералов помощника, покрыты мандатами ANSWER-1 (`tests/sandbox.py`) и ANSWER-2 (`test_ac9_role_env_carries_commit_author`); утверждения этих файлов не менялись (их нет в диффе). CI ветки зелёный. |

## Замечания
Замечаний blocker/major/minor нет.

Тесты `tests/test_sandbox.py`: оба метода несут `Группа: долгоживущий` и заявки «Ловит мутацию» с наблюдаемым расхождением (число запусков, неравенство `stand_state`, адрес origin, автор коммита). Три заявки AC-2 проверены временной мутацией (см. ниже) — тест краснеет. Тесты git сами не запускают (только `stand_git`/`sb.git`), состояние модуля меняют только через `mock.patch.dict(os.environ)` на время блока. Повтора долгоживущих тестов разработчиком нет (тесты в `tests/` — от test_author, разработчик `tests/test_sandbox.py` не правил сверх них).

Наблюдение (не замечание, вне требований SPEC): перечень особых знаков пути (`_CONFIG_SPECIAL_CHARS`) повторяет SPEC, но git экранирует при записи и табуляцию/`\b` внутри значения (`\t`), а сырой таб при чтении превращается в пробел — путь `config.PROJECTS` с табуляцией дал бы в копии неверный `url`. Практически недостижимо (пути песочниц — `mkdtemp`), SPEC список закрепил явно.

## Реестр замечаний

| id | статус | файл/строка | суть | последствие | решение |
|---|---|---|---|---|---|

Записей нет: в итерации 1 замечаний не заведено, прошлых итераций нет.

## Вердикт
approved

## Проверено исполнением
- `python3 -m pytest tests/test_sandbox.py tests/test_invariants.py -p no:cacheprovider -q` — 102 passed, 1230 subtests passed (110 с); AC-1, AC-2 и инварианты 33/37/42 зелёные.
- `artel.py plank-run 01M8WMQPD5MA0KSA4B7MV2QRZM` — 13 passed, код выхода pytest 0 (AC-3, AC-4 все случаи прежнего пути).
- Временные мутации в отдельном процессе (подмена функций модуля `tests.sandbox` перед запуском `test_ac2_template_stand_equals_fallback_stand`, файлы кода не правились; скрипт убран `task-rm`):
  - `_replace_config_url` — no-op (адрес origin в копии не переписан) → 1 failure;
  - хвост config копии `add_synced_origin` без настройки `fetch` → 2 failures;
  - `_stand_env_key` → константа (ключ без окружения) → 5 failures.
- `grep -n "os.system\|posix_spawn\|os.fork\|os.exec" tests/sandbox.py` — пусто (требование 4, проверка чтением).
- Чтением: случаи reftable (`refstorage` в config, HEAD не `ref: refs/heads/<база>`) и «файл не прочитан» (`except (OSError, UnicodeDecodeError): return None` в `_synced_origin_template`/`_loose_ref`, `OSError` → `None` в `_global_git_config_texts`, `_project_stand_template`) — ведут на прежний путь.
- `git status --short` после проверок — чисто.

## Предложения системе
- SPEC (форма AC-1/AC-2) требовал «новый класс в конце файла», а guard долгоживущего файла считает новый класс кодом вне тестовых функций — test_author дописал методы в существующий `SandboxFixtureBuildersTest`. Расхождение формы SPEC с guard стоит ловить на аудите SPEC (то же отметил разработчик в PLAN).
- Перечни «особых знаков пути» для подстановки в git config в SPEC собирались вручную и неполны (нет `\t`, `\b`); при повторе приёма копии конфигурации полезно ссылаться на правила экранирования `git config` (`write_pair`) вместо ручного списка.
