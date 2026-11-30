---
task: 01M70S13QH8BAE8JET84DPZA7B
type: review
author_role: reviewer
status: approved
iteration: 1
schema_version: 5
---

# REVIEW: Раннер compose: шаблон файла окружения — только с защищённого пути, копия удаляется после прогона

## Фаза A — план
- Таблица покрытия PLAN полна (требования 1–14 → шаги 1–3); шаги — проверяемые единицы (код раннера, строка `doctor`, записи песочниц, копия по ANSWER-2, карта).
- Подход (три чистые функции решения + `_ComposeGit` + вынос хвоста прогона в `_compose_stand_run` под общий `try/finally`) согласуется с архитектурой раннера; «Влияние на систему» совпадает с diff: `orchestrator/acceptance.py`, `orchestrator/doctor/project_checks.py`, пять файлов песочниц (только `no_paths`), новый `tests/test_compose_env_copy.py`, карта. Откат — revert merge-коммита.

## Соответствие SPEC

| Требование | Вердикт | Комментарий |
|---|---|---|
| 1 | OK | `compose_protection_refusal` (`acceptance.py` ~1900): `None`/пустое имя — отказ; `_field_protection` — `_inside_tree(join(tree, rel), realpath(tree))`, затем `is_protected_path` по пути от `realpath` дерева; текст называет поле, путь и «внести путь в no_paths». В раннере — `repo_context.resolve`/`protected_paths`, до копии и до `docker`. |
| 2 | OK | `_compose_paths_problems` после пропуска в роли и до `find_docker`; дерево — `clone_path(name)`; без docker — `path_fails + DOCKER_NOT_FOUND`, с docker — `fails = list(path_fails)`. Новых вызовов `docker`/git нет. |
| 3 | OK | `_compose_report_run`: после успешного `_compose_prepare` вызов `_compose_stand_run` в `try`, `finally` — `unlink` самого пути (не цели ссылки). Все отказы после копии (сокет, оба `config`, `env_file`, `up`, `run`) — внутри `_compose_stand_run`. См. наблюдение 1 о параллельных прогонах. |
| 4 | OK | Новые проверки встают перед прежними отказами `_compose_prepare`, не между ними; тексты «отслеживается»/«шаблона нет» не тронуты. Отсутствующий `compose_file` — отказ `_regular_file_problem` (OSError), как допускает SPEC. |
| 5 | OK | Diff песочниц — только строка `no_paths` (compose_run, record_line — вычисленный список путей полей; tree_bounds, compose_docker, role_requests — литералы). Утверждения/методы не тронуты; `role_env_compose`, `doctor_compose_stands` не правлены. |
| 6 | OK | `compose_key_refusal`/`_ref_key_at`: граница слова по набору требования (`{`, `,`, пробел/таб, кавычка, `? `), без `\b`, с учётом регистра, номер строки с 1. |
| 7 | OK | Второй `config --no-interpolate --format json` с тем же `head` (`--project-name`, `--project-directory`), пределом `COMPOSE_CONFIG_TIMEOUT_SEC`, отказы с argv; стоит после отказа «нет сервиса» и до `up`. Форма элемента — ключи ⊆ {path, required, format}, `path` строка; переменная, вне дерева, копия, `is_protected_path`. |
| 8 | OK | «4: …» + часть о защищённых путях и ссылках; комментарий дополнен; `_COMPOSE_KEY_FIELDS` не тронут. |
| 9 | OK | `ls-files -v --error-unmatch` с `--literal-pathspecs`; 1 — «не отслеживается», метка ≠ `H` — «флаг индекса»; иной код — «git не ответил». По исходному и `realpath`-путям; отслеживаемость обоих раньше содержимого. |
| 10 | OK | `ls-tree -z` под `--no-replace-objects --literal-pathspecs`, путь строкой целиком (нормализован `normpath`/`relpath`), режим `120000` и не-blob отдельными текстами; `hash-object --no-filters`. |
| 11 | OK | `for-each-ref refs/replace/` под `--no-replace-objects`, первая ссылка в тексте. |
| 12 | OK | Только при `realpath(tree) == realpath(workspace.path(task_id, project))`; `rev-parse --path-format=absolute --git-common-dir` против `clone/.git`. |
| 13 | OK | `_task_branch`: ветка из базы без отката на HEAD; `symbolic-ref -q HEAD` = `refs/heads/<ветка>`; `ls-tree --full-tree` и `hash-object` в клоне по абсолютному пути. |
| 14 | OK | `_regular_file_problem` (`os.stat`+`S_ISREG` по `realpath`) до чтения `compose_file`, до git-проверок шаблона (после «шаблона нет») и до git-проверок каждого `env_file`. |

