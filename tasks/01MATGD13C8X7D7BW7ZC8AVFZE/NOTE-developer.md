## Выяснено
ANSWER-15 исполнен на HEAD 9d05bcaba7b5bb669c78ee5620d65450d3e8fd08. До записи show подтвердил in_dev, ветку задачи и 101.16/110 USD; дерево чистое, REVIEW отсутствует. JSON status перенесён в catalog._status_line перед merge_wait/deps_wait/delivery; line(r) теперь только возвращает _status_line. Один JSON и одна строка сохраняются в обоих режимах.

## Не сработало
Новых отказов нет. Прежний опыт среды из ANSWER-14 и общий suite-run не повторялись согласно ANSWER-15.

## Где остановился
PLAN ready. Адресный pytest трёх модулей test_merge_after_module.py, test_catalog_status_log.py, test_catalog_zone_overlap.py с -k status: 16 passed, 70 deselected, 2.67s, exit 0. Карта регенерирована. Guard PLAN/NOTE: ок (2 файлов), exit 0; git diff --check: exit 0. Итоговый diff ограничен catalog.py и строкой built_at_sha карты. SPEC, тесты, остальные модули и приложение сохранены; единственное приложение SHA256 f810684f2f2fba1d6694d21113ff1cd34cd8dd0af7b8adcd802f04009ae0107d. Итоговые проверки всех потребителей, матрицу, применение PLAN и CI нового SHA ведёт сессия по ANSWER-15. Код оставлен для автокоммита, мержа нет.

## Чего не хватило
Новых блокеров нет; узкая правка и адресные проверки завершены.
