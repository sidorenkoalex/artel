---
task: 01M8MQWSR7VTXQMD7MDRAWWPQ4
type: review
author_role: reviewer
status: approved
iteration: 1
schema_version: 5
---

# REVIEW: Секретные переменные окружения не доходят до прогонов pytest раннера пульта и до дочерних процессов тестов

## Фаза A — план
- Таблица покрытия PLAN.md охватывает требования 1–9; шаги размера MR
  (правило → узел → пакет тестов → карта → прогон).
- Подход совпадает с SPEC: правило рядом с `ROLE_ENV_ALLOWLIST`, узел
  `_pytest_env` чистит копию, пакет тестов чистит сам `os.environ`.
  «Влияние на систему» соответствует diff: тронуты только
  `orchestrator/stack.py`, `orchestrator/acceptance.py::_pytest_env`,
  `tests/__init__.py` (+ регенерированная карта). Откат — revert.

## Соответствие SPEC

| Требование | Вердикт | Комментарий |
|---|---|---|
| 1 | OK | `orchestrator/stack.py:347-359`: `SECRET_ENV_NAME_PARTS` + `SECRET_ENV_NAME_LAST_PART`, `is_secret_env_name` — `upper().split("_")`, целая часть, `KEY` только последней. Значения не читает. Единственный адрес правила: grep по `orchestrator/` и `tests/*.py` — оба места очистки зовут `stack.drop_secret_env` → `is_secret_env_name`, своего повтора правила нет (указание Оператора, п. 5). |
| 2 | OK | `orchestrator/acceptance.py:96`: `stack.drop_secret_env(env)` на копии `dict(os.environ)` до `PYTHONPYCACHEPREFIX`; `os.environ` не меняется (AC-4 `after == before`). |
| 3 | OK | `_own_env`, `compose_env`, `role_env`, `ROLE_ENV_ALLOWLIST` в diff не тронуты. |
| 4 | OK | `tests/__init__.py:14-20`: код уровня модуля после существующих строк, чистит сам `os.environ`. Пульт пакет `tests` не импортирует (grep `from tests`/`import tests` по `orchestrator/`, `scripts/`, `conftest.py` — пусто), так что `os.environ` боевого пульта не затронут. |
| 5 | OK | Очищен сам `os.environ` — наследование и копии (AC-6 дочерний процесс). |
| 6 | OK | Очистка только в пакете; `tests/sandbox.py`, `tests/fixtures.py` не тронуты (AC-7, AC-8). |
| 7 | OK | `git diff main -- tests/__init__.py tests/sandbox.py tests/fixtures.py`: только 8 добавленных строк в конце `tests/__init__.py`, два других файла — пусто (указание Оператора, п. 5). |
| 8 | OK | Выключателя, команд, состояний, полей нет. |
| 9 | OK | Тесты — три долгоживущих файла задачи; значения — случайные строки; существующие тесты не менялись. |

## Замечания
Замечаний нет.

Наблюдение (не к задаче): `tests/test_01m56kcvctw5bv9twth54tw9q9_pult_pytest_unchanged.py::test_ac7_…` в шаге роли мигает на подслучае `two_sided._run_side` — и на HEAD (2 из 6 зелёных), и на базе d630269a3 (3 из 6 зелёных) с возвращёнными временно файлами базы. Причина: в шаге роли `git` в PATH — обёртка `orchestrator/role_bin/git` (`exec python3 …`), а `caller_env()` теста урезает PATH случайным подмножеством системных каталогов; без каталога `python3` обёртка падает (`exec: python3: not found` / `TypeError` в `role_git.py:97` при системном python). Задача тут ни при чём; CI зелёный.

## Реестр замечаний

| id | статус | файл/строка | суть | последствие | решение |
|---|---|---|---|---|---|

Записей нет.

## Вердикт
approved

## Проверено исполнением
- `artel.py plank-run 01M8MQWSR7VTXQMD7MDRAWWPQ4` — отказ «планки нет»: у задачи нет разовых файлов, все тесты долгоживущие в `tests/`.
- `python3 -m pytest` трёх файлов задачи + `test_01m3y7g6t3mk7a899521vf9n7b_pycache.py`, `test_01m52eedeyv14658x8vfnhcw8k_launch_places.py`, `test_01m56kcvctw5bv9twth54tw9q9_pult_pytest_unchanged.py`, `test_01m5n9v4s984grrxsmbk5jx7v1_fixtures.py`, `test_01m5kjne39phv9eawjchk7qdfs_direct_git.py`, `test_fixtures_plugin_conditional.py`, `test_stack.py` — 160 passed, 1 skipped, 1 failed. Упал подслучай `two_sided._run_side` в `…pult_pytest_unchanged.py`. Разобрал: он мигает и на базе (см. наблюдение выше) — обёртка git роли плюс урезанный PATH, к задаче не относится.
- Перебор причины: временно вернул `tests/__init__.py` и `orchestrator/acceptance.py` базы (`git show d630269a3:…`), 6 прогонов `…pult_pytest_unchanged.py` — 3 упали тем же подслучаем; на HEAD — 4 из 6. После этого файлы восстановлены `git checkout`, `git status` чистый.
- Временная мутация (возвращена): убрал `stack.drop_secret_env(env)` из `_pytest_env` и заменил очистку в `tests/__init__.py` на `drop_secret_env(dict(os.environ))`. Покраснели все 8 мест AC-5, все 12 случаев AC-4, все случаи AC-6/AC-7/AC-8: 28 failed. Код восстановлен, и после этого три файла задачи + `test_01m5kjne39phv9eawjchk7qdfs_direct_git.py` дали 68 passed, 1 skipped.
- Сверка тестов глазами против заявок «Ловит мутацию»: AC-1/AC-2 — литералы закрывают перечень, регистр, подстроку, `KEY` не последней; указания Оператора 1–4 выполнены (`CLIENT_SECRET_FILE`/`APP_SECRET_PATH`, шесть частей в AC-4, равенство в AC-5, `with place_env(...) as env`, переменная сборки до фикстуры в AC-7).

## Предложения системе
- `tests/test_01m56kcvctw5bv9twth54tw9q9_pult_pytest_unchanged.py::caller_env` + обёртка `orchestrator/role_bin/git`: в шаге роли тест мигает (обёртке нужен `python3` в урезанном PATH) — ревьюверы будут принимать это за регрессию задачи; стоит держать в урезанном PATH каталог `python3` или брать реальный git мимо обёртки (`role_git.real_git`).
