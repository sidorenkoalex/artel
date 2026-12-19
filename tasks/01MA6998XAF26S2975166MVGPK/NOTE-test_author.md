## Выяснено
show подтвердил tests_writing до записи. HEAD: c37b4afaa47dd95b4943924555c338eccf22c758. Новый tests/test_doctor_idle_after_zone.py: 9 функций, 145 вариантов AC-1–AC-6; H01–H59, operator-пары, перестановки, контроли и две интеграции. AC-1 дополнительно различает возрастной порог фиксированными ts 2026/9999. AC-7 — markers.py: ручной смысловой вердикт и разовые operator-копии H51/H52 по SPEC.
SHA256 теста: 34de5791ec73ce65cbe1107d38b30953998b6cb192efeaae1f0d0e375d887322.
Пульт: /Users/al.sidorenko/projects/artel/orchestrator/artel.py.
Красная фаза: python3 <пульт> plank-run 01MA6998XAF26S2975166MVGPK tests/test_doctor_idle_after_zone.py — 145 failed in 0.08s, exit 1; все 145 — AssertionError «модуля ещё нет». Лог /private/tmp/idle-after-zone-red.log. Прямой pytest также исполнен с -p no:cacheprovider -p timeout -o timeout=120.
Зелёный стаб: python3 <каталог документов>/acceptance_tests/validation.txt из worktree — 145 passed in 0.62s, exit 0. Рецепт создаёт отдельную временную копию, добавляет правило и подключение настоящей all_checks; pytest в своей группе, предел 120 с, копия удалена. SHA256 стаба: 0e4883634e49178c0904efe2bd19b741713cc4002e4bf3ccebfe809cb3b0b748. Это валидация тестов, не сдаваемой реализации.
preflight той же задачи: exit 0, все выполняемые проверки пройдены; остальные проверит переход. SPEC и существующий код не изменены; git status содержит только новый тест, коммитов нет.
## Не сработало
Первый стаб: 142 passed/1 failed — в изоляцию ошибочно попал doctor.Check. Текстовая правка пропустила последнее вхождение; структурное удаление исправило список. Итоговый зелёный прогон выше относится к текущему хешу.
plank-run markers.py отказал до pytest (нет test_*.py); точный путь tests/ принят. cat нет в PATH; чтение через pathlib/rg. guard.py не поддерживает --help.
## Где остановился
Планка подготовлена до закрепления. Реализации idle_after_zone в worktree нет. Фиксация и переход остаются пульту; ручной AC-7 не выполнен.
## Чего не хватило
Основной поиск — изоляция all_checks: список включает начальную check_role_providers, но не конструктор Check. Карточек knowledge по cli.py нет.
## Предложения системе
conventions-core требует codebase_map.py после tests/, а test_author не сдаёт правки карты. Генератор выполнен; свою правку карты восстановил из HEAD. git restore отказал на index.lock вне writable roots; чтение HEAD и запись прежних байтов вернули чистый файл. Согласовать две инструкции и штатный способ отмены собственной производной правки в роли. Повтор наблюдения SPEC: cat отсутствует в PATH; полезен перечень доступных утилит чтения.
