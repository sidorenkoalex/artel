---
task: 01M8MQWSR7VTXQMD7MDRAWWPQ4
type: plan
author_role: developer
status: ready
schema_version: 5
---

# PLAN: Секретные переменные окружения не доходят до прогонов pytest раннера пульта и до дочерних процессов тестов

## Подход
Одно правило — `orchestrator/stack.py::is_secret_env_name` и перечень
`SECRET_ENV_NAME_PARTS` (+ `SECRET_ENV_NAME_LAST_PART = "KEY"`) рядом с
`ROLE_ENV_ALLOWLIST`: имя в верхнем регистре делится по `_`, секретно, если
любая часть из перечня или последняя часть `KEY`. Рядом — помощник
`drop_secret_env(env)`, удаляющий секретные имена из изменяемого отображения
на месте; его зовут оба места очистки, так что правило вызывается из одного
адреса.

- Узел раннера пульта `orchestrator/acceptance.py::_pytest_env`: копия
  `os.environ` очищается `stack.drop_secret_env(env)` до добавления
  `PYTHONPYCACHEPREFIX`; `os.environ` пульта не трогается. `_place_env`,
  все восемь мест запуска и `two_sided.run` идут через этот узел, правок там
  не нужно. `_own_env` (`pytest-own`), `compose_env`, `role_env`, git/gh —
  не тронуты.
- Пакет тестов `tests/__init__.py`: новый код уровня модуля после
  существующих строк — `from orchestrator import stack as _stack;
  _stack.drop_secret_env(os.environ)`. Исполняется один раз на процесс при
  импорте пакета (главный pytest, рабочие xdist, планка через корневой
  `conftest.py`, запуск без pytest); `tests/sandbox.py`, `tests/fixtures.py`
  не меняются — повторной очистки нет.

Бюджет SPEC ($40) не пересматривается.

## Шаги
1. `orchestrator/stack.py`: `SECRET_ENV_NAME_PARTS`, `SECRET_ENV_NAME_LAST_PART`,
   `is_secret_env_name`, `drop_secret_env`.
2. `orchestrator/acceptance.py::_pytest_env`: очистка копии окружения.
3. `tests/__init__.py`: очистка `os.environ` при импорте пакета.
4. `python3 scripts/codebase_map.py` — карта регенерирована.
5. Тесты: долгоживущие файлы задачи
   (`tests/test_01m8mqwsr7vtxqmd7mdrawwpq4_{secret_rule,launch_places,suite_cleanup}.py`)
   и соседние модули окружения прогона — зелёные (см. «Влияние на систему»).
   Собственных тестов не добавлял: все свойства SPEC покрыты долгоживущими
   файлами задачи.

## Покрытие требований

| Требование | Шаг |
|---|---|
| 1 | 1 |
| 2 | 2 |
| 3 | 2 (тронут только `_pytest_env`) |
| 4 | 3 |
| 5 | 3 (очищен сам `os.environ` — наследование и копии) |
| 6 | 3 (очистка только в `tests/__init__.py`) |
| 7 | 1, 3 |
| 8 | 1 (выключателя нет) |
| 9 | 5 (тесты — долгоживущие файлы test_author) |

## Влияние на систему
- Затронуто окружение каждого прогона pytest раннера пульта (гейты приёмки,
  `suite-run`, `mutation-run`, двусторонний прогон) и процесса набора тестов:
  в нём больше нет переменных с именами `*_TOKEN*`, `*_SECRET*`,
  `*_PASSWORD*`, `*_PASSWD*`, `*_CREDENTIALS*`, `*_PAT*`, `*_KEY`. Тестам они
  не нужны (CI их не передаёт, `.github/workflows/ci.yml:248`).
- Гейты, лимиты, инварианты, существующие тесты не меняются. Прогнаны
  зелёными (`python3 -m pytest … -p no:cacheprovider -p timeout -o timeout=120`):
  долгоживущие файлы задачи, `test_01m3y7g6t3mk7a899521vf9n7b_pycache.py`,
  `test_01m52eedeyv14658x8vfnhcw8k_launch_places.py`,
  `test_01m56kcvctw5bv9twth54tw9q9_pult_pytest_unchanged.py`,
  `test_01m5n9v4s984grrxsmbk5jx7v1_fixtures.py` (в т.ч.
  `test_ac6_import_does_not_touch_process_state`),
  `test_01m5kjne39phv9eawjchk7qdfs_direct_git.py`,
  `test_fixtures_plugin_conditional.py`, `test_stack.py` — 160 passed;
  тесты compose/pytest-own/role_env/шаблонов байткода/dry_run и др. (16
  файлов, ссылающихся на узлы окружения) — 348 passed.
- `ROLE_ENV_ALLOWLIST` не сужен; `role_env` правилом не пользуется.
- Откат — revert одного коммита задачи.

## Риски
- Тест, которому нужна переменная запуска с секретным именем, её больше не
  увидит; по SPEC таких быть не должно (CI их не передаёт). Переменная,
  выставленная самим тестом, сохраняется.
- Импорт `orchestrator.stack` из `tests/__init__.py`: модуль тянет только
  `config`, `models`, `roles` без побочных эффектов на процесс —
  `test_ac6_import_does_not_touch_process_state` зелёный.

## Предложения системе
