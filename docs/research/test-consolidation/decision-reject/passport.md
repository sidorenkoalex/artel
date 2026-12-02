# Паспорт файла `tests/test_01m6kb0sjhda4d4gnem7pgz40p_decision_reject.py` (полный замер 02.12.2026, пин a9909ccc)

Тестов 44 (129 с по карте), функций 29. Мутаций 170 в 30 функциях пульта (все, что тесты файла исполняют и что исполняет не больше 60 тестов набора; 10 генераторов и лямбд пропущены), до восьми на функцию; каждая — против тестов файла, исполняющих функцию, на трёх зёрнах (s1, s2, s3; зерно задаёт плагин замера через глобальный `random`). Контроль без мутаций — шесть прогонов, все 44 зелёные.

## Итог

- Избыточны на каждом зерне одни и те же 17 тестов (57 с из 129 с); их удаление не теряет ни одной мутации ни на одном зерне.
- Функции целиком избыточные: ['test_ac2_blank_lines_and_spaces_before_header_pass', 'test_ac5_nested_mandate_fragment_not_a_stub', 'test_ac5_template_stub_refused', 'test_ac6_all_prior_numbers_with_noise_or_punctuation_pass', 'test_ac7_id_mandate_with_comma_passes_only_after_answer', 'test_ac7_text_after_mandate_line_is_part_of_it'].
- Функции, избыточные частично (варианты параметризации): [('test_ac3_empty_missing_or_repeated_field_refused', 5, 6), ('test_ac4_field_in_form_passes', 2, 3), ('test_ac4_field_not_in_form_refused', 1, 4), ('test_ac5_nested_fragment_angle_brackets_and_comment_pass', 2, 3)].
- Не пойманы ни одним тестом файла ни на одном зерне: 44 мутации из 170 (26 %); из них 11 не ловит никто в наборе (раздел в конце).
- Неустойчивых мутаций (ловятся не на всех зёрнах) — 16; вывод «избыточен» от зерна не зависит.

## Избыточные тесты и держатели (зерно s1)

