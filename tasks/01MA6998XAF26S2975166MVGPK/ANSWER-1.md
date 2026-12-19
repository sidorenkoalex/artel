---
task: 01MA6998XAF26S2975166MVGPK
type: answer
author_role: operator
status: ready
schema_version: 2
---

# ANSWER-1: ответ Оператора

## Ответы

1. Вариант A. Сохраняем свойства и исходы всех 52 вариантов. Ниже полная матрица, читать другие ветки не требуется. Источник — задача 01MA4YQNM027G7E9AQQCQ4WWBP, 7cf281fd1ef8af0cb62a0cfa3e7d87d9238b2c41, tests/test_01ma4yqnm027g7e9aqqcq4wwbp_idle_after_zone.py, SHA256 57fea04d1d5d83049f9d1f8a1b366e8155b7b24dc9936a80211c007d48f10b52.

Все строки относятся к задаче A проекта artel, in_dev, paused=0 без живой аренды, кроме явно указанных отличий. A и B разные задачи. Одинаковое время 2026-01-15 12:00:00Z. Важны номера событий. Число означает количество предупреждений warn именно об A. STOP — действие auto остановлен с точной деталью «in_dev: потолок ожидания зоны исчерпан», NORMAL — с деталью «in_dev: штатная остановка — команда stop». Для обычных пар старт и завершение одной роли с одинаковым actor, у событий auto актор auto. В исходных синтетических данных общий актор auto. Сохранять соответствие акторов. Запись doctor уточнена ниже.

Группа H01–H21. Поля target, state, paused, history, count. stop = STOP №10, empty = нет событий, waiting = вход в ожидание src/example.py на B при in_dev №10, interrupted = прерывание ожидания по потолку №10 с аргументами причины, 15 и B без итогового STOP, other_reason = NORMAL №10, twice = STOP №20 и №10 в таком порядке. Для каждого варианта результат список, все статусы warn и ID A.

H01  {"target": "artel", "state": "in_dev", "paused": 0, "history": "stop", "count": 1}

H02  {"target": null, "state": "in_dev", "paused": 0, "history": "stop", "count": 1}

H03  {"target": "external", "state": "in_dev", "paused": 0, "history": "stop", "count": 0}

H04  {"target": "artel", "state": "in_dev", "paused": 1, "history": "stop", "count": 0}

H05  {"target": "artel", "state": "spec_writing", "paused": 0, "history": "stop", "count": 0}

H06  {"target": "artel", "state": "spec_audit", "paused": 0, "history": "stop", "count": 0}

H07  {"target": "artel", "state": "spec_gate", "paused": 0, "history": "stop", "count": 0}

H08  {"target": "artel", "state": "tests_writing", "paused": 0, "history": "stop", "count": 0}

H09  {"target": "artel", "state": "review", "paused": 0, "history": "stop", "count": 0}

H10  {"target": "artel", "state": "verifying", "paused": 0, "history": "stop", "count": 0}

H11  {"target": "artel", "state": "acceptance", "paused": 0, "history": "stop", "count": 0}

H12  {"target": "artel", "state": "merge_gate", "paused": 0, "history": "stop", "count": 0}

H13  {"target": "artel", "state": "awaiting_human", "paused": 0, "history": "stop", "count": 0}

H14  {"target": "artel", "state": "escalated", "paused": 0, "history": "stop", "count": 0}

H15  {"target": "artel", "state": "done", "paused": 0, "history": "stop", "count": 0}

H16  {"target": "artel", "state": "killed", "paused": 0, "history": "stop", "count": 0}

H17  {"target": "artel", "state": "in_dev", "paused": 0, "history": "empty", "count": 0}

H18  {"target": "artel", "state": "in_dev", "paused": 0, "history": "waiting", "count": 0}

H19  {"target": "artel", "state": "in_dev", "paused": 0, "history": "interrupted", "count": 0}

H20  {"target": "artel", "state": "in_dev", "paused": 0, "history": "other_reason", "count": 0}

H21  {"target": "artel", "state": "in_dev", "paused": 0, "history": "twice", "count": 1}

Группа H22–H34. actions содержит тройки номер, действие, деталь. Для каждого списка проверить исходный порядок, обратный и сдвиг первого элемента в конец. expected — количество и число вхождений ID A.

H22  {"actions": [[10, "auto остановлен", "in_dev: потолок ожидания зоны исчерпан"], [11, "auto остановлен", "in_dev: штатная остановка — команда stop"]], "expected": 0}

H23  {"actions": [[11, "auto остановлен", "in_dev: потолок ожидания зоны исчерпан"], [10, "auto остановлен", "in_dev: штатная остановка — команда stop"]], "expected": 1}

H24  {"actions": [[10, "auto остановлен", "in_dev: потолок ожидания зоны исчерпан"], [11, "auto старт", ""]], "expected": 0}

H25  {"actions": [[11, "auto остановлен", "in_dev: потолок ожидания зоны исчерпан"], [10, "auto старт", ""]], "expected": 1}

H26  {"actions": [[10, "auto остановлен", "in_dev: потолок ожидания зоны исчерпан"], [11, "цикл оборван", ""]], "expected": 0}

H27  {"actions": [[11, "auto остановлен", "in_dev: потолок ожидания зоны исчерпан"], [10, "цикл оборван", ""]], "expected": 1}

H28  {"actions": [[10, "auto остановлен", "in_dev: потолок ожидания зоны исчерпан"], [11, "state -> review", ""]], "expected": 0}

H29  {"actions": [[11, "auto остановлен", "in_dev: потолок ожидания зоны исчерпан"], [10, "state -> review", ""]], "expected": 1}

H30  {"actions": [[10, "auto остановлен", "in_dev: потолок ожидания зоны исчерпан"], [11, "state -> review", ""], [12, "state -> in_dev", ""]], "expected": 0}

