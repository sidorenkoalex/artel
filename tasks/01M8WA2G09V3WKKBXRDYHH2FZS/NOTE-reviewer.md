## Выяснено
- Итерация 1: код соответствует требованиям 1–9; планка 29 passed; тесты файлов задачи 121 passed; карта свежая (diff только built_at_sha).
- Правки тестов — ровно по мандату ANSWER-2.
- R1-F1 (major): остановка auto / repeated_hook_refusal держатся только разовой планкой; признак guard «git-модуль» (scripts/guard.py:4135) срабатывает только на импорт orchestrator.gitcmd/artifact_branch — сторож в tests/test_auto.py собирается на литералах журнала.
- R1-F2 (minor): длинная строка импорта orchestrator/auto.py:17–19.

## Не сработало
- Process substitution в Bash отклоняется — карту сравнивал через git diff и checkout.

## Где остановился
- REVIEW.md iteration 1, changes_requested.

## Чего не хватило
- Как ANSWER-3 соотносится с ADR-0018 п.3 (сторож после мержа) — пришлось решать самому.