| Тест | с | Мутаций поймано | Держатели |
|---|---|---|---|
| `test_ac4_field_in_form_passes[Утверждения о коде и поведении-values0]` | 5.4 | 57 | `test_ac12_decision_without_value_refused`, `test_ac3_empty_missing_or_repeated_field_refused[Утверждения о коде и поведении]`, `test_ac4_field_in_form_passes[Зоны-values2]`, `test_ac4_field_not_in_form_refused[Зоны-values3]`, `test_ac5_nested_fragment_angle_brackets_and_comment_pass[comment]`, `test_ac7_non_test_mandate_refused`, `test_ac8_command_refusals_print_no_list` |
| `test_ac4_field_in_form_passes[Существующие тесты-values1]` | 5.4 | 57 | `test_ac12_decision_without_value_refused`, `test_ac3_empty_missing_or_repeated_field_refused[Утверждения о коде и поведении]`, `test_ac4_field_in_form_passes[Зоны-values2]`, `test_ac4_field_not_in_form_refused[Зоны-values3]`, `test_ac5_nested_fragment_angle_brackets_and_comment_pass[comment]`, `test_ac7_non_test_mandate_refused`, `test_ac8_command_refusals_print_no_list` |
| `test_ac6_all_prior_numbers_with_noise_or_punctuation_pass[punctuation]` | 5.2 | 55 | `test_ac12_decision_without_value_refused`, `test_ac3_empty_missing_or_repeated_field_refused[Утверждения о коде и поведении]`, `test_ac4_field_in_form_passes[Зоны-values2]`, `test_ac5_nested_fragment_angle_brackets_and_comment_pass[comment]`, `test_ac7_non_test_mandate_refused`, `test_ac8_command_refusals_print_no_list`, `test_ac9_text_reason_with_decision_header_refused` |
| `test_ac6_all_prior_numbers_with_noise_or_punctuation_pass[with_noise]` | 5.2 | 56 | `test_ac12_decision_without_value_refused`, `test_ac3_empty_missing_or_repeated_field_refused[Утверждения о коде и поведении]`, `test_ac4_field_in_form_passes[Зоны-values2]`, `test_ac5_nested_fragment_angle_brackets_and_comment_pass[comment]`, `test_ac7_non_test_mandate_refused`, `test_ac8_command_refusals_print_no_list`, `test_ac9_text_reason_with_decision_header_refused` |
| `test_ac7_id_mandate_with_comma_passes_only_after_answer` | 4.1 | 85 | `test_ac12_decision_without_value_refused`, `test_ac5_nested_fragment_angle_brackets_and_comment_pass[comment]`, `test_ac7_id_mandate_prefix_before_comma_refused`, `test_ac7_non_test_mandate_refused`, `test_ac7_two_mandate_lines_each_checked[both]` |
| `test_ac5_nested_fragment_angle_brackets_and_comment_pass[angle_id]` | 3.4 | 49 | `test_ac12_decision_without_value_refused`, `test_ac3_empty_missing_or_repeated_field_refused[Утверждения о коде и поведении]`, `test_ac4_field_not_in_form_refused[Зоны-values3]`, `test_ac5_nested_fragment_angle_brackets_and_comment_pass[comment]`, `test_ac7_non_test_mandate_refused` |
| `test_ac3_empty_missing_or_repeated_field_refused[Чем проверяется]` | 3.3 | 40 | `test_ac12_decision_without_value_refused`, `test_ac2_header_section_and_numbering_refused`, `test_ac3_empty_missing_or_repeated_field_refused[Утверждения о коде и поведении]`, `test_ac4_field_not_in_form_refused[Зоны-values3]`, `test_ac7_non_test_mandate_refused` |
| `test_ac3_empty_missing_or_repeated_field_refused[Существующие тесты]` | 3.1 | 40 | `test_ac12_decision_without_value_refused`, `test_ac2_header_section_and_numbering_refused`, `test_ac3_empty_missing_or_repeated_field_refused[Утверждения о коде и поведении]`, `test_ac4_field_not_in_form_refused[Зоны-values3]`, `test_ac7_non_test_mandate_refused` |
| `test_ac2_blank_lines_and_spaces_before_header_pass` | 3.0 | 43 | `test_ac12_decision_without_value_refused`, `test_ac3_empty_missing_or_repeated_field_refused[Утверждения о коде и поведении]`, `test_ac5_nested_fragment_angle_brackets_and_comment_pass[comment]`, `test_ac7_non_test_mandate_refused` |
| `test_ac3_empty_missing_or_repeated_field_refused[Прежние решения]` | 2.8 | 40 | `test_ac12_decision_without_value_refused`, `test_ac2_header_section_and_numbering_refused`, `test_ac3_empty_missing_or_repeated_field_refused[Утверждения о коде и поведении]`, `test_ac4_field_not_in_form_refused[Зоны-values3]`, `test_ac7_non_test_mandate_refused` |
| `test_ac7_text_after_mandate_line_is_part_of_it` | 2.8 | 67 | `test_ac12_decision_without_value_refused`, `test_ac7_id_mandate_prefix_before_comma_refused`, `test_ac7_non_test_mandate_refused`, `test_ac7_two_mandate_lines_each_checked[one]` |
| `test_ac5_template_stub_refused` | 2.7 | 40 | `test_ac12_decision_without_value_refused`, `test_ac2_header_section_and_numbering_refused`, `test_ac3_empty_missing_or_repeated_field_refused[Утверждения о коде и поведении]`, `test_ac4_field_not_in_form_refused[Зоны-values3]`, `test_ac7_non_test_mandate_refused` |
| `test_ac5_nested_fragment_angle_brackets_and_comment_pass[nested_experience]` | 2.7 | 46 | `test_ac12_decision_without_value_refused`, `test_ac3_empty_missing_or_repeated_field_refused[Утверждения о коде и поведении]`, `test_ac5_nested_fragment_angle_brackets_and_comment_pass[comment]`, `test_ac7_non_test_mandate_refused` |
| `test_ac3_empty_missing_or_repeated_field_refused[Текст]` | 2.5 | 40 | `test_ac12_decision_without_value_refused`, `test_ac2_header_section_and_numbering_refused`, `test_ac3_empty_missing_or_repeated_field_refused[Утверждения о коде и поведении]`, `test_ac4_field_not_in_form_refused[Зоны-values3]`, `test_ac7_non_test_mandate_refused` |
| `test_ac4_field_not_in_form_refused[Чем проверяется-values1]` | 2.1 | 36 | `test_ac12_decision_without_value_refused`, `test_ac2_header_section_and_numbering_refused`, `test_ac4_field_not_in_form_refused[Зоны-values3]`, `test_ac7_non_test_mandate_refused` |
| `test_ac3_empty_missing_or_repeated_field_refused[Зоны]` | 2.0 | 40 | `test_ac12_decision_without_value_refused`, `test_ac2_header_section_and_numbering_refused`, `test_ac3_empty_missing_or_repeated_field_refused[Утверждения о коде и поведении]`, `test_ac4_field_not_in_form_refused[Зоны-values3]`, `test_ac7_non_test_mandate_refused` |
| `test_ac5_nested_mandate_fragment_not_a_stub` | 1.6 | 52 | `test_ac12_decision_without_value_refused`, `test_ac7_non_test_mandate_refused` |

