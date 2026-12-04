# Записка spec_auditor — 01M8ZJQTZ2HGTWF4VN80DT279B (аудит 2)

## Выяснено
- Решения 1–3 Оператора внесены в SPEC; адреса fsm_advance.py:646 (сухой сбор), preflight.py:75 (NOT_CHECKED), preflight.py:315, test_form.py:69 верны.
- Канарейка на выходе из tests_writing состав гейтов не меняет (is_canary только в _network_address_gate) — контроль is_canary=1 доходит до гейта.
- Внешний проект без профиля (set_row(target=…)/declare_target) не доходит до пункта «долгоживущие файлы» (fsm_advance.py:620-624 journal_skip; preflight.py:323-326) — контроль пустой. Работающая форма — FunctionsSandbox.as_external() (manifest_boundaries.py:208), профиль артели.
- Модули в гейте выхода берутся из зон без условия артели (tests_writing.py:686), в предпроверке — только у артели (preflight.py:302) — асимметрия прежняя.

## Не сработало
- grep с `cd … ;` в одной команде отклоняется — нужны абсолютные пути без cd.

## Где остановился
- SPEC-AUDIT.md: concerns, одно отклонение В1 (форма контроля внешнего проекта).

## Чего не хватило
- Как стенды заводят внешний проект с профилем: FunctionsSandbox.as_external.
