## Выяснено
Аудит завершён: SPEC-AUDIT.md, status ready, verdict fail. Guard: «ок (1 файлов)». Код не менялся; SPEC blob 9e24e82f8e9f25cf90ec88693ebc075c07a8187f и SHA-256 ТЗ сверены повторно. HEAD 4e0f3b6c2a8e04369a7adcab640df477e942623a. D2 expected=actual=пусто; ответов ANSWER нет.
Три пробела AC-2: F1 — резервный content_sha после отказа rev-parse хеширует нормализованный show и принимает старый LF-вердикт после LF→CRLF; F2 — raw CRLF ломает классификацию нетронутой выкладки в _apply_artifact_conflict_guard; F3 — _same_as_commit объявляет её правкой, и _merge_code_copy_docs отбрасывает единственную правку рабочей копии. Все случаи в зонах задачи; сохранение общих правил, без нового общего отказа.
Опыт /tmp/spec_audit_01MA8X880B5T19K614APKS2EEA_probe.py: временный Git, timeout процессов 10 с, всего 30 с. LF blob e82240ed6031b2713321f73be8be4d23dc6e9c2a, CRLF d93835702fd63bec85ea84abcbae009d1193a58e. Привязка: normal_refuses=True, fallback_refuses=False. Conflict guard: normalized layout -> SPEC исключён/1 alert, raw -> оставлен/0 alerts. Выбор копии: normalized -> правка принята/0 events, raw -> отброшена/1 event. Код не патчился: функциям поданы новые требуемые байты.
Сохранённые проверки: 42 passed/20 subtests (98.03 с), отдельно нормализация read_tree, выбор копии и BranchDocs: 3 passed/8 subtests (4.13 с). Два новых сценария размещены допустимо; свойства F1–F3 не закрыты историческими LF-проверками.
## Не сработало
Первый опыт остановлен собственной проверкой /var против /private/var; resolve корня исправил её. Неудачные шаблоны zsh заменены поиском rg --files.
## Где остановился
Итоговый артефакт готов и валиден. SPEC, ТЗ и код нетронуты, коммитов нет. Блокирующего вопроса Оператору для этого вердикта нет.
## Чего не хватило
Таблица свидетелей SPEC не включает резервную привязку content_sha и различающие байтовые случаи baseline-сравнений checkpoint; найдены при обходе всех сравнений данных SPEC.
