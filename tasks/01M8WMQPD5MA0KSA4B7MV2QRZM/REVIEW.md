---
task: 01M8WMQPD5MA0KSA4B7MV2QRZM
type: review
author_role: reviewer
status: approved
iteration: 2
schema_version: 5
---

# REVIEW: стенды тестов копией шаблона вместо построения настоящим git

## Фаза A: план
- Таблица покрытия PLAN полна: требования 1–8 → шаг 1; шаги 2–4 — ответы ANSWER-1/2/3 без правок кода. Шаг 4 (подтяжка main, AC-3 красный из-за чужой `refs/artifacts/01M8WG37MED5QWDVMJT07D6GA6`, ANSWER-3 «повторить без правок») зафиксирован с проверкой на голове 544efafa1.
- Шаг 1 — один MR-размерный блок, проверяемый AC-1…AC-4. Подход повторяет образец `_real_git_template`, конвенциям не противоречит.
- «Влияние на систему» совпадает с собственным диффом задачи (см. ниже): `tests/sandbox.py`, `tests/test_sandbox.py`, карта.

## Что изменилось с итерации 1
- Код задачи не менялся: `git diff 40c864ca7 HEAD -- tests/sandbox.py tests/test_sandbox.py` пуст. Новые коммиты — только подтяжка main (544efafa1).
- Файлы `orchestrator/doctor/core_reference_volume.py`, `orchestrator/reference_cache.py`, `orchestrator/config.py`, `orchestrator/doctor/{__init__,cli}.py`, `docs/triggers.md`, `tests/test_doctor_core_reference_volume.py`, `tests/test_reference_cache.py` в диффе пакета — не правки задачи: локальная ссылка `main` устарела (`97c8d1f3f` = merge-base), а эти файлы пришли подтяжкой уже смерженной в `origin/main` задачи 01M8WG2WDARPD4T1A32PAVNYN4 (коммит 320baf150 есть в `origin/main`). Собственный дифф задачи против 320baf150: только `tests/sandbox.py` (+422), `tests/test_sandbox.py` (+296), `docs/codebase-map.md`. Ревью чужого кода в этой задаче не проводится.

## Соответствие SPEC

| Требование | Вердикт | Комментарий |
|---|---|---|
| 1 | OK | Без изменений с итерации 1: `make_project_repo` — шаблон по `(_stand_env_key(), origin)`, рецепт один (`_init_project_stand`), прежний путь при непустом клоне/существующем bare/`[include`/нечитаемом файле/особых знаках пути bare; `url` клона переписан на bare вызова (`_replace_config_url`, строка `url` в шаблоне проверена на единственность). |
| 2 | OK | `_synced_origin_template`: перечень прежнего пути требования 2 полностью (reftable через `refstorage`/HEAD не на `refs/heads/<база>`, packed-ссылка, локальные/глобальные маркеры в нижнем регистре, хуки `pre-push`/`reference-transaction`, `GIT_CONFIG_PARAMETERS`/`GIT_CONFIG_COUNT`/`GIT_TEMPLATE_DIR`, особые знаки пути, сбой чтения); копия дописывает хвост config, снятый с настоящего `remote add`, и `refs/remotes/origin/<база>`. Сдвинутый HEAD — прежний путь (контроль AC-1). |
| 3 | OK | `super().setUp()` без изменений, затем `rmtree(.git)` + `copytree` `.git` шаблона + `copy2` `.gitignore`; ключ — после `isolate_keychain_and_role`. |
| 4 | OK | Пути копии — только `shutil`/`Path`/`open`; `os.system`/`posix_spawn`/`os.fork`/`os.exec*` в `tests/sandbox.py` нет (проверено в итерации 1, код не менялся). Шаблоны — `_REAL_RUN`. |
| 5 | OK | `no_stand_templates`, `count_git_launches` (подмена `_REAL_POPEN.__init__`), `stand_state`, `stand_git` — по SPEC. |
| 6 | OK | Шаблоны — `mkdtemp(dir=_SANDBOX_CONFIG_DIR)`, отдаются копией; `tests/fixtures.py`, `PATCHED_ATTRS` не тронуты; `tests/test_invariants.py` зелёный; AC-3 зелёный. |
| 7 | OK | Имена и содержимое `_clone_stub_template`, `_real_git_template`, `seed_artel_clone_stub`, `init_bare_origin`, `GITIGNORE_TEXT` не менялись. |
| 8 | OK | Из файлов тестов задача меняет только `tests/test_sandbox.py` (дописаны два метода). Находки гейта неослабления (раздел «Изменённые утверждения тестов») — перенос литералов из тела `make_project_repo`, файлы тестов не менялись; все покрыты мандатами ANSWER-1 (`tests/sandbox.py`) и ANSWER-2 (`test_ac9_role_env_carries_commit_author`). CI коммита 544efafa зелёный (16 проверок). |

## Замечания
Замечаний blocker/major/minor нет.

Тесты `tests/test_sandbox.py` (без изменений с итерации 1): оба метода несут `Группа: долгоживущий` и заявки «Ловит мутацию» с наблюдаемым расхождением; три заявки AC-2 проверены временной мутацией в итерации 1. Тесты git сами не запускают, окружение меняют только `mock.patch.dict(os.environ)`.

Наблюдение итерации 1 (табуляция в пути `config.PROJECTS` не в `_CONFIG_SPECIAL_CHARS`) остаётся наблюдением: вне перечня SPEC, практически недостижимо.

## Реестр замечаний

| id | статус | файл/строка | суть | последствие | решение |
|---|---|---|---|---|---|

Записей нет: в итерациях 1 и 2 замечаний не заведено.

## Вердикт
approved

## Проверено исполнением
- `git diff 40c864ca7 HEAD --stat -- tests/sandbox.py tests/test_sandbox.py` — пусто (код задачи не менялся с итерации 1); `git diff 320baf150 HEAD --stat` — только `docs/codebase-map.md`, `tests/sandbox.py`, `tests/test_sandbox.py`; `git branch -r --contains 320baf150` — `origin/main` (doctor-файлы пакета — от смерженной задачи 01M8WG2WDARPD4T1A32PAVNYN4).
- `python3 -m pytest tests/test_sandbox.py tests/test_invariants.py -p no:cacheprovider -q` на голове 544efafa1 — 102 passed, 1230 subtests passed (112 с).
- `artel.py plank-run 01M8WMQPD5MA0KSA4B7MV2QRZM` — 13 passed, код выхода pytest 0 (AC-3 зелёный после подтяжки, AC-4 все случаи).
- `git status --short` после прогонов — чисто.

## Предложения системе
- Пакет ревьювера строит `git diff main...<ветка>` по локальной ссылке `main`, которая отстаёт от `origin/main` (здесь `97c8d1f3f` против смерженного 320baf150): в дифф задачи попали ~250 строк чужой смерженной задачи (doctor core-reference-volume). Сборщику пакета стоит брать базу от `origin/main` или от последней подтяжки, иначе ревьювер ревьюит чужой код или пропускает подмену.
- Инкрементальный дифф итерации 2 не построен («журнал фиксации не несёт базу») — при вердикте итерации 1 без правок кода стоило бы фиксировать sha кодовой ветки вердикта.
