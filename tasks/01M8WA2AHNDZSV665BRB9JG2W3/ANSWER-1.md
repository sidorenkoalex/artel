---
task: 01M8WA2AHNDZSV665BRB9JG2W3
type: answer
author_role: operator
status: ready
schema_version: 2
---

# ANSWER-1: ответ Оператора

## Ответы

Основание: план задач по итогам ревизии 02.12, находка CR-2026-12-02-6 (строка бэклога «CR-2026-12-02-6: бюджет задачи в центах и два теста с подстрокой числа»), требование 6 ТЗ задачи, и права этапа: слово Оператора «даю права волны g этой сесии и всем вложенным» (02.12, в сессии анализа), подтверждено в сессии заведения «Да, обеим» (02.12); правка делает проверку строже, каждая строка матрицы — «свойство сохраняется». Этот ответ несёт только мандат тестов.

1. Что разрешено. Смена вида утверждения в двух функциях ровно под требование 6 SPEC (ADR-0033, поправка 02.12.2026, А7а: иная правка утверждений — мандатом на гейте SPEC): поиск числа подстрокой заменяется поиском отдельно стоящего числа.
   - `tests/test_01m4nz5w9ztkgtw7dgzqgmp2gp_test_author_report.py::AuthorReportTest::test_ac12_author_section_counts_cost_tools_pytest_and_writes` — строки 232 и 233: `assertIn(f"{v['cost']:.2f}", section, …)` → `assertTrue(standalone(section, f"{v['cost']:.2f}"), …)`; `assertNotIn(f"{old['cost']:.2f}", section, …)` → `assertFalse(standalone(section, f"{old['cost']:.2f}"), …)`. Помощник `standalone` (строка 75) не меняется.
   - `tests/test_01m5enwtdd8np9smpfx3jn08j9_watch_report.py::Ac7ReportTest::test_ac7_report_sums_seconds_of_both_actions` — строки 237 и 238: `assertIn(f"{total} с", section, …)` и `assertNotIn(f"{only_pytest} с", section, …)` → `assertRegex`/`assertNotRegex` по `(?<![\d.,])` + `re.escape(<число>)` (граница как у `standalone`) + `" с"`.

2. Что не разрешено. Прочие утверждения этих функций (числа Write, файлов, строк, вызовы git, наличие раздела); сценарии, песочницы, генерация чисел фикстуры, помощники и код уровня модуля (`standalone`, `author_section`, `numbers`), имена функций, докстринги и строки «Ловит мутацию»; любые другие функции обоих файлов.

## Мандат

Ослабление тестов разрешено: tests/test_01m4nz5w9ztkgtw7dgzqgmp2gp_test_author_report.py::AuthorReportTest::test_ac12_author_section_counts_cost_tools_pytest_and_writes, tests/test_01m5enwtdd8np9smpfx3jn08j9_watch_report.py::Ac7ReportTest::test_ac7_report_sums_seconds_of_both_actions

## Матрица неослабления

| Что меняется | Какое свойство сейчас держит (тест, гейт, лимит, проверка — файл:строка) | Остаётся ли свойство после изменения | Чем покрыто после (тест файл:строка) или «не покрыто» | Решение |
|---|---|---|---|---|
| tests/test_01m4nz5w9ztkgtw7dgzqgmp2gp_test_author_report.py::AuthorReportTest::test_ac12_author_section_counts_cost_tools_pytest_and_writes (строка 232) — положительная проверка стоимости текущего шага подстрокой → отдельно стоящим числом | стоимость шага в окне стоит в разделе test_author отчёта (`orchestrator/report.py`, раздел шагов test_author) | да, строже: подстрока внутри другого числа («403.00» для стоимости «3.00») больше не засчитывается | tests/test_01m4nz5w9ztkgtw7dgzqgmp2gp_test_author_report.py::AuthorReportTest — та же функция, строка 232 после правки; прочие числа раздела — тем же `standalone` (строки 236–240) | ок |
| tests/test_01m4nz5w9ztkgtw7dgzqgmp2gp_test_author_report.py::AuthorReportTest::test_ac12_author_section_counts_cost_tools_pytest_and_writes (строка 233) — отрицательная проверка стоимости старого шага подстрокой → «нет отдельно стоящего числа» | окно `OPERATOR_WINDOW_DAYS` применяется: стоимость шага вне окна в разделе не показана | да: мутация «окно не применяется» выводит стоимость старого шага отдельным числом (`$X.XX`) и ловится; перестаёт ловиться только совпадение с хвостом суммы секунд «SSS.00 с» — ложный отказ без дефекта (около 0,08 % прогонов, отчёт ревизии 02.12, приложение Т, 6.3, строка 1) | tests/test_01m4nz5w9ztkgtw7dgzqgmp2gp_test_author_report.py::AuthorReportTest — та же функция, строка 233 после правки | ок |
| tests/test_01m5enwtdd8np9smpfx3jn08j9_watch_report.py::Ac7ReportTest::test_ac7_report_sums_seconds_of_both_actions (строка 237) — положительная проверка общей суммы секунд подстрокой → регулярным выражением с границей слева | в разделе test_author сумма секунд «прогон pytest» и «прогон vitest» вместе | да, строже: хвост большего числа больше не засчитывается | tests/test_01m5enwtdd8np9smpfx3jn08j9_watch_report.py::Ac7ReportTest — та же функция, строка 237 после правки | ок |
| tests/test_01m5enwtdd8np9smpfx3jn08j9_watch_report.py::Ac7ReportTest::test_ac7_report_sums_seconds_of_both_actions (строка 238) — отрицательная проверка суммы одних pytest подстрокой → регулярным выражением с границей слева | `report._test_author_steps` учитывает «прогон vitest»: сумма одних pytest в разделе не стоит | да: мутации «сравнение только с `PYTEST_RUN_ACTION`» и «секунды vitest читаются как 0.0» выводят сумму одних pytest отдельным числом и ловятся; перестаёт ловиться только совпадение с хвостом общей суммы (около 0,003 %, там же, строка 2) | tests/test_01m5enwtdd8np9smpfx3jn08j9_watch_report.py::Ac7ReportTest — та же функция, строка 238 после правки | ок |

Независимая проверка: второй аудит SPEC задачи (SPEC-AUDIT.md, spec_sha c23ebbf4, вердикт concerns) сверил строки 232–233 и 237–238 и помощник `standalone` с кодом и подтвердил по обеим функциям «да, строже» (матрица аудита, строки 3–4); замечаний к составу мандата нет.
