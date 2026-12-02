## Выяснено
- ТЗ достаточно; SPEC.md написан (status: ready, 4 AC, budget 25, zones: orchestrator/mutation_run.py, tests/test_01m8w8rhpjddjjdb2xf663v843_mutation_run.py).
- Сверено с кодом: `_profile_refusal` — orchestrator/mutation_run.py:380-395, `_command` — :398-400 (берёт `suite_run._profile_command`), `extra` с `--junitxml` — :516-519, вызов отказа в cmd — :926.
- Команда mutation-run не проверяет состояние задачи FSM — в AC-4 состояния не перечислены.

## Не сработало
- guard: сигнал «число модулей/файлов» считает ВСЕ упоминания `orchestrator/<x>.py` по тексту SPEC, включая «только чтение»; read-only модули переписаны именами без пути.

## Где остановился
- Шаг завершён, guard ок.

## Чего не хватило
- Что `_zone_paths` в scripts/guard.py считает пути по всему тексту SPEC — нашёл только по отказу guard.
