---
task: 01M8VV01D603MQRM85DR0GEBW7
type: answer
author_role: operator
status: ready
schema_version: 2
---

# ANSWER-4: ответ Оператора

## Ответы

---
task: 01M8VV01D603MQRM85DR0GEBW7
type: answer
author_role: operator
status: ready
schema_version: 2
---

# Мандат Оператора на гейте SPEC

Основание: пробное сведение файла по паспорту замера мутациями (`docs/research/test-consolidation/decision-reject/`), решения Оператора ANSWER-1…ANSWER-3 и решение гейта SPEC 02.12.2026 (шесть решений возврата). Этот ответ несёт только мандат тестов.

1. Что разрешено: удаление 17 тестов требования 1 SPEC из `tests/test_01m6kb0sjhda4d4gnem7pgz40p_decision_reject.py` — шести функций целиком и десяти вариантов параметризации четырёх функций — и смена id трёх остающихся вариантов `test_ac4_*`, перечисленная в AC-2.
2. Что не разрешено: правка остающихся функций, их утверждений, помощников и кода уровня модуля (держит AC-15); правка существующих тестов `tests/test_answer_mandate.py` и `tests/test_spec_gate_decision.py` (требование 6 SPEC).
3. Условие: удаление сливается только вместе с малыми тестами AC-3…AC-14, AC-16, AC-17 одной задачей; свойства (а)–(л) раздела SPEC «Свойства без держателя» держат AC-7…AC-14, AC-16, AC-17.
4. Принято без держателя: журнал возврата больше не сверяется с текстом файла решения, у которого есть ведущие пустые строки (свойство (и) SPEC).

## Мандат

Ослабление тестов разрешено: tests/test_01m6kb0sjhda4d4gnem7pgz40p_decision_reject.py

## Матрица неослабления

