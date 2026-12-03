# Записка analyst — 01M8XRC92XWVHVVWW1T4Q6B2R8

## Выяснено
- Шаг 2 (возврат 1 с гейта SPEC, решения 1–5): все пять утверждений Оператора сверены с кодом ветки — верны (fixtures_plugin_conditional.py:64-68 cwd=tmp_path; module_code_gate.py:53/:185 RealPultGitTest.setUp; sandbox.py:1881 TmpRootTest; preflight.py:79 parents[1]; shared_fixtures.py:189 loadTestsFromTestCase).
- Внесено: 2а — parents[k] = k+1 шагов; 2б — тестовое имя по последнему сегменту (+run/debug у тестового класса); 2в(1) — относительный литерал tests/… снимается cwd= от tmp_path/tmp_path_factory/tempfile; 2в(2) — loadTestsFromTestCase; треб. 3 дополнено. AC-1/2/3 — образцы и мутации из решений. Новый раздел «Решения Оператора на гейте SPEC (возврат 1)» — решение → требование/AC.
- Тонкость: `TmpRootTest.setUp(self)` по правилу последнего сегмента и так не признак, поэтому исключение песочниц ловит только `TmpRootTest()` — так и написано в AC-2.
- Бюджет $50 оставлен.

## Не сработало
- Bash: только одиночные команды с абсолютными путями.

## Где остановился
- SPEC.md обновлён, status: ready, guard — ок.

## Чего не хватило
- —
