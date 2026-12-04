# Записка spec_auditor (SPEC sha af991aab, круг 2)

## Выяснено
- Решения гейта №1 (1–9) внесены в SPEC полностью; их утверждения о коде верны (опыт AC-1 по настоящим `_doc_commit_path_refusal`/`is_protected_path`; `_build_doc_commit` сравнивает базу `None` корректно, notes.py:1144).
- Новые находки: (1) AC-5 подменяет `config.ROOT`, но `config.DB` вычислен при импорте (config.py:14), `store.db` открывает его (store.py:404) — «БД не создана» не ловит обращение к БД и пишет в настоящий корень; (2) запрет `\` в AC-1 без входа (`is_protected_path("CLAUDE.md\\x")` True); (3) разовые AC-9–20 не задают стенд песочницы (`real_git` + `clone_artel_from_origin`) — риск push в настоящий origin; (4) треб. 7(а) не требует `--from` = корень рабочего дерева.
- Существующие тесты не ломаются; гейт tests_writing требует AssertionError и у планки (tests_writing.py:1384), правило hasattr — в skills/test-authoring.md:458.
- Из 121 числовой константы config.py 4 не поднять командой (имя в выражении/кортеж) — ограничение решения 3.

## Не сработало
- grep с `cd … ;` и составные команды с `$W` требуют подтверждения — звать по одной команде с абсолютным путём.

## Где остановился
SPEC-AUDIT.md сдан: status ready, verdict concerns, 4 отклонения; guard — ок.

## Чего не хватило
Где живёт путь БД (config.DB при импорте, не от ROOT) — искал через sandbox.isolate_pult_db.
