# Записка аналитика

## Выяснено
- Итерация 2 (возврат аудита 1 из 2): закрыты все 7 отклонений.
  1. AC-11 — красная форма: первое утверждение «scenario_limit.py есть в `_pult.changed_paths()`» (на tests_writing ветка без модуля → AssertionError). Раздел «Зелёный с рождения» не вводился (ТЗ: «Нет»). AC-10 — первым `find_spec(...) is not None`.
  2. Форма правил: dict `fixtures/sandboxes/launchers` (кортежи) + `max_variants` (int|None); `record_rules` → `(rules|None, reason|None)`, «перечня нет» = `(None, None)`. Формы выходов spec_declaration/declared/limit_findings/scenario_findings заданы.
  3. AC-10: порог 2000 оставлен (из ТЗ), мутация «чужие файлы не читаются» ловится сравнением «с load строго больше, чем без load».
  4. AC-8: находки метки у test_new и K::test_m, ни одной с test_old; варианты 3 при max_variants 2; тот же вход с max_variants None.
  5. AC-2/3/5 дополнены: usefixtures на классе/pytestmark класса/модуля, autouse класса, фикстура в теле класса, `as`, `from tests import sandbox`, setUpClass, `[]`→0, argvalues=, кортеж.
  6. AC-7: три добавленных без метки при DECLARED_NONE — порядок находок; AC-9: git+находки → GIT_REFUSAL_ACTION.
  7. load ключ: `"tests/<модуль>.py"` от корня.
- guard: ок.

## Не сработало
- `ls`/`cat` в Bash нет; grep/sed работают.

## Где остановился
- SPEC.md переписан, status: ready, guard ок.

## Чего не хватило
- NOTES-TA1-scenario-limit.md (замер ТЗ) в документах задачи нет.
