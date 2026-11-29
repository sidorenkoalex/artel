# Записка analyst — 01M70S13QH8BAE8JET84DPZA7B

## Выяснено
- Номера строк ТЗ в `orchestrator/acceptance.py` сдвинуты: `_compose_prepare` — :1813-1843 (копия :1839), вызов — :1915 в `_compose_report_run`, `try` прогона — :1971, `finally` — :2004-2013 (env-файл не убирает), `_COMPOSE_KEY_FIELDS` — :1382. Суть фактов ТЗ подтверждена.
- `doctor`: `compose_record_checks` — `orchestrator/doctor/project_checks.py:748`, `find_docker` до проверок компонентов.
- `repo_context.resolve` — :85, `protected_paths` — :111; `config.is_protected_path` — :883.
- `tests/test_01m6paj61d4pyap79adrpa6mwv_compose_record.py` тоже несёт `no_paths: []`, но проверяет только запись (не прогон и не doctor) — в перечне мандата ТЗ его нет; не должен краснеть.
- Поверхность решения выбрана: `orchestrator.acceptance.compose_template_refusal(project, template_rel, protected)`; doctor и раннер зовут её.

## Не сработало
- `cd … && grep` и составные команды в Bash требуют подтверждения — только абсолютные пути, по одной команде.

## Где остановился
- SPEC.md написан (5 AC, budget 30 — рамка ТЗ, монолит предложен Оператору), `scripts/guard.py` — ок. Шаг завершён.

## Чего не хватило
- Сдвиг номеров строк ТЗ относительно кода ветки — искал `_compose_prepare` по имени.
