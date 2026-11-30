# Записка spec_auditor (SPEC sha dc1d402a…)

## Выяснено
- Мутация AC-1 «`_snapshot_entry`: `os.stat` вместо `os.lstat`» (точечная, только в `_snapshot_entry`) даёт запись `("link", 192, цель)` вместо `("link", 68, цель)` — форма `("link", …, цель)` и «нет ключей под ссылкой» её НЕ ловят; ловит только сверка размера с `os.lstat`/длиной цели. Глобальная подмена `os.lstat = os.stat` иначе: `os.path.islink` ломается, обход уходит в петлю и падает ELOOP. Проверено опытом на `RealGitSandbox` 30.11.
- «часть `assertion_changes` (:2470-2480)» — на деле `_changed_fixture_names` (guard.py:2445, зовёт `weakened_helpers` :2428), и код механизма там :2470-2477 и :2484-2485.
- `link_artel_clone_to_root` — sandbox.py:1552 (не :1550). Прочие адреса SPEC сходятся.
- `namedtuple` остаётся в использовании (sandbox.py:347); `signal`, `pytest` в sandbox.py — только механизм.
- Тест `live_child` в процессе теста без убийства и сбора `sleep 30` загрязнит отпечаток процессов соседних тестов того же процесса (backlog_rows_check).
- ANSWER-файлов нет, решений Оператора на гейте SPEC нет.

## Где остановился
Аудит записан в SPEC-AUDIT.md, verdict concerns.

## Чего не хватило
Сразу не было понятно, что `os.path.islink` внутри зовёт `os.lstat` — из-за этого глобальная мутация ведёт себя не так, как точечная.
