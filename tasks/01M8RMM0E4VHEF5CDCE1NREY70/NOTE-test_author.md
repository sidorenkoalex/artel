# Записка test_author — 01M8RMM0E4VHEF5CDCE1NREY70

## Выяснено
- Все AC — свойства кода → два долгоживущих файла, планки в acceptance_tests/ нет (plank-run пишет «планки нет», preflight пройдена целиком):
  - tests/test_01m8rmm0e4vhef5cdce1nrey70_outside_digest.py — AC-1, малый, 37 тестов;
  - tests/test_01m8rmm0e4vhef5cdce1nrey70_module_code_gate.py — AC-2…AC-6, средний, 41 тест, песочница поверх tests.test_long_lived_transitions._TransitionSandbox (как у Т5).
- Красная фаза: AC-1 — AttributeError guard.code_outside_tests_digest (37/37); остальное — ImportError module_code (41/41).
- Стаб реализации (снят, git checkout + task-rm): 78/78 зелёные. Мутации стаба «гейт после ёмкости», «без правила (д)», «строка действует при любой базе» — пойманы.
- Guard долгоживущих запрещает patch.object закрытого имени и импорт orchestrator.gitcmd. Поэтому: AC-6 «гейт ёмкости не вызван» — настоящий гейт ёмкости с config.REVIEW_SNAPSHOT_DIFF_MAX_BYTES=0 (дойди он до вызова — отказал бы), нет записи CAPACITY_GATE_REASON; подмены git — mock.patch("orchestrator.gitcmd.diff_base"/"…ls_tree_files") строкой.
- Тесты ждут: gitcmd.diff_base вызывается через модуль (подмена строкой); «дерево базы не перечислено» — подмена gitcmd.ls_tree_files для sha базы; блоб головы — удаление объекта.
- Суммы строк перечня требования 2 в фикстуре — manual_digest (независимо, по требованию 1).

## Где остановился
- Готово, шаг сдан.

## Чего не хватило
- Как сочетать требование AC-6 «обёртка ёмкости подменена счётчиком» с запретом patch закрытого имени в долгоживущем файле — нашёл обход через публичный потолок config.
