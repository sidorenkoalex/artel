# Записка analyst — 01M70S13QH8BAE8JET84DPZA7B

## Выяснено
- Второй круг (возврат с гейта SPEC, решения 1–10 Оператора). Номера строк решений сверены по `main` (= 4a90f245 для acceptance.py): `_compose_prepare` :1815, вызов :1917, `_compose_report_run` :1872, первый `config` :1935-1962, `try` :1971, `finally` :2006-2015, `_report_run` :2018, публичный псевдоним `acceptance.report_run` :5113, `report_suite_result_key` :5114 (тело :4315), данные ключа compose :4344-4347, `COMPOSE_OVERRIDE_RULE` «3: …» :1367-1379.
- doctor на main: `compose_record_checks` :768 (origin/main), порядок: роль skip → find_docker → профили.
- `config.is_protected_path` :884-917 на main — маски `**/` и `path_mask_matches` уже есть.
- Поверхности: AC-1 `compose_protection_refusal(project, compose_file, template_rel, protected)`; AC-9 `compose_key_refusal(text)`; AC-10 `compose_env_file_refusal(cfg, tree, env_file, protected)`.

## Не сработало
- `ls` в Bash нет; составные `cd … &&` — не использовать.

## Где остановился
- SPEC.md переписан по решениям 1–10 (10 AC, budget 45, монолит строкой решения 4), guard — ок. Шаг завершён.
- AC-9/AC-10 — малые критерии поверхности для правил ссылок (форма записи требования, ADR-0032), AC-8 — их подключение в раннере.

## Чего не хватило
- Публичный вход прогона compose — искал: `acceptance.report_run` (псевдоним `_report_run`, :5113) и `run_plank`.