H31  {"actions": [[10, "auto остановлен", "in_dev: потолок ожидания зоны исчерпан"], [11, "agent run started", ""], [12, "agent run finished", ""]], "expected": 0}

H32  {"actions": [[10, "agent run started", ""], [11, "agent run finished", ""], [12, "auto остановлен", "in_dev: потолок ожидания зоны исчерпан"]], "expected": 1}

H33  {"actions": [[10, "agent run started", ""], [11, "auto остановлен", "in_dev: потолок ожидания зоны исчерпан"]], "expected": 0}

H34  {"actions": [[10, "auto остановлен", "in_dev: потолок ожидания зоны исчерпан"], [11, "заметка", "состояние не менялось"]], "expected": 1}

Группа H35–H48. Во всех случаях STOP №10 и agent run started №5. Третье событие имеет terminal и terminal_id, null означает отсутствие записи. live означает живую аренду A. В каждом варианте отдельно STOP №10 без старта с живой арендой даёт пустой результат.

H35  {"terminal": "agent run finished", "terminal_id": 6, "live": false, "count": 1}

H36  {"terminal": "agent run FAILED", "terminal_id": 6, "live": false, "count": 1}

H37  {"terminal": "agent run TIMEOUT", "terminal_id": 6, "live": false, "count": 1}

H38  {"terminal": "agent run SKIPPED", "terminal_id": 6, "live": false, "count": 1}

H39  {"terminal": "шаг оборван смертью сессии test", "terminal_id": 6, "live": false, "count": 1, "actor": "doctor", "detail": "шаг id=5 (developer), старт 0: —", "start_actor": "developer"}

H40  {"terminal": "agent run finished", "terminal_id": 12, "live": false, "count": 1, "actor": "developer", "start_actor": "developer"}

H41  {"terminal": "agent run finished", "terminal_id": 4, "live": false, "count": 0}

H42  {"terminal": "agent run FAILED", "terminal_id": 4, "live": false, "count": 0}

H43  {"terminal": "agent run TIMEOUT", "terminal_id": 4, "live": false, "count": 0}

H44  {"terminal": "agent run SKIPPED", "terminal_id": 4, "live": false, "count": 0}

H45  {"terminal": "шаг оборван смертью сессии test", "terminal_id": 4, "live": false, "count": 0, "actor": "doctor", "detail": "шаг id=5 (developer), старт 0: —", "start_actor": "developer"}

H46  {"terminal": "заметка", "terminal_id": 6, "live": false, "count": 0}

H47  {"terminal": null, "terminal_id": 6, "live": false, "count": 0}

H48  {"terminal": "agent run finished", "terminal_id": 6, "live": true, "count": 0}

Группа H49–H50. Две задачи A и B без живых аренд. События номер, действие, деталь, ID задачи подать в обратном порядке. Ожидается пустой список.

H49  {"steps": [[31, "agent run started", "", "01K00000000000000000000000A"], [32, "agent run finished", "", "01K00000000000000000000000A"], [47, "agent run started", "", "01K00000000000000000000000A"], [51, "auto остановлен", "in_dev: потолок ожидания зоны исчерпан", "01K00000000000000000000000A"]]}

H50  {"steps": [[101, "agent run started", "", "01K00000000000000000000000A"], [103, "auto остановлен", "in_dev: потолок ожидания зоны исчерпан", "01K00000000000000000000000A"], [107, "agent run finished", "", "01K00000000000000000000000B"]]}

H51. Интеграция. Реальная схема SQLite в памяти, время фиксировано как выше, блокировок нет. Задачи A–G. A STOP 10. B с target NULL, старт 11, завершение 12, STOP 13, возраст heartbeat порог плюс секунда. C NORMAL 14. D без событий. E external STOP 15. F STOP 16, возраст heartbeat порог минус секунда. G старт 17, STOP 18. По lease.is_live только F жива. Правило даёт ровно A и B. В реальном выводе doctor ровно две строки idle-after-zone, по одной на каждый ID, с [WARN] и точной деталью результата правила. Подтвердить чтение tasks, steps и leases.

H52. Интеграция. A STOP 10, auto старт 11. B NORMAL 12. C без событий. Без аренд. Правило даёт пустой список. В выводе doctor нет строк idle-after-zone. Подтвердить чтение tasks и steps.

Для H51 и H52 вызвать штатный cmd_doctor с настоящей сборкой all_checks и фактическим входом в модуль правила. Только посторонние проверки изолировать. Сохранить строки «check_git_identity: контроль» и «DOCTOR: ок». Сравнить весь дамп до и после и независимо подтвердить отсутствие попыток записи и побочных действий. Входы тестовые, никакого запуска процессов задач.

Изменения без ослабления. H39 и H45 в прежней матрице имели действие обрыва с общим актором и пустой деталью. Те же номера 6 и 4 и исходы 1 и 0 сохранить с реальным actor doctor и ссылкой на 5. H40 — положительный контроль для H53. Для H54 повторить положительный контроль H39 ещё и в позиции 12 после STOP, адрес 5, результат 1.

H53. developer старт №5, STOP №10, reviewer завершил №12. Результат 0. H54. developer старт №5, STOP №10, doctor сообщил об обрыве №12 с деталью «шаг id=55 (developer), старт 0: —». Результат 0. У H53 и H54 та же задача A и нет аренды.

Все 52 исходных варианта, два новых отрицательных и положительные контроли обязательны. Это уточнение входов, не изменение старого лока. Новое закрепление только в tests/test_doctor_idle_after_zone.py. Зоны, права, бюджет, критерии, две интеграции и ручная проверка смысла сообщения из ТЗ сохраняются.