## Мутации, не пойманные никем

| № | Функция | Вид | Строка |
|---|---|---|---|
| 3 | `orchestrator/advance_gates/mandate.py::_record_test_id_refusal` | возврат None | 368 |
| 6 | `orchestrator/advance_gates/mandate.py::_record_test_id_refusal` | возврат None | 365 |
| 8 | `orchestrator/advance_gates/mandate.py::_record_test_id_refusal` | возврат None | 361 |
| 10 | `orchestrator/advance_gates/mandate.py::_record_test_id_refusal` | возврат None | 373 |
| 11 | `orchestrator/advance_gates/mandate.py::_test_id_refusal` | возврат None | 328 |
| 14 | `orchestrator/advance_gates/mandate.py::_test_id_refusal` | возврат None | 330 |
| 15 | `orchestrator/advance_gates/mandate.py::_test_id_refusal` | сравнение наоборот | 329 |
| 16 | `orchestrator/advance_gates/mandate.py::_test_id_refusal` | условие наоборот | 342 |
| 17 | `orchestrator/advance_gates/mandate.py::_test_id_refusal` | возврат None | 333 |
| 18 | `orchestrator/advance_gates/mandate.py::_test_id_refusal` | сравнение наоборот | 335 |
| 21 | `orchestrator/advance_gates/mandate.py::_weakening_scope_refusal` | возврат None | 208 |
| 22 | `orchestrator/advance_gates/mandate.py::_weakening_scope_refusal` | условие наоборот | 233 |
| 24 | `orchestrator/advance_gates/mandate.py::_weakening_scope_refusal` | возврат None | 236 |
| 25 | `orchestrator/advance_gates/mandate.py::_weakening_scope_refusal` | условие наоборот | 203 |
| 26 | `orchestrator/advance_gates/mandate.py::_weakening_scope_refusal` | сравнение наоборот | 221 |
| 27 | `orchestrator/answer.py::_has_independent_check` | константа наоборот | 165 |
| 29 | `orchestrator/answer.py::_has_independent_check` | условие наоборот | 162 |
| 31 | `orchestrator/answer.py::_has_independent_check` | возврат None | 165 |
| 33 | `orchestrator/answer.py::_spec_gate_answer_text` | вызов удалён | 272 |
| 34 | `orchestrator/answer.py::_spec_gate_answer_text` | сравнение наоборот | 268 |
| 37 | `orchestrator/answer.py::_spec_gate_answer_text` | вызов удалён | 257 |
| 41 | `orchestrator/artel.py::_answer_args` | вызов удалён | 2370 |
| 45 | `orchestrator/artel.py::_answer_args` | вызов удалён | 2361 |
| 49 | `orchestrator/artel.py::_cmd_reject` | вызов удалён | 2713 |
| 52 | `orchestrator/artel.py::_cmd_reject` | вызов удалён | 2724 |
| 55 | `orchestrator/auto.py::_final_stop_raises_alert` | условие наоборот | 562 |
| 56 | `orchestrator/auto.py::_final_stop_raises_alert` | константа наоборот | 565 |
| 57 | `orchestrator/auto.py::_final_stop_raises_alert` | сравнение наоборот | 564 |
| 58 | `orchestrator/auto.py::_final_stop_raises_alert` | возврат None | 566 |
| 59 | `orchestrator/auto.py::_final_stop_raises_alert` | условие наоборот | 564 |
| 60 | `orchestrator/auto.py::_final_stop_raises_alert` | константа наоборот | 566 |
| 61 | `orchestrator/auto.py::_final_stop_raises_alert` | сравнение наоборот | 564 |
| 62 | `orchestrator/auto.py::_final_stop_raises_alert` | возврат None | 563 |
| 63 | `orchestrator/auto.py::auto_stop_advice` | сравнение наоборот | 589 |
| 65 | `orchestrator/auto.py::auto_stop_advice` | константа наоборот | 592 |
| 67 | `orchestrator/auto.py::auto_stop_advice` | сравнение наоборот | 593 |
| 68 | `orchestrator/auto.py::auto_stop_advice` | условие наоборот | 604 |
| 69 | `orchestrator/auto.py::auto_stop_advice` | сравнение наоборот | 602 |
| 97 | `orchestrator/fsm.py::spec_gate_prior_block` | возврат None | 2040 |
| 102 | `orchestrator/project_profile.py::_base_files` | сравнение наоборот | 335 |
| 107 | `orchestrator/project_profile.py::_base_files` | сравнение наоборот | 340 |
| 109 | `orchestrator/project_profile.py::_base_files` | сравнение наоборот | 335 |
| 128 | `orchestrator/spec_gate_decision.py::_has_file_line` | возврат None | 102 |
| 151 | `orchestrator/spec_gate_decision.py::mandate_refusal` | возврат None | 296 |

