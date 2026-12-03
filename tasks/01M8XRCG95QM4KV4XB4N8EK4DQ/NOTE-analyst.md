# Записка аналитика

## Выяснено
- Редакция 2 SPEC по решениям 1–6 гейта SPEC: AC-5 разовый (долгоживущих тестов нет); эталон AC-1 — тот же класс в `no_stand_templates()`; AC-4 дополнен origin/чистотой/`base_sha` и шпионом `before_base`; интерфейс `_pult_stand_template() -> Path | None`; перечень состояния части «а» вписан; раздел «Матрица неослабления» с шестью элементами `путь::Класс::setUp`.
- Перечень части «а» взят из `git show refs/artifacts/01M8WMQPD5MA0KSA4B7MV2QRZM:tasks/01M8WMQPD5MA0KSA4B7MV2QRZM/SPEC.md` (раздел «Состояние стенда»); помощник `stand_state` — tests/sandbox.py:1493, `stand_git` — :1483.
- Решение 1 сверено: scripts/guard.py:5299-5300, orchestrator/advance_gates/module_code.py:152-157.
- `base_sha` = HEAD рабочей копии задачи (tests/test_long_lived_transitions.py:165), пуш базы — :160-161.
- guard.py SPEC — ок; `mandate.matrix_refusals(SPEC, шесть элементов)` — [] (ссылки «Чем покрыто после» — пути tests/…py).

## Не сработало
- `$VAR` в bash отклоняется песочницей («simple_expansion») — пути писать литералом.

## Где остановился
- Шаг завершён: SPEC.md status ready, guard ок.

## Чего не хватило
- Формат ячеек матрицы (mandate.py:465-700: `_TEST_REF_RE`, `_names`) — пришлось читать код, в скиле его нет.
