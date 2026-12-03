# Записка test_author — 01M8WMQPD5MA0KSA4B7MV2QRZM

## Выяснено
- SPEC велит AC-1/AC-2 «новым классом в конце tests/test_sandbox.py», но
  guard (`scripts/guard.py::appended_test_functions` →
  `code_outside_tests_digest`) считает новый ClassDef кодом вне тестовых
  функций («код вне тестовых функций изменён»). Поэтому оба метода дописаны
  в последний существующий класс `SandboxFixtureBuildersTest` (он в конце
  файла; unittest, subTest). `appended_function_errors` по ним — пусто.
- `from tests import sandbox` стоит перед `assert hasattr(...)`: модульный
  импорт файла менять нельзя, иначе имени `sandbox` нет.
- AC-3 — `acceptance_tests/test_ac3_templates_placement.py` (красен первой
  строкой hasattr); AC-4 — `acceptance_tests/test_ac4_fallback_path.py`
  (Зелёный с рождения: 12 случаев, на базе все зелёные — числа SPEC сошлись).
- Валидация стабом (дописан в конец tests/sandbox.py и удалён, дифф
  sandbox.py пуст): все 4 теста зелёные; мутации «ключ без окружения»
  (AC-2) и «копия origin при сдвинутом HEAD» (AC-1) ловятся.
- preflight: все проверки пройдены.

## Не сработало
- `scripts/codebase_map.py` меняет docs/codebase-map.md — откатил: правка
  вне tests/ у test_author недопустима; карту обновит разработчик.

## Где остановился
- Готово к сдаче.

## Чего не хватило
- Противоречие формы «новый класс» в SPEC и правила дописывания guard —
  стоило сверить на аудите SPEC.