## Выводы по остальным тестам

- `test_ac11_parser_module_has_no_templates_and_no_file_reads` — 0.0 с, исполнил 0 мутаций, поймал 0 на всех зёрнах; не судим (меньше десяти мутаций)
- `test_ac8_help_names_decision_form` — 0.3 с, исполнил 0 мутаций, поймал 0 на всех зёрнах; не судим (меньше десяти мутаций)
- `test_ac12_decision_without_value_refused` — 1.4 с, исполнил 8 мутаций, поймал 3 на всех зёрнах; не судим (меньше десяти мутаций)
- `test_ac7_non_test_mandate_refused` — 1.4 с, исполнил 90 мутаций, поймал 52 на всех зёрнах
- `test_ac2_header_section_and_numbering_refused` — 1.6 с, исполнил 43 мутаций, поймал 10 на всех зёрнах
- `test_ac9_text_reason_with_decision_header_refused` — 1.6 с, исполнил 16 мутаций, поймал 6 на всех зёрнах
- `test_ac15_decision_outside_spec_gate_refused` — 1.7 с, исполнил 8 мутаций, поймал 6 на всех зёрнах; не судим (меньше десяти мутаций)
- `test_ac3_empty_missing_or_repeated_field_refused[Утверждения о коде и поведении]` — 1.8 с, исполнил 70 мутаций, поймал 37 на всех зёрнах
- `test_ac4_field_not_in_form_refused[Зоны-values3]` — 1.8 с, исполнил 70 мутаций, поймал 38 на всех зёрнах
- `test_ac4_field_not_in_form_refused[Существующие тесты-values2]` — 2.4 с, исполнил 70 мутаций, поймал 40 на всех зёрнах
- `test_ac5_nested_fragment_angle_brackets_and_comment_pass[comment]` — 2.5 с, исполнил 87 мутаций, поймал 42 на всех зёрнах
- `test_ac7_id_mandate_prefix_before_comma_refused` — 2.5 с, исполнил 138 мутаций, поймал 73 на всех зёрнах
- `test_ac4_field_not_in_form_refused[Утверждения о коде и поведении-values0]` — 2.6 с, исполнил 67 мутаций, поймал 37 на всех зёрнах
- `test_ac7_two_mandate_lines_each_checked[one]` — 2.6 с, исполнил 133 мутаций, поймал 66 на всех зёрнах
- `test_ac6_first_decision_without_prior_returns_passes` — 2.7 с, исполнил 90 мутаций, поймал 44 на всех зёрнах
- `test_ac14_decision_with_positional_reason_refused` — 2.7 с, исполнил 8 мутаций, поймал 1 на всех зёрнах; не судим (меньше десяти мутаций)
- `test_ac3_free_order_multiline_and_mid_line_label_pass` — 2.8 с, исполнил 87 мутаций, поймал 45 на всех зёрнах
- `test_ac13_missing_or_unreadable_file_refused` — 2.8 с, исполнил 18 мутаций, поймал 5 на всех зёрнах
- `test_ac1_accepted_decision_returns_task_with_full_text` — 2.9 с, исполнил 95 мутаций, поймал 43 на всех зёрнах
- `test_ac7_two_mandate_lines_each_checked[both]` — 3.0 с, исполнил 149 мутаций, поймал 81 на всех зёрнах
- `test_ac9_text_reject_still_returns_with_warning` — 3.1 с, исполнил 16 мутаций, поймал 6 на всех зёрнах
- `test_ac8_command_refusals_print_no_list` — 3.3 с, исполнил 83 мутаций, поймал 49 на всех зёрнах
- `test_ac4_field_in_form_passes[Зоны-values2]` — 4.0 с, исполнил 83 мутаций, поймал 54 на всех зёрнах
- `test_ac6_prior_decisions_refused` — 4.3 с, исполнил 92 мутаций, поймал 57 на всех зёрнах
- `test_ac8_prior_decisions_listed[refusal]` — 4.8 с, исполнил 92 мутаций, поймал 59 на всех зёрнах
- `test_ac8_prior_decisions_listed[auto]` — 5.3 с, исполнил 108 мутаций, поймал 59 на всех зёрнах
- `test_ac11_parse_outcome_independent_of_template_file` — 5.8 с, исполнил 90 мутаций, поймал 43 на всех зёрнах

