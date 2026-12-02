# NOTE spec_auditor

## Выяснено
- SPEC-AUDIT.md сдан: verdict concerns, status ready, guard ок.
- `fsm_merge_gate.py:268-269`: `artel-merge-carpentry-*` — `git worktree add --detach`; опыт подтвердил ФАЙЛ `.git` в каталоге → по требованию 4 такие каталоги всегда «оставлен — есть .git»; после rmtree запись в клоне — «prunable».
- «Последняя по имени» копия targets ≠ самая свежая: sorted даёт …Z-1, …Z-10, …Z-2, …Z.yaml.
- tests/test_prune.py — классовый unittest, все классы на TmpRootTest → AC-1 «без песочницы» невыполнимо буквально.
- AC-1: mtime ссылки e.txt не задан (мутация с lstat не ловится), нет `.*.tmp`. AC-3 не сверяет исход команды с aged_files.
- Мандат ANSWER-CR19-mandate-b.md нет ни в docs задачи, ни в репо; по guard.weakened_helpers дописывание помощника не ослабление.
- Все вызовы cmd_prune в tests/ — под TmpRootTest/RealGitSandbox.

## Не сработало
- bash с `$VAR`/`cd && …` отклоняется песочницей — использовать абсолютные пути; опыт с git — через `python3 -c` + tempfile.

## Где остановился
Готово.

## Чего не хватило
Правила стиля файла модуля для долгоживущих тестов (skills/test-authoring.md:125-134) — нашёл не сразу.
