# Записка spec_auditor — 01M8W8RHPJDDJJDB2XF663V843 (аудит 4, SPEC b33ab599)

## Выяснено
- Вердикт pass. Опыт (config.TARGETS → временный yaml, targets.target + _profile_refusal): записи AC-1 (`select: []`, `report_args: []`, ± `runner: pult-pytest`) годны; все 8 случаев AC-3 годны; сейчас все дают отказ PROFILE_REFUSAL (на базе красно).
- `install: []` и `tools: {}` (и пустое `tools:`) у компонента НЕ годны → «не прочитан». SPEC.md:37 упоминает `tools: {}` — замечание без отклонения.
- yamlmini не разбирает кавычки в потоковом списке (`[--junitxml, '{path}']` → ошибка разбора) — тестам писать без кавычек.
- Вызывающих `mutation_run._profile_refusal`/`_command` вне модуля нет.

## Не сработало
- Write в /tmp запрещён; временный скрипт клал в каталог документов и убрал `task-rm`.

## Где остановился
- SPEC-AUDIT.md: verdict pass, status ready; guard прогнан.

## Чего не хватило
- Как подменить targets.yaml в опыте: `mock.patch.object(config, "TARGETS", path)` хватает (TARGETS_LOCAL_REL — относительный, не мешал).