## Непойманные мутации: прогон против тестов других файлов

44 мутации, не пойманные тестами файла, прогнаны против тестов прочих файлов, исполняющих функцию (зерно s1): 33 пойманы, 11 не пойманы никем в наборе.

| № | Место | Меняет поведение |
|---|---|---|
| 128 | `orchestrator/spec_gate_decision.py:102`, возврат `None` вместо `False` | нет: вызывающий проверяет истинность |
| 97 | `orchestrator/fsm.py:2040`, возврат `None` вместо пустой строки | нет: оба вызывающих проверяют истинность |
| 31 | `orchestrator/answer.py:165`, возврат `None` вместо `False` | нет |
| 62 | `orchestrator/auto.py:563`, возврат `None` вместо `False` | нет |
| 8, 10 | `orchestrator/advance_gates/mandate.py:361`, `:373`, отказ мандата по идентификатору теста не возвращается | да — в предмете файла |
| 45 | `orchestrator/artel.py:2361`, снят отказ `answer` без id | да — в предмете файла (другой текст отказа) |
| 49 | `orchestrator/artel.py:2713`, снят отказ `reject` без id | да — в предмете файла (трассировка вместо отказа) |
| 65 | `orchestrator/auto.py:592`, подсказка при исчерпанном бюджете требует sha | да — другой модуль |
| 102, 107 | `orchestrator/project_profile.py:335`, `:340`, сравнения с `None` наоборот | да — другой модуль |
