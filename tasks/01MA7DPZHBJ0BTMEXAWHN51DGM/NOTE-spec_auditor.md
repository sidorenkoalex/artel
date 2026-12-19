## Выяснено
SPEC blob SHA подтверждён: 2755654d0646b2ee15ae2dd5442d7236d3924acf. HEAD кода 8e5a2295e6ad79c75bf99ddf7a299a5d4fd66d25, состояние БД spec_audit. ANSWER и решений гейта в брифе нет.
Исходное расхождение подтверждено кодом и опытом: guard.acceptance_traceability_errors и amend._branch_traceability_errors отвергают AC-2 из markers.py; ручная приёмка этот источник читает.
Временный probe.py (timeout 20s) различил: обработку лишь первой из двух manual-пометок; потерю конфликта двух причин внутри одного файла через scan_ac_content; разрешение после удаления test_ac2_old при сохранении прежнего manual AC-2. Перечисленные в SPEC входы этих трёх границ явно не закрепляют. Вердикт concerns, без блокирующих вопросов. Также R4: нет явного перечня состояний применимости, требуемого скилом; новые состояния или state-аргумент не предлагаются.
D2: expected=set(), actual=set(), refusal=None. Новая поверхность отсутствует. Целевые существующие тесты: BranchTraceabilityErrorsTest и manual_marker_in_non_test_prefixed_file_is_seen — 5 passed.
## Не сработало
У guard нет --help: он трактует этот аргумент как имя файла. Штатный вызов python3 scripts/guard.py <абсолютный путь SPEC-AUDIT.md> успешно выполнен.
## Где остановился
Полный SPEC-AUDIT.md записан, status ready, verdict concerns, четыре замечания. Guard: ок (1 файлов), exit 0. SPEC SHA повторно совпал; git status --short пуст. Артефакты не коммитились.
## Чего не хватило
Карточки knowledge по orchestrator/amend.py отсутствуют. Разбор старых регрессий выполнен по коду и поиску вызывающих мест.