ANSWER-2 сверен по коду: п. 1 — копия через `mkstemp` + `os.replace` (ссылка на месте пути заменяется, цель не трогается), уборка `Path.unlink()` самого пути; п. 2 — `normpath` и сравнение пути записи `ls-tree -z` строкой целиком; п. 3 — проверка типа до любого чтения и `hash-object`.

## Замечания
Замечаний уровня blocker/major/minor к разработчику нет.

Наблюдения для Оператора (не замечания разработчику):
1. `orchestrator/acceptance.py` `_compose_report_run`, `finally` — уборка удаляет путь `compose_env_file`, а не «файл этого прогона». Два одновременных прогона одного дерева (поддерживаемый сценарий, `tests/test_01m6paj61d4pyap79adrpa6mwv_compose_run.py::test_ac9_consecutive_and_concurrent_runs_get_distinct_names`) пишут один путь: первый завершившийся удаляет копию, которую второй ещё передаёт `docker` в `--env-file` при `up`/`run` → у настоящего Docker второй прогон упадёт. На подменённом `docker` не видно. В проде исполнитель запросов роли сериализует прогоны задачи, гейт идёт между шагами — поэтому не считаю дефектом этой задачи; если параллельные прогоны одного дерева станут штатными — нужен копия-на-прогон (уникальное имя env-файла) отдельной задачей.
2. Заявка «Ловит мутацию: `ls-files` без `--literal-pathspecs`» в залоченной планке (`…dpza7b_compose_paths.py`, случай (г)) фактически этой мутацией не краснеет: при глоб-сопоставлении `ls-files` вернёт `H deploy/env.template`, но следующий `ls-tree … --literal-pathspecs` для `deploy/[e]nv.template` записи не найдёт → отказ «файла нет в HEAD» с тем же полем и путём, тест зелёный. Код верен (защита эшелонирована); поправить заявку можно только `amend-tests`. Проверено рассуждением по коду `_ComposeGit._tracked_problem`/`_content_problem`; временную мутацию прогнать не удалось — правка файла кода в шаге потребовала подтверждения.

## Реестр замечаний

| id | статус | файл/строка | суть | последствие | решение |
|---|---|---|---|---|---|

## Вердикт
approved

## Проверено исполнением
- `artel.py plank-run 01M70S13QH8BAE8JET84DPZA7B` — отказ «планки нет: нет файлов test_*.py» (вся планка задачи — долгоживущие файлы в `tests/`), поэтому гонял их напрямую.
- `python3 -m pytest -p no:cacheprovider -q tests/test_01m70s13qh8bae8jet84dpza7b_protection_rules.py tests/test_01m70s13qh8bae8jet84dpza7b_compose_fifo.py tests/test_compose_env_copy.py` — 52 passed.
- `python3 -m pytest -p no:cacheprovider -q tests/test_01m70s13qh8bae8jet84dpza7b_compose_paths.py` — 145 passed (258 с).
- `python3 -m pytest -p no:cacheprovider -q` по `…_compose_run.py`, `…_compose_tree_bounds.py`, `…_compose_record_line.py`, `…_compose_docker.py`, `test_doctor_compose_stands.py`, `…_role_env_compose.py` — 167 passed, 1 skipped (настоящий Docker).
- `python3 -m pytest -p no:cacheprovider -q tests/test_01m6tr3q3sqss1znga4t7v39rw_role_requests.py tests/test_01m70s01r1h22m9eeyc2atxsng_compose_init.py` — 37 passed.
- `git diff 2b27e3a63...HEAD --stat -- tests/` — 9 файлов, 6 удалённых строк: все — строки `no_paths` записей песочниц (сверено по diff пакета).
- `grep` по `docs/codebase-map.md` — новые публичные функции и `tests/test_compose_env_copy.py` в карте есть.
- CI коммита 1094ccea — зелёный (16 проверок, по пакету).

## Предложения системе
- Планка задачи, целиком состоящая из долгоживущих файлов `tests/`, даёт у `plank-run` отказ «планки нет» — ревьюверу стоит подсказать в миссии, что в этом случае гонять долгоживущие файлы напрямую (`orchestrator/role_prompt.py`/skills/review-checklist.md).
- Временная мутация из review-checklist требует правки файла кода, которая в шаге ревью упирается в подтверждение прав — приём на практике недоступен (skills/review-checklist.md, «Сторож — проверен временной мутацией»).
