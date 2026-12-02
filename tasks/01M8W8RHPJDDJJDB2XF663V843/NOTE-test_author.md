# Записка test_author — 01M8W8RHPJDDJJDB2XF663V843

## Выяснено
- Все AC-1..AC-4 — свойства кода → один долгоживущий файл
  tests/test_01m8w8rhpjddjjdb2xf663v843_mutation_run.py (путь из зон SPEC), pytest-стиль.
  acceptance_tests/ пуст — plank-run поэтому отказывает «планки нет»; это ожидаемо.
- На базе 12/12 красные провалом проверки (assert hasattr profile_refusal; AC-4 — вывод с отказом по профилю).
- Временный стаб (profile_refusal/run_command читают поля компонента из targets.target) — 12/12 зелёные
  за ~6 с, два прогона с разными зёрнами; стаб снят, git status — только новый файл.
- Запись из двух компонентов годна только с `paths:` у каждого (иначе «не прочитан» и иной текст).
  Записи AC-3 (pytest-own, report: pult-vitest, команда не pytest, непустые select/tools/install/report_args)
  проходят targets.target; тест это проверяет до проверки отказа.
- preflight: все проверки пройдены.

## Не сработало
- Образцовые тесты tests/test_01m5npkpwfewtymbywvr797am6_mutation_run.py в среде роли
  виснут (таймаут в store.db() → git через обёртку git на PATH). Свой AC-4 обёртку git не ставит — идёт за 2–3 с.
- Самодельный unified-дифф «патч не применяется»; взят difflib, как в образце.

## Где остановился
- Шаг готов к сдаче.

## Чего не хватило
- Карту docs/codebase-map.md не регенерировал: правка вне tests/<префикс> пультом откатывается.