| Что меняется | Какое свойство сейчас держит (тест, гейт, лимит, проверка — файл:строка) | Остаётся ли свойство после изменения | Чем покрыто после (тест файл:строка) или «не покрыто» | Решение |
|---|---|---|---|---|
| удаление `tests/test_01m6kb0sjhda4d4gnem7pgz40p_decision_reject.py::test_ac5_template_stub_refused` | заглушка шаблона в каждом из шести полей отклоняется как заглушка, а не формой или мандатом (`orchestrator/spec_gate_decision.py:221`); строки заглушек кода совпадают с шаблоном (`orchestrator/spec_gate_decision.py:36`) | да | AC-7 — входы литералами из строк полей `templates/SPEC-GATE-DECISION.md` | ок при условии: AC-7 |
| удаление `tests/test_01m6kb0sjhda4d4gnem7pgz40p_decision_reject.py::test_ac6_all_prior_numbers_with_noise_or_punctuation_pass` (оба варианта) | ссылки на прежние решения с шумом (даты, `AC-<n>`, id задачи) и со знаком после номера засчитываются (`orchestrator/spec_gate_decision.py:71`) | да | AC-8 | ок при условии: AC-8 |
| удаление варианта `tests/test_01m6kb0sjhda4d4gnem7pgz40p_decision_reject.py::test_ac4_field_in_form_passes[Утверждения о коде и поведении-values0]` | диапазон строк `путь:1863–1865` принимается (`orchestrator/spec_gate_decision.py:68`); `fsm.py:1863,` без «/» засчитывается по расширению (`:98`, `:100`) | да; плюс значение `файл:строка` в обратных кавычках (`:98`) | AC-9, AC-12 (оба входа, второй — в обратных кавычках) | ок при условии: AC-9, AC-12 |
| удаление варианта `tests/test_01m6kb0sjhda4d4gnem7pgz40p_decision_reject.py::test_ac4_field_in_form_passes[Существующие тесты-values1]` | путь `tests/…` в обратных кавычках засчитывается (`orchestrator/spec_gate_decision.py:93`, `:127`) | да | AC-11 | ок при условии: AC-11 |
| удаление варианта `tests/test_01m6kb0sjhda4d4gnem7pgz40p_decision_reject.py::test_ac4_field_not_in_form_refused[Чем проверяется-values1]` | «Чем проверяется» без `AC-<n>` или без пометки отклоняется (`orchestrator/spec_gate_decision.py:119-123`) | да | AC-10 | ок при условии: AC-10 |
| удаление `tests/test_01m6kb0sjhda4d4gnem7pgz40p_decision_reject.py::test_ac5_nested_mandate_fragment_not_a_stub` и вариантов `test_ac5_nested_fragment_angle_brackets_and_comment_pass[nested_experience]`, `[angle_id]` | вложенный фрагмент шаблона и угловые скобки — не заглушка (`orchestrator/spec_gate_decision.py:221`) | да | AC-13; отказ «на spec_gate — только мандат тестов» держит остающийся `tests/test_01m6kb0sjhda4d4gnem7pgz40p_decision_reject.py::test_ac7_non_test_mandate_refused` | ок при условии: AC-13 |
| удаление `tests/test_01m6kb0sjhda4d4gnem7pgz40p_decision_reject.py::test_ac7_text_after_mandate_line_is_part_of_it` | текст после строки мандата в той же строке входит в неё (`orchestrator/spec_gate_decision.py:269`) ; элемент мандата сравнивается с поданными целиком (`:302`) | да | AC-14 — оба утверждения: `mandate_lines` и `mandate_refusal` с элементом длиннее поданного | ок при условии: AC-14 |
| удаление `tests/test_01m6kb0sjhda4d4gnem7pgz40p_decision_reject.py::test_ac2_blank_lines_and_spaces_before_header_pass` | пустые строки и пробелы до заголовка и пробелы после него допустимы на пути разбора (`orchestrator/spec_gate_decision.py:87`, `:164`) | да | AC-16 | ок при условии: AC-16 |
| то же | журнал возврата хранит текст файла решения с ведущими пустыми строками | нет | не покрыто | принято Оператором (п.4 выше) |
| удаление `tests/test_01m6kb0sjhda4d4gnem7pgz40p_decision_reject.py::test_ac7_id_mandate_with_comma_passes_only_after_answer` | мандат по идентификатору с запятой: до `answer` — отказ, после — принят | да | `tests/test_01m6kb0sjhda4d4gnem7pgz40p_decision_reject.py::test_ac7_two_mandate_lines_each_checked`, `tests/test_01m6kb0sjhda4d4gnem7pgz40p_decision_reject.py::test_ac7_id_mandate_prefix_before_comma_refused` | ок |
| то же | мандат при пустом списке ответов Оператора отклоняется (`orchestrator/spec_gate_decision.py:294-303`) | да | AC-17 | ок при условии: AC-17 |
| удаление вариантов `tests/test_01m6kb0sjhda4d4gnem7pgz40p_decision_reject.py::test_ac3_empty_missing_or_repeated_field_refused` [Текст], [Чем проверяется], [Существующие тесты], [Прежние решения], [Зоны] | пустое, опущенное или повторённое поле отклоняется с номером решения и именем поля; цикл общий по `FIELDS` (`orchestrator/spec_gate_decision.py:215-220`) | да | `tests/test_01m6kb0sjhda4d4gnem7pgz40p_decision_reject.py::test_ac3_empty_missing_or_repeated_field_refused[Утверждения о коде и поведении]` | ок |
| все 17 удаляемых тестов: мутации паспорта, которые они ловят | каждую мутацию паспорта ловят на трёх зёрнах | да | держатели `holders_seed_s1` в `passport.json` — остающиеся тесты файла; AC-1 (проверка приёмки на исходной и свежей выборке) | ок при условии: AC-1 |
| смена id: `tests/test_01m6kb0sjhda4d4gnem7pgz40p_decision_reject.py::test_ac4_field_not_in_form_refused[Существующие тесты-values2]` → `-values1`, `[Зоны-values3]` → `-values2`, `tests/test_01m6kb0sjhda4d4gnem7pgz40p_decision_reject.py::test_ac4_field_in_form_passes[Зоны-values2]` → `-values0` | те же тесты под прежними id | да — функции не меняются | те же функции под новыми id в tests/test_01m6kb0sjhda4d4gnem7pgz40p_decision_reject.py (AC-2, AC-15) | ок |
| остающиеся 27 тестов файла tests/test_01m6kb0sjhda4d4gnem7pgz40p_decision_reject.py | их утверждения, помощники и код уровня модуля | да | AC-15 (сверка с базой по AST), AC-2 (набор id) | ок при условии: AC-15, AC-2 |

Независимая проверка: годно — проверка 02.12.2026 без контекста сессии: первая по 106 утверждениям 17 удаляемых тестов («годно при условии», пять пробелов), после возврата SPEC файлом решения — повторная по SPEC второй редакции («годно», пробелы закрыты AC-7, AC-12, AC-14, AC-16, AC-17, новых нет; отчёт check-mandate-matrix.md в папке заметок сессии).
