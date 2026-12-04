# Записка аудитора SPEC

## Выяснено
- Факты SPEC о коде подтверждены: store.py:2150/2168 (порядок created_at DESC, id DESC), store.py:37-38 (формат now), canary.py:341-342/435/2269/2316/2079/269, config.py:525/588/805, cli.py:276-280 (canary-trigger перед canary-live), cli.py:383-387 (выход только по fail), model_tariffs.py:72/90, alerts.open_alerts(conn, kind=None) — alerts.py:111.
- Опыт sqlite: «нечитаемая-дата» сортируется ПЕРВОЙ в ORDER BY created_at DESC (кириллица > цифр) — AC-3 этим и ловит «первая строка».
- Опыт datetime: 14 сут ровно → .days=14, > timedelta(14) False; +1 с → True, .days=14; дата из будущего → -1.
- Тестов, чувствительных к числу/порядку строк all_checks или к отсутствию таблицы canary_runs после doctor, не нашёл.

## Не сработало
- `ls` в zsh не находится; список каталога — `echo *`.

## Где остановился
- SPEC-AUDIT.md написан, verdict concerns (ветка now=None с засчитанной строкой не покрыта; проверка алерта только kind trigger; части текстов треб. 5 не проверены).

## Чего не хватило
- Нет.
