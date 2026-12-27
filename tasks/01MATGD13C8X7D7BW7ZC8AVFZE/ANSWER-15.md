---
task: 01MATGD13C8X7D7BW7ZC8AVFZE
type: answer
author_role: operator
status: ready
schema_version: 2
---

# ANSWER-15: ответ Оператора

## Ответы

Оператор согласовал одну перестановку поля status. Только orchestrator/catalog.py на 9d05bcaba7b5bb669c78ee5620d65450d3e8fd08 плюс регенерация карты, PLAN и записка по требованиям роли. Без иных правок. SPEC, приложение PLAN побайтно, проверки, пороги, тесты и все остальные файлы реализации оставить неизменными.

В CI 52079312719 контрольный исход на 9d05bcab с приложением — устранены все исходные 16 падений, один новый отказ: tests/test_merge_after_module.py::test_ac13_status_suffix_lists_unfinished_and_disappears_after_done, строка 2123. Проверка line.rstrip().endswith(suffix) падает, так как JSON сейчас стоит после [ждёт мержа: ...]. Требуется одна строка на задачу и ровно один JSON, расположенный до служебных суффиксов. Порядок остальных полей сохранить.

В catalog._status_line вставить отдельный фрагмент f"  {review_checkpoint.display(conn, r['id'])}" непосредственно перед f"{merge_wait}{deps_wait}{delivery}". В локальной line(r) внутри cmd_status оставить только return _status_line(conn, rows, r, wave_breaker_open), без прежнего добавления JSON. Оба режима status идут через line(r). Парсер _checkpoint_stand.read_snapshot использует raw_decode, поэтому следующие за JSON суффиксы допустимы. Не трогать show и watch.

Адресно проверить tests/test_merge_after_module.py -k status и тесты status токенов и зон, форму и diff. Итоговые проверки всех потребителей, матрицу, применение PLAN и полный CI на новом SHA ведёт сессия. Не запускать общий suite-run, он ещё идёт на предыдущей версии. Не повторять уже доказанную проверку среды из ANSWER-14. Если адресные проверки прошли, завершить PLAN в этом же шаге. Лимит ограничен.
