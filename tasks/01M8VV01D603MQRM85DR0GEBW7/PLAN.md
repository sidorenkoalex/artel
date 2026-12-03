---
task: 01M8VV01D603MQRM85DR0GEBW7
type: plan
author_role: developer
status: ready
schema_version: 5
---

# PLAN: Пробное сведение файла тестов возврата с гейта SPEC по замеру мутациями

## Подход
Код пульта не меняется. Малые тесты AC-3…AC-14, AC-16, AC-17 уже дописаны
test_author в `tests/test_answer_mandate.py` и `tests/test_spec_gate_decision.py`
(коммит ed1ef9703) и зафиксированы перечнем сумм — их не трогаю. Работа
разработчика — удаление 17 тестов требования 1 из
`tests/test_01m6kb0sjhda4d4gnem7pgz40p_decision_reject.py` по мандату ANSWER-4
(«Ослабление тестов разрешено: tests/test_01m6kb0sjhda4d4gnem7pgz40p_decision_reject.py»).
Удаление чисто вычитающее: шесть функций целиком и элементы списков
вариантов `parametrize` четырёх функций; прочие операторы модуля
(помощники `give_answer`, `comma_id`, `mandate_decision`, импорты,
константы `STUBS`, `ONLY_TESTS`, `HEADER`) остаются, даже если больше не
используются удалёнными тестами, — AC-15 требует попарного совпадения по AST.
Бюджет SPEC ($40) не пересматривается.

## Шаги
1. Удалить из файла функции `test_ac2_blank_lines_and_spaces_before_header_pass`,
   `test_ac5_template_stub_refused`, `test_ac5_nested_mandate_fragment_not_a_stub`,
   `test_ac6_all_prior_numbers_with_noise_or_punctuation_pass`,
   `test_ac7_id_mandate_with_comma_passes_only_after_answer`,
   `test_ac7_text_after_mandate_line_is_part_of_it`.
2. Сократить списки вариантов: `test_ac3_empty_missing_or_repeated_field_refused` →
   `["Утверждения о коде и поведении"]`; `test_ac4_field_not_in_form_refused` —
   без `Чем проверяется`; `test_ac4_field_in_form_passes` — только `Зоны`;
   `test_ac5_nested_fragment_angle_brackets_and_comment_pass` → `["comment"]`.
3. Регенерировать карту `python3 scripts/codebase_map.py`.
4. Проверка: `artel.py plank-run 01M8VV01D603MQRM85DR0GEBW7` — 2 passed
   (AC-2 набор id, AC-15 сверка по AST); `python3 -m pytest
   tests/test_01m6kb0sjhda4d4gnem7pgz40p_decision_reject.py tests/test_answer_mandate.py
   tests/test_spec_gate_decision.py -p no:cacheprovider -p timeout -o timeout=120`
   — 68 passed, 40 subtests passed (86.6 с на три файла).

## Покрытие требований

| Требование | Шаг |
|---|---|
| 1 | 1, 2 |
| 2 | — (свойства (а)–(л) держат долгоживущие тесты test_author; мандат и матрица — ANSWER-4) |
| 3 | — (тесты AC-3…AC-6 дописаны test_author, зелёные на базе) |
| 4 | — (то же, строки «Ловит мутацию» в тестах test_author) |
| 5 | — (тесты AC-7…AC-14, AC-16, AC-17 дописаны test_author) |
| 6 | 1, 2 — существующие тесты двух файлов не тронуты |

## Влияние на систему
Ослабление набора тестов — 17 тестов файла решения возврата — идёт по
мандату Оператора ANSWER-4 с матрицей неослабления; свойства без держателя
держат долгоживущие тесты AC-7…AC-14, AC-16, AC-17 той же ветки (условие
п. 3 ANSWER-4: сливаются одной задачей). Гейты, лимиты, код пульта не
меняются. Время полного набора падает (файл шёл 129 с). Откат — revert
merge-коммита задачи.

## Риски
- Вторая часть AC-2 (≤ 86 с в CI) проверяется только отчётом CI ветки;
  локально три файла вместе прошли за 86.6 с, отдельный замер файла не делал.

## Предложения системе
- Хвостовые имена (`STUBS`, `ONLY_TESTS`, помощники) в сведённом файле могут
  стать неиспользуемыми; AC-15 запрещает их убрать в этой задаче — если в
  будущем появится линтер неиспользуемых имён, понадобится отдельная уборка.
