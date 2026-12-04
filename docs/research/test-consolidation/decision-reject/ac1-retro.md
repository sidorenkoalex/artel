# AC-1 задачи 01M8VV01D603MQRM85DR0GEBW7 — исполнение задним числом

> Копия отчёта для `docs/research/test-consolidation/decision-reject/ac1-retro.md` (03.12.2026). Сырые исходы (`jobs/`, `runs/`, `work/`) и копии материалов (`mat/`) остались вне репозитория в папке проверки; ссылки на них ниже — на ту папку. Сценарии `tools/` — в приложении; `mutlib.py` и `pilotplug.py` не повторены — они в `method.md` этого каталога. Абсолютные пути машины в сценариях заменены на `<ПАПКА_ПРОВЕРКИ>`, `<РЕПОЗИТОРИЙ>` и `<PYTHON>`; иных правок нет.


Проверяющий: независимый проверяющий приёмки, 03.12.2026, 15:23–17:00 МСК.

**Вердикт: AC-1 выполнен.** Потерянных мутаций нет ни в исходной выборке паспорта, ни в свежей.

## Основания и версии

- SPEC: `refs/artifacts/01M8VV01D603MQRM85DR0GEBW7` = `57dbd96d8c23815461053a8711f891e37f2ca46d`, файл `tasks/01M8VV01D603MQRM85DR0GEBW7/SPEC.md` (копия: `mat/SPEC.md`).
- Материалы замера: `origin/main:docs/research/test-consolidation/decision-reject/{method.md,passport.md,passport.json,outcomes.tsv}` (копии: `mat/`).
- До правки: `2f4914835^1` = `1e813f7fb1b7b0ca45298c6354f75c5d0d4f5773`; после правки: `2f4914835bff5dcb37116041beb61653ec687eba`.
- `git diff --stat 2f4914835^1 2f4914835 -- orchestrator scripts` пуст: код пульта до и после правки одинаков. Задача поменяла только `docs/codebase-map.md` и три файла тестов.
- Новые тесты (14): AC-3…AC-6 лежат в `tests/test_answer_mandate.py`; AC-7…AC-14, AC-16, AC-17 — в `tests/test_spec_gate_decision.py`. Перечень — `work/new14.ids`.

## Метод

- Оснастка — по `method.md`: `mutlib.py` и `pilotplug.py` извлечены без изменений (`tools/`). Перед каждым тестом глобальный `random` засевается строкой «зерно:id теста». Зёрна — s1, s2, s3, их значения взяты из паспорта.
- Мутация «поймана тестом», если тест красен на каждом из трёх зёрен в двух прогонах из двух. Красный тест по пределу времени (120 с) не засчитывается; таких исходов не было ни одного.
- Перенос мутаций с пина a9909ccc на текущий код (`tools/transfer.py`). Сопоставление — по функции, виду мутации, тексту замены и исходному тексту места; номера строк не использовались. Тексты замен в `outcomes.tsv` обрезаны до 60 знаков, поэтому длинные замены сопоставлялись по началу; на пине каждой мутации соответствует ровно одно место. Перенесены все 170 мутаций. Смещение относительно начала функции у всех нулевое: тела функций выборки с пина не менялись. В 8 случаях текст места встречается в функции дважды; выбрано место с тем же смещением. **Несопоставимых мутаций нет.**
- Выбор тестов для прогона мутации — по своей карте исполнения «тест → функции» (`tools/covplug.py`, `sys.monitoring`). Карта записана во всех шести контрольных прогонах каждой версии и объединена по зёрнам. Сверка с паспортом: число тестов файла, исполняющих функцию, совпало у 27 из 30 функций. У `_has_file_line`, `_paths` и `_tokens` моя карта шире (33/35/35 против 29/30/30): объединение по зёрнам, где исполнение зависит от случайного входа. Карта шире, а не уже, поэтому выбор не теряет ни одного ловца. Тест, который не исполняет функцию, её мутацию поймать не может.
- Прогон: 4 рабочие копии (`w0`–`w3`, на `2f4914835`), не больше 4 pytest одновременно. Для версии «до правки» в рабочую копию на время прогона кладётся `tests/test_01m6…_decision_reject.py` из `1e813f7fb`. Каждый pytest запущен в своей группе процессов под `timeout -s KILL`. Вся тяжёлая часть, включая контроль, шла под `artel.py suite-lock --reason "AC-1 01M8VV01 задним числом" --limit 890`. Окон замка было 12: 2 для контроля, 1 для проверки окружения команды и 9 для мутаций (5 на этапе 1, 4 на этапе 2). Первое окно контроля пропало: ошибка разбора id с пробелами, pytest завершился с кодом 4 без исполнения тестов; исправлено и перезапущено. Ожидать занятый замок не пришлось ни разу. После каждого задания рабочая копия возвращалась к HEAD; проверка `git status` загрязнения не нашла ни разу.
- Первый прогон шёл на всех трёх зёрнах. Второй — только для тех пар (мутация, зерно), где в первом были красные тесты, и только для этих тестов. Всего 1398 прогонов pytest, суммарно 20 985 с процессорного времени прогонов, 1 ч 30 мин по часам.

## 1. Контроль (без мутаций)

Каждое зерно прогнано дважды для каждой версии: до правки — 44 теста файла, после правки — 27 тестов файла и 14 новых. **Все 12 прогонов зелёные**, из замера ничего не исключено (`runs/ctrl-*.meta`).

## 2. Исходная выборка паспорта

Из `outcomes.tsv` отобраны мутации, которые тесты файла ловили до правки на всех трёх зёрнах, — **126 из 170**. 44 оставшиеся до правки не ловил никто из тестов файла (`uncaught_by_file`). Частично пойманных на уровне мутации нет. Каждую из 126 до правки ловил хотя бы один из 27 остающихся тестов (сверка по `outcomes.tsv`).

| | Поймано после правки на всех зёрнах, 2/2 |
|---|---|
| строго тестами файла | **126 из 126** |
| тестами файла или 14 новыми тестами | **126 из 126** |

Потерянных нет. 14 новых тестов, помимо тестов файла, ловят ещё 55 из 126 мутаций.

<details><summary>Таблица по мутациям</summary>

| № | Функция | Вид | Строка сейчас (на пине) | Держатели до правки (outcomes.tsv) | Ловят после: файл / из 14 новых |
|---|---|---|---|---|---|
| 0 | `_backtick_spans` | возврат None | 571 (571) | 3 | 2 / 0 |
| 1 | `_names_test_id` | возврат None | 577 (577) | 3 | 2 / 0 |
| 2 | `_names_test_id` | сравнение наоборот | 577 (577) | 3 | 2 / 0 |
| 4 | `_record_test_id_refusal` | условие наоборот | 371 (371) | 3 | 2 / 1 |
| 5 | `_record_test_id_refusal` | сравнение наоборот | 364 (364) | 3 | 2 / 1 |
| 7 | `_record_test_id_refusal` | условие наоборот | 364 (364) | 3 | 2 / 1 |
| 9 | `_record_test_id_refusal` | условие наоборот | 367 (367) | 3 | 2 / 1 |
| 12 | `_test_id_refusal` | сравнение наоборот | 323 (323) | 3 | 2 / 2 |
| 13 | `_test_id_refusal` | условие наоборот | 323 (323) | 3 | 2 / 2 |
| 19 | `_weakening_scope_refusal` | условие наоборот | 210 (210) | 3 | 2 / 0 |
| 20 | `_weakening_scope_refusal` | сравнение наоборот | 210 (210) | 3 | 2 / 0 |
| 23 | `_weakening_scope_refusal` | сравнение наоборот | 202 (202) | 3 | 2 / 0 |
| 28 | `_has_independent_check` | возврат None | 164 (164) | 5 | 3 / 0 |
| 30 | `_has_independent_check` | константа наоборот | 164 (164) | 5 | 3 / 0 |
| 32 | `_spec_gate_answer_text` | условие наоборот | 254 (254) | 5 | 3 / 0 |
| 35 | `_spec_gate_answer_text` | возврат None | 276 (276) | 5 | 3 / 0 |
| 36 | `_spec_gate_answer_text` | условие наоборот | 268 (268) | 5 | 3 / 0 |
| 38 | `_spec_gate_answer_text` | сравнение наоборот | 254 (254) | 5 | 3 / 0 |
| 39 | `_answer_args` | условие наоборот | 2364 (2362) | 5 | 3 / 0 |
| 40 | `_answer_args` | сравнение наоборот | 2364 (2362) | 5 | 3 / 0 |
| 42 | `_answer_args` | возврат None | 2376 (2374) | 5 | 3 / 0 |
| 43 | `_answer_args` | условие наоборот | 2370 (2368) | 5 | 3 / 0 |
| 44 | `_answer_args` | сравнение наоборот | 2370 (2368) | 5 | 3 / 0 |
| 46 | `_answer_args` | условие наоборот | 2374 (2372) | 5 | 3 / 0 |
| 47 | `_cmd_reject` | сравнение наоборот | 2729 (2727) | 36 | 19 / 0 |
| 48 | `_cmd_reject` | условие наоборот | 2722 (2720) | 42 | 25 / 0 |
| 50 | `_cmd_reject` | сравнение наоборот | 2730 (2728) | 37 | 20 / 0 |
| 51 | `_cmd_reject` | условие наоборот | 2725 (2723) | 36 | 19 / 0 |
| 53 | `_cmd_reject` | сравнение наоборот | 2721 (2719) | 39 | 22 / 0 |
| 54 | `_cmd_reject` | условие наоборот | 2735 (2733) | 36 | 19 / 0 |
| 64 | `auto_stop_advice` | условие наоборот | 594 (593) | 1 | 1 / 0 |
| 66 | `auto_stop_advice` | возврат None | 623 (622) | 1 | 1 / 0 |
| 70 | `auto_stop_advice` | условие наоборот | 613 (612) | 1 | 1 / 0 |
| 71 | `_answer_texts` | условие наоборот | 2056 (2056) | 2 | 1 / 0 |
| 72 | `_answer_texts` | вызов удалён | 2061 (2061) | 2 | 1 / 0 |
| 73 | `_answer_texts` | возврат None | 2062 (2062) | 2 | 1 / 0 |
| 74 | `_answer_texts` | сравнение наоборот | 2059 (2059) | 2 | 1 / 0 |
| 75 | `_answer_texts` | условие наоборот | 2059 (2059) | 2 | 1 / 0 |
| 76 | `_answer_texts` | сравнение наоборот | 2051 (2051) | 2 | 1 / 0 |
| 77 | `_answer_texts` | условие наоборот | 2051 (2051) | 2 | 1 / 0 |
| 78 | `_decision_refusal` | условие наоборот | 2087 (2087) | 24 | 14 / 0 |
| 79 | `_decision_refusal` | сравнение наоборот | 2087 (2087) | 24 | 14 / 0 |
| 80 | `_decision_refusal` | возврат None | 2088 (2088) | 2 | 2 / 0 |
| 81 | `_decision_refusal` | условие наоборот | 2091 (2091) | 24 | 14 / 0 |
| 82 | `_decision_refusal` | сравнение наоборот | 2091 (2091) | 24 | 14 / 0 |
| 83 | `_decision_refusal` | возврат None | 2092 (2092) | 6 | 3 / 0 |
| 84 | `_decision_refusal` | возврат None | 2081 (2081) | 14 | 7 / 0 |
| 85 | `_read_decision_file` | вызов удалён | 2069 (2069) | 2 | 2 / 0 |
| 86 | `_read_decision_file` | возврат None | 2067 (2067) | 37 | 20 / 0 |
| 87 | `_spec_gate_reject_text` | условие наоборот | 2103 (2103) | 39 | 22 / 0 |
| 88 | `_spec_gate_reject_text` | сравнение наоборот | 2103 (2103) | 39 | 22 / 0 |
| 89 | `_spec_gate_reject_text` | возврат None | 2110 (2110) | 3 | 3 / 0 |
| 90 | `_spec_gate_reject_text` | вызов удалён | 2105 (2105) | 1 | 1 / 0 |
| 91 | `_spec_gate_reject_text` | условие наоборот | 2104 (2104) | 8 | 6 / 0 |
| 92 | `_spec_gate_reject_text` | сравнение наоборот | 2113 (2113) | 36 | 19 / 0 |
| 93 | `_spec_gate_reject_text` | возврат None | 2118 (2118) | 16 | 8 / 0 |
| 94 | `_spec_gate_reject_text` | вызов удалён | 2115 (2115) | 22 | 12 / 0 |
| 95 | `spec_gate_prior_block` | условие наоборот | 2039 (2039) | 2 | 2 / 0 |
| 96 | `spec_gate_prior_block` | возврат None | 2041 (2041) | 2 | 2 / 0 |
| 98 | `spec_gate_prior_decisions` | сравнение наоборот | 2026 (2026) | 9 | 5 / 0 |
| 99 | `spec_gate_prior_decisions` | возврат None | 2031 (2031) | 24 | 14 / 0 |
| 100 | `spec_gate_prior_decisions` | вызов удалён | 2027 (2027) | 5 | 3 / 0 |
| 101 | `spec_gate_prior_decisions` | условие наоборот | 2026 (2026) | 9 | 5 / 0 |
| 103 | `_base_files` | условие наоборот | 339 (339) | 5 | 3 / 2 |
| 104 | `_base_files` | возврат None | 344 (344) | 6 | 4 / 2 |
| 105 | `_base_files` | сравнение наоборот | 339 (339) | 5 | 3 / 2 |
| 106 | `_base_files` | условие наоборот | 331 (331) | 5 | 3 / 2 |
| 108 | `_base_files` | сравнение наоборот | 331 (331) | 5 | 3 / 2 |
| 110 | `_field_label` | условие наоборот | 144 (144) | 35 | 18 / 7 |
| 111 | `_field_label` | возврат None | 145 (145) | 35 | 18 / 7 |
| 112 | `_fields` | сравнение наоборот | 206 (206) | 35 | 18 / 7 |
| 113 | `_fields` | условие наоборот | 206 (206) | 35 | 18 / 7 |
| 114 | `_fields` | вызов удалён | 213 (213) | 3 | 3 / 0 |
| 115 | `_fields` | возврат None | 229 (229) | 24 | 14 / 4 |
| 116 | `_fields` | сравнение наоборот | 208 (208) | 35 | 18 / 7 |
| 117 | `_fields` | условие наоборот | 212 (212) | 3 | 3 / 0 |
| 118 | `_fields` | сравнение наоборот | 212 (212) | 3 | 3 / 0 |
| 119 | `_fields` | условие наоборот | 208 (208) | 35 | 18 / 7 |
| 120 | `_form_problem` | сравнение наоборот | 113 (113) | 35 | 18 / 7 |
| 121 | `_form_problem` | возврат None | 117 (117) | 1 | 1 / 0 |
| 122 | `_form_problem` | условие наоборот | 132 (132) | 35 | 18 / 7 |
| 123 | `_form_problem` | сравнение наоборот | 127 (127) | 14 | 2 / 1 |
| 124 | `_form_problem` | возврат None | 135 (135) | 1 | 1 / 0 |
| 125 | `_form_problem` | условие наоборот | 124 (124) | 35 | 18 / 7 |
| 126 | `_form_problem` | сравнение наоборот | 124 (124) | 35 | 18 / 7 |
| 127 | `_form_problem` | возврат None | 130 (130) | 1 | 1 / 0 |
| 129 | `_has_file_line` | сравнение наоборот | 99 (99) | 1 | 1 / 0 |
| 130 | `_has_file_line` | константа наоборот | 102 (102) | 1 | 1 / 0 |
| 131 | `_has_file_line` | условие наоборот | 99 (99) | 11 | 5 / 2 |
| 132 | `_has_file_line` | возврат None | 101 (101) | 10 | 4 / 2 |
| 133 | `_has_file_line` | константа наоборот | 101 (101) | 10 | 4 / 2 |
| 134 | `_paths` | сравнение наоборот | 106 (106) | 18 | 6 / 1 |
| 135 | `_paths` | возврат None | 106 (106) | 19 | 6 / 1 |
| 136 | `_subsection_number` | сравнение наоборот | 151 (151) | 35 | 18 / 7 |
| 137 | `_subsection_number` | возврат None | 152 (152) | 35 | 18 / 7 |
| 138 | `_subsection_number` | условие наоборот | 151 (151) | 35 | 18 / 7 |
| 139 | `_tokens` | возврат None | 93 (93) | 19 | 7 / 1 |
| 140 | `mandate_lines` | возврат None | 270 (270) | 6 | 3 / 2 |
| 141 | `mandate_lines` | вызов удалён | 269 (269) | 6 | 3 / 2 |
| 142 | `mandate_lines` | сравнение наоборот | 268 (268) | 23 | 13 / 2 |
| 143 | `mandate_lines` | условие наоборот | 268 (268) | 23 | 13 / 2 |
| 144 | `mandate_refusal` | сравнение наоборот | 302 (302) | 4 | 2 / 2 |
| 145 | `mandate_refusal` | возврат None | 289 (289) | 2 | 1 / 0 |
| 146 | `mandate_refusal` | условие наоборот | 295 (295) | 2 | 1 / 2 |
| 147 | `mandate_refusal` | сравнение наоборот | 287 (287) | 4 | 2 / 2 |
| 148 | `mandate_refusal` | возврат None | 304 (304) | 4 | 2 / 2 |
| 149 | `mandate_refusal` | условие наоборот | 288 (288) | 4 | 2 / 2 |
| 150 | `mandate_refusal` | сравнение наоборот | 288 (288) | 4 | 2 / 2 |
| 152 | `numbered` | возврат None | 321 (321) | 7 | 3 / 0 |
| 153 | `numbered` | условие наоборот | 315 (315) | 7 | 3 / 0 |
| 154 | `parse` | сравнение наоборот | 170 (170) | 36 | 19 / 7 |
| 155 | `parse` | вызов удалён | 181 (181) | 35 | 18 / 7 |
| 156 | `parse` | условие наоборот | 182 (182) | 35 | 18 / 7 |
| 157 | `parse` | возврат None | 196 (196) | 35 | 18 / 7 |
| 158 | `parse` | сравнение наоборот | 192 (192) | 35 | 18 / 7 |
| 159 | `parse` | вызов удалён | 179 (179) | 35 | 18 / 7 |
| 160 | `parse` | условие наоборот | 178 (178) | 36 | 19 / 7 |
| 161 | `parse` | сравнение наоборот | 178 (178) | 36 | 19 / 7 |
| 162 | `prior_refusal` | сравнение наоборот | 256 (256) | 8 | 4 / 1 |
| 163 | `prior_refusal` | условие наоборот | 246 (246) | 19 | 11 / 0 |
| 164 | `prior_refusal` | возврат None | 250 (250) | 1 | 1 / 0 |
| 165 | `prior_refusal` | сравнение наоборот | 241 (241) | 7 | 3 / 1 |
| 166 | `prior_refusal` | условие наоборот | 242 (242) | 24 | 14 / 1 |
| 167 | `prior_refusal` | возврат None | 254 (254) | 1 | 1 / 0 |
| 168 | `prior_refusal` | сравнение наоборот | 252 (252) | 8 | 4 / 1 |
| 169 | `prior_refusal` | условие наоборот | 256 (256) | 8 | 4 / 1 |
</details>

## 3. Свежая выборка

- Выборка построена `tools/fresh.py`, зерно отбора **20261203**: две новые мутации на каждую из 30 функций выборки паспорта, всего 60. Ни одна мутация не совпадает по месту с мутациями из `outcomes.tsv`.
- Где у функции остались неиспользованные места пяти видов `mutlib`, взяты они: 18 мутаций. Где мест не хватало, взяты дополнительные виды: «условие истинно», «возврат отрицания», «логика наоборот», «число +1», «строка пустая» (строки документации исключены), а в крайнем случае — «возврат True» (`_names_test_id`) и «звено цепочки удалено» (`_tokens`).
- Прогон: версия до правки — тесты файла (44); версия после правки — тесты файла (27) и 14 новых тестов. Засчитываемые держатели — тесты файла и тесты AC-7…AC-14, AC-16, AC-17 (10 из 14 новых).

| | Мутаций |
|---|---|
| поймано до правки на всех зёрнах (2/2) | **44 из 60** |
| из них после правки поймано строго тестами файла | **43 из 44** |
| из них после правки поймано тестами файла или AC-7…14, 16, 17 | **44 из 44** |

- Единственная мутация, которую после правки не ловит ни один тест файла, — **F043**: `orchestrator/spec_gate_decision.py::_has_file_line`, строка 99, вид «логика наоборот», `"/" in match["path"] or _EXTENSION_RE.search(…)` заменено на `and`.
  - До правки её ловил только удалённый тест `test_ac4_field_in_form_passes[Утверждения о коде и поведении-values0]`.
  - После правки её ловит новый тест AC-12 `test_ac12_file_line_by_extension_and_in_backquotes_counts` на всех зёрнах, 2/2.
  - По AC-1 и ANSWER-2, п. 2 это засчитывается. В строгом варианте «только тесты файла» это одна потеря.
- 16 мутаций до правки не ловил ни один тест файла, поэтому в требование они не входят: F003, F004, F006, F008, F009, F010, F011, F014, F018, F019, F020, F023, F031, F035, F049, F053. Две из них (F004 — `_record_test_id_refusal:361`; F006 — `_test_id_refusal:332`) после правки ловят новые тесты AC-3 и AC-4 в `test_answer_mandate.py`. Остальные 14 не ловит ни одна версия.

<details><summary>Таблица свежей выборки</summary>

| № | Функция | Вид | Строка | Замена | До: ловцов файла | После: файл / AC-7…14,16,17 |
|---|---|---|---|---|---|---|
| F000 | `_backtick_spans` | число +1 | 571 | `2` | 3 | 2 / 0 |
| F001 | `_backtick_spans` | возврат отрицания | 571 | `not ([m.group(1) for m in _BACKTICK_SPAN_RE.f` | 3 | 2 / 0 |
| F002 | `_names_test_id` | возврат отрицания | 577 | `not (element in _backtick_spans(cell))` | 3 | 2 / 0 |
| F003 | `_names_test_id` | возврат True | 577 | `True` | 0 | 0 / 0 |
| F004 | `_record_test_id_refusal` | возврат отрицания | 361 | `not (f"гейт неослабления по исходам мандат не` | 0 | 0 / 0 |
| F005 | `_record_test_id_refusal` | условие истинно | 371 | `True` | 3 | 2 / 0 |
| F006 | `_test_id_refusal` | сравнение наоборот | 332 | `(decision is None)` | 0 | 0 / 0 |
| F007 | `_test_id_refusal` | условие наоборот | 329 | `not (decision is not None and decision.refusa` | 3 | 2 / 0 |
| F008 | `_weakening_scope_refusal` | возврат None | 211 | `None` | 0 | 0 / 0 |
| F009 | `_weakening_scope_refusal` | условие наоборот | 214 | `not (decision.profile.in_weakening_scope(path` | 0 | 0 / 0 |
| F010 | `_has_independent_check` | условие истинно | 162 | `True` | 0 | 0 / 0 |
| F011 | `_has_independent_check` | возврат отрицания | 165 | `not (False)` | 0 | 0 / 0 |
| F012 | `_spec_gate_answer_text` | возврат отрицания | 276 | `not (_read_checked_answer_file(conn, task_id,` | 5 | 3 / 0 |
| F013 | `_spec_gate_answer_text` | условие истинно | 254 | `True` | 5 | 3 / 0 |
| F014 | `_answer_args` | вызов удалён | 2368 | `pass` | 0 | 0 / 0 |
| F015 | `_answer_args` | условие наоборот | 2367 | `not (path.startswith("--"))` | 5 | 3 / 0 |
| F016 | `_cmd_reject` | вызов удалён | 2738 | `pass` | 2 | 2 / 0 |
| F017 | `_cmd_reject` | условие наоборот | 2737 | `not (extra)` | 37 | 20 / 0 |
| F018 | `_final_stop_raises_alert` | возврат отрицания | 564 | `not (False)` | 0 | 0 / 0 |
| F019 | `_final_stop_raises_alert` | строка пустая | 565 | `""` | 0 | 0 / 0 |
| F020 | `auto_stop_advice` | сравнение наоборот | 589 | `(state not in fsm.APPROVE_NEEDS_SHA)` | 0 | 0 / 0 |
| F021 | `auto_stop_advice` | условие наоборот | 598 | `not (state == "spec_gate")` | 1 | 1 / 0 |
| F022 | `_answer_texts` | условие истинно | 2056 | `True` | 2 | 1 / 0 |
| F023 | `_answer_texts` | строка пустая | 2056 | `""` | 0 | 0 / 0 |
| F024 | `_decision_refusal` | условие истинно | 2091 | `True` | 19 | 11 / 0 |
| F025 | `_decision_refusal` | строка пустая | 2090 | `""` | 24 | 14 / 0 |
| F026 | `_read_decision_file` | строка пустая | 2067 | `""` | 36 | 19 / 0 |
| F027 | `_read_decision_file` | возврат отрицания | 2067 | `not (Path(decision_file).read_text(encoding="` | 36 | 19 / 0 |
| F028 | `_spec_gate_reject_text` | вызов удалён | 2109 | `pass` | 1 | 1 / 0 |
| F029 | `_spec_gate_reject_text` | условие истинно | 2104 | `True` | 7 | 5 / 0 |
| F030 | `spec_gate_prior_block` | возврат отрицания | 2041 | `not ("прежние решения задачи (на них ссылаетс` | 2 | 2 / 0 |
| F031 | `spec_gate_prior_block` | строка пустая | 2042 | `""` | 0 | 0 / 0 |
| F032 | `spec_gate_prior_decisions` | строка пустая | 2027 | `""` | 2 | 2 / 0 |
| F033 | `spec_gate_prior_decisions` | возврат отрицания | 2031 | `not (found)` | 36 | 19 / 0 |
| F034 | `_base_files` | сравнение наоборот | 339 | `(res is not None)` | 5 | 3 / 0 |
| F035 | `_base_files` | строка пустая | 334 | `""` | 0 | 0 / 0 |
| F036 | `_field_label` | возврат отрицания | 145 | `not (field, stripped[len(field) + 1:])` | 35 | 18 / 7 |
| F037 | `_field_label` | условие истинно | 144 | `True` | 35 | 18 / 7 |
| F038 | `_fields` | условие наоборот | 219 | `not (not value)` | 35 | 18 / 7 |
| F039 | `_fields` | сравнение наоборот | 221 | `(STUBS[field] not in value)` | 35 | 18 / 7 |
| F040 | `_form_problem` | сравнение наоборот | 125 | `(value.strip() != NONE_VALUE)` | 10 | 7 / 5 |
| F041 | `_form_problem` | условие наоборот | 125 | `not (value.strip() == NONE_VALUE or MANDATE i` | 14 | 9 / 5 |
| F042 | `_has_file_line` | строка пустая | 99 | `""` | 1 | 1 / 0 |
| F043 | `_has_file_line` | логика наоборот | 99 | `('/' in match['path'] and _EXTENSION_RE.searc` | 1 | 0 / 1 |
| F044 | `_paths` | строка пустая | 106 | `""` | 1 | 1 / 0 |
| F045 | `_paths` | возврат отрицания | 106 | `not ([token for token in _tokens(value) if "/` | 20 | 7 / 1 |
| F046 | `_subsection_number` | возврат отрицания | 152 | `not (stripped[len(SUBSECTION):].strip())` | 36 | 19 / 7 |
| F047 | `_subsection_number` | логика наоборот | 151 | `(stripped == SUBSECTION and stripped.startswi` | 35 | 18 / 7 |
| F048 | `_tokens` | возврат отрицания | 93 | `not ([token.lstrip(_LEAD).rstrip(_TRAIL) for ` | 20 | 7 / 1 |
| F049 | `_tokens` | звено цепочки удалено | 93 | `token.lstrip(_LEAD)` | 0 | 0 / 0 |
| F050 | `mandate_lines` | число +1 | 268 | `2` | 17 | 10 / 0 |
| F051 | `mandate_lines` | возврат отрицания | 270 | `not (lines)` | 23 | 13 / 2 |
| F052 | `mandate_refusal` | условие наоборот | 282 | `not (not lines)` | 6 | 3 / 2 |
| F053 | `mandate_refusal` | возврат None | 292 | `None` | 0 | 0 / 0 |
| F054 | `numbered` | возврат отрицания | 321 | `not ([(str(d["number"]), d["fields"][FIELD_TE` | 8 | 4 / 0 |
| F055 | `numbered` | условие истинно | 315 | `True` | 7 | 3 / 0 |
| F056 | `parse` | условие наоборот | 180 | `not (blocks)` | 36 | 19 / 7 |
| F057 | `parse` | сравнение наоборот | 192 | `(number == str(i))` | 35 | 18 / 7 |
| F058 | `prior_refusal` | возврат None | 243 | `None` | 2 | 2 / 0 |
| F059 | `prior_refusal` | условие наоборот | 249 | `not (FIRST_DECISION in value)` | 8 | 4 / 1 |
</details>

## Итог

| Выборка | Поймано до правки (все зёрна) | Поймано после: строго файлом | Поймано после: с засчитываемыми новыми тестами | Потеряно |
|---|---|---|---|---|
| Исходная (паспорт) | 126 | 126 | 126 (засчитаны все 14 новых) | 0 |
| Свежая (зерно 20261203) | 44 | 43 | 44 (AC-7…14, 16, 17) | 0; в строгом варианте 1 (F043, держит AC-12) |

Несопоставимых мутаций нет. Тестов, красных в контроле, нет. Срабатываний предела времени нет.

**AC-1 выполнен.** Возвращать удалённые тесты не требуется.

## Файлы

- `tools/` — сценарии: `mutlib.py`, `pilotplug.py` (из `method.md`), `covplug.py`, `transfer.py`, `fresh.py`, `make_jobs.py`, `runner.py`, `common.py`, `analyze.py`, `locked.sh`, `loop.sh`.
- `jobs/` — задания (контроль, этапы 1 и 2).
- `runs/` — сырые исходы: `<задание>.tsv` (записи плагина), `.meta` (код выхода, время, итоговая строка pytest), `.ids`, карты `ctrl-*.cov.json`.
- `work/` — `transfer.json` (перенос мутаций), `orig_sample.json`, `fresh.json`, `summary.json` (сводка по каждой мутации с перечнями ловцов), журналы раундов `loop1.log`, `loop2.log`.

## Приложение: сценарии проверки

### `common.py`

```python
import collections, glob, json, os
D = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TF = "tests/test_01m6kb0sjhda4d4gnem7pgz40p_decision_reject.py"
def rd(p): return [l for l in open(os.path.join(D, p)).read().splitlines() if l.strip()]
FB, FA, N14 = rd("work/file_before.ids"), rd("work/file_after.ids"), rd("work/new14.ids")
FRESH_EXTRA = [t for t in N14 if any(f"::test_ac{n}_" in t for n in (7, 8, 9, 10, 11, 12, 13, 14, 16, 17))]
SEEDS = ("s1", "s2", "s3")
def read_tsv(jid):
    """тест → (красен, предел времени) по записям плагина; None — записей нет."""
    p = os.path.join(D, "runs", jid + ".tsv"); out = {}
    if not os.path.exists(p): return None
    for line in open(p):
        q = line.rstrip("\n").split("\t")
        if len(q) < 4: continue
        red, to = out.get(q[0], (False, False))
        out[q[0]] = (red or q[2] in ("failed", "error"), to or q[3] == "1")
    return out
def done(jid): return os.path.exists(os.path.join(D, "runs", jid + ".meta"))
def covmap():
    m = collections.defaultdict(set)
    for p in glob.glob(os.path.join(D, "runs", "ctrl-*.cov.json")):
        for t, fl in json.load(open(p)).items():
            for f, q in fl: m[t].add((f, q))
    return m
def ctrl_red():
    red = set(); runs = 0; seen = collections.defaultdict(int)
    for ver, ids in (("before", FB), ("after", FA + N14)):
        for s in SEEDS:
            for rep in (1, 2):
                r = read_tsv(f"ctrl-{ver}-{s}-r{rep}"); runs += 1
                for t in ids:
                    if r is None or t not in r or r[t][0]: red.add((ver, t))
    return red
```

### `covplug.py`

```python
"""Карта исполнения «тест → функции orchestrator/» в процессе pytest (sys.monitoring PY_START)."""
import json, os, sys
import pytest
_OUT = os.environ.get("COV_OUT"); _ROOT = None; _cur = None; _map = {}
M = sys.monitoring; TOOL = 4
def _start(code, offset):
    if _cur is not None:
        f = code.co_filename
        if _ROOT and f.startswith(_ROOT):
            _map[_cur].add((f[len(_ROOT):], code.co_qualname))
    return M.DISABLE
def pytest_configure(config):
    global _ROOT
    if not _OUT: return
    _ROOT = str(config.rootpath) + os.sep
    M.use_tool_id(TOOL, "covplug"); M.register_callback(TOOL, M.events.PY_START, _start); M.set_events(TOOL, M.events.PY_START)
@pytest.hookimpl(tryfirst=True)
def pytest_runtest_setup(item):
    global _cur
    if not _OUT: return
    _cur = item.nodeid; _map.setdefault(_cur, set()); M.restart_events()
def pytest_unconfigure(config):
    if not _OUT: return
    M.set_events(TOOL, 0)
    json.dump({k: sorted(v) for k, v in _map.items()}, open(_OUT, "w"), ensure_ascii=False)
```

### `transfer.py`

```python
"""Перенос мутаций outcomes.tsv с пина a9909ccc на код 2f4914835^1 по (функция, вид, замена, текст места)."""
import ast, collections, json, os, subprocess, sys
sys.path.insert(0, os.path.dirname(__file__)); import mutlib
D = sys.argv[1]; CLONE = sys.argv[2]; PIN = "a9909ccc"; BASE = sys.argv[3]
def src(rev, path): return subprocess.run(["git", "-C", CLONE, "show", f"{rev}:{path}"], capture_output=True, check=True).stdout
def table(raw):
    tree = ast.parse(raw); t = {}
    def walk(node, prefix):
        for ch in ast.iter_child_nodes(node):
            if isinstance(ch, (ast.FunctionDef, ast.AsyncFunctionDef)):
                t[prefix + ch.name] = ch; walk(ch, prefix + ch.name + ".<locals>.")
            elif isinstance(ch, ast.ClassDef): walk(ch, prefix + ch.name + ".")
            else: walk(ch, prefix)
    walk(tree, ""); return t
def sites(raw, fn):
    out = []
    for kind, lst in mutlib.mutations(raw, fn).items():
        for sp, text in lst:
            try: compile(mutlib.apply(raw, sp, text), "x", "exec")
            except SyntaxError: continue
            n = type("N", (), dict(lineno=sp[0], col_offset=sp[1], end_lineno=sp[2], end_col_offset=sp[3]))
            out.append(dict(kind=kind, span=sp, text=text, seg=mutlib.seg(raw, n), rel=sp[0] - fn.lineno))
    return out
muts = collections.OrderedDict(); red = collections.defaultdict(dict); nexec = {}
for line in open(os.path.join(D, "mat/outcomes.tsv")):
    if line.startswith("#"): continue
    p = line.rstrip("\n").split("\t")
    if p[0] != "файл": continue
    i = int(p[1]); muts[i] = dict(id=i, file=p[2], qual=p[3], kind=p[4], line=int(p[5]), text=eval(p[6]))
    red[i][p[7]] = set() if p[9] == "—" else set(p[9].split(",")); nexec[i] = int(p[8])
cache = {}
def get(rev, path):
    if (rev, path) not in cache:
        raw = src(rev, path); cache[(rev, path)] = (raw, table(raw))
    return cache[(rev, path)]
res = []
for i, m in muts.items():
    raw, t = get(PIN, m["file"]); fn = t[m["qual"]]
    cand = [s for s in sites(raw, fn) if s["kind"] == m["kind"] and s["span"][0] == m["line"] and (s["text"] == m["text"] or (len(m["text"]) >= 60 and s["text"].startswith(m["text"])))]
    r = dict(m, red={k: sorted(v) for k, v in red[i].items()}, nexec=nexec[i])
    if len(cand) != 1:
        r["status"] = f"неоднозначно на пине ({len(cand)})"; res.append(r); continue
    c = cand[0]; r["pin_span"] = c["span"]; r["seg"] = c["seg"]; r["rel"] = c["rel"]
    raw2, t2 = get(BASE, m["file"]); fn2 = t2.get(m["qual"])
    if fn2 is None: r["status"] = "функции нет"; res.append(r); continue
    r["text"] = c["text"]
    c2 = [s for s in sites(raw2, fn2) if s["kind"] == m["kind"] and s["text"] == c["text"] and s["seg"] == c["seg"]]
    if not c2: r["status"] = "места нет"; res.append(r); continue
    c2.sort(key=lambda s: abs(s["rel"] - c["rel"]))
    r["span"] = c2[0]["span"]; r["status"] = "ok" if len(c2) == 1 or abs(c2[0]["rel"] - c["rel"]) < abs(c2[1]["rel"] - c["rel"]) else "ok-неоднозначно"
    r["n_cand"] = len(c2); r["rel_shift"] = c2[0]["rel"] - c["rel"]; r["line_now"] = c2[0]["span"][0]
    res.append(r)
json.dump(res, open(os.path.join(D, "work/transfer.json"), "w"), ensure_ascii=False, indent=1)
print(collections.Counter(r["status"] for r in res))
for r in res:
    if r["status"] != "ok": print(r["id"], r["qual"], r["kind"], r["line"], r["status"], r.get("n_cand"), r.get("seg"))
```

### `fresh.py`

```python
"""Свежая выборка: не меньше двух новых мутаций на каждую функцию выборки паспорта (мест нет в outcomes.tsv).
Сначала те же виды mutlib на других местах (по одному месту каждого вида), при нехватке — дополнительные виды."""
import ast, collections, json, os, random, subprocess, sys
sys.path.insert(0, os.path.dirname(__file__)); import mutlib
D = sys.argv[1]; WT = sys.argv[2]; SEED = int(sys.argv[3]); PER = int(sys.argv[4])
rnd = random.Random(SEED)
tr = json.load(open(os.path.join(D, "work/transfer.json"))); funcs = json.load(open(os.path.join(D, "mat/passport.json")))["functions"]
used = {(r["file"], tuple(r["span"])) for r in tr}
def nodespan(n): return [n.lineno, n.col_offset, n.end_lineno, n.end_col_offset]
def extra(raw, fn):
    out = collections.defaultdict(list); fstr = []
    nodes = list(mutlib.own_nodes(fn))
    for n in nodes:
        if isinstance(n, ast.JoinedStr): fstr.append(nodespan(n))
    if fn.body and isinstance(fn.body[0], ast.Expr) and isinstance(fn.body[0].value, ast.Constant) and isinstance(fn.body[0].value.value, str):
        fstr.append(nodespan(fn.body[0].value))  # строка документации — не место мутации
    def inside(sp): return any((a[0], a[1]) <= (sp[0], sp[1]) and (sp[2], sp[3]) <= (a[2], a[3]) for a in fstr)
    for n in nodes:
        if isinstance(n, ast.If): out["условие истинно"].append((nodespan(n.test), "True"))
        elif isinstance(n, ast.Return) and n.value is not None and not (isinstance(n.value, ast.Constant) and n.value.value is None):
            out["возврат отрицания"].append((nodespan(n.value), "not (" + mutlib.seg(raw, n.value) + ")"))
            out["возврат True"].append((nodespan(n.value), "True"))
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and isinstance(n.func.value, ast.Call) and isinstance(n.func.value.func, ast.Attribute):
            out["звено цепочки удалено"].append((nodespan(n), mutlib.seg(raw, n.func.value)))
        if isinstance(n, ast.If): pass
        elif isinstance(n, ast.BoolOp):
            sw = ast.BoolOp(ast.Or() if isinstance(n.op, ast.And) else ast.And(), n.values)
            out["логика наоборот"].append((nodespan(n), "(" + ast.unparse(sw) + ")"))
        elif isinstance(n, ast.Constant) and type(n.value) is int and not inside(nodespan(n)):
            out["число +1"].append((nodespan(n), str(n.value + 1)))
        elif isinstance(n, ast.Constant) and type(n.value) is str and n.value and not inside(nodespan(n)):
            out["строка пустая"].append((nodespan(n), '""'))
    return out
def ok(raw, path, sp, text):
    try: compile(mutlib.apply(raw, sp, text), path, "exec"); return True
    except SyntaxError: return False
def seg_of(raw, sp):
    n = type("N", (), dict(lineno=sp[0], col_offset=sp[1], end_lineno=sp[2], end_col_offset=sp[3])); return mutlib.seg(raw, n)
mutlib.REPO = WT; res = []; report = []
for f in funcs:
    raw, table = mutlib.tree_of(f["file"]); fn = table[f["qual"]]
    std = [(k, sp, t) for k, lst in mutlib.mutations(raw, fn).items() for sp, t in lst if (f["file"], tuple(sp)) not in used and ok(raw, f["file"], sp, t)]
    ext = [(k, sp, t) for k, lst in extra(raw, fn).items() for sp, t in lst if ok(raw, f["file"], sp, t)]
    def order(sites):
        rnd.shuffle(sites); by = collections.OrderedDict()
        for g in sites: by.setdefault(g[0], []).append(g)
        o = []
        while any(by.values()):
            for k in list(by):
                if by[k]: o.append(by[k].pop())
        return o
    picked = order(std)[:PER]
    LAST = ("возврат True", "звено цепочки удалено")
    if len(picked) < PER: picked += order([e for e in ext if e[0] not in LAST])[:PER - len(picked)]
    if len(picked) < PER: picked += order([e for e in ext if e[0] in LAST])[:PER - len(picked)]
    report.append((f["qual"], len(std), len(ext), len(picked)))
    for k, sp, t in picked:
        res.append(dict(fid=f"F{len(res):03d}", file=f["file"], qual=f["qual"], kind=k, span=sp, text=t, seg=seg_of(raw, sp), std=k in ("условие наоборот", "сравнение наоборот", "возврат None", "вызов удалён", "константа наоборот")))
json.dump(res, open(os.path.join(D, "work/fresh.json"), "w"), ensure_ascii=False, indent=1)
for r in report: print(*r, sep="\t")
print("свежих мутаций", len(res), collections.Counter(r["kind"] for r in res))
```

### `make_jobs.py`

```python
"""Задания этапа: orig1, orig2, fresh1, fresh2 (sys.argv[1])."""
import json, os, sys
sys.path.insert(0, os.path.dirname(__file__)); from common import *
stage = sys.argv[1]; cov = covmap(); cred = ctrl_red()
SEC_FILE, SEC_UNIT = 3.0, 0.3
def tests_for(ver, file, qual, pool):
    return [t for t in pool if (file, qual) in cov.get(t, ()) and (ver, t) not in cred]
def cost(ids): return round(sum(SEC_FILE if t.startswith(TF) else SEC_UNIT for t in ids) + 8, 1)
jobs = []
if stage in ("orig1", "orig2"):
    tr = {r["id"]: r for r in json.load(open(os.path.join(D, "work/transfer.json")))}
    sel = json.load(open(os.path.join(D, "work/orig_sample.json")))
    items = [(f"o{i}", "after", tr[i]) for i in sel]
else:
    fr = json.load(open(os.path.join(D, "work/fresh.json")))
    items = [(r["fid"], v, r) for r in fr for v in ("before", "after")]
for key, ver, m in items:
    pool = FB if ver == "before" else FA + N14
    ids = tests_for(ver, m["file"], m["qual"], pool)
    for s in SEEDS:
        j1 = f"{key}-{ver}-{s}-r1"
        if stage.endswith("1"):
            if ids: jobs.append(dict(id=j1, ver=ver, mut=dict(file=m["file"], span=m["span"], text=m["text"]), ids=ids, seed=s, rep=1, cost=cost(ids)))
        else:
            r = read_tsv(j1)
            if r is None: continue
            red = [t for t in ids if t in r and r[t][0] and not r[t][1]]
            if red: jobs.append(dict(id=f"{key}-{ver}-{s}-r2", ver=ver, mut=dict(file=m["file"], span=m["span"], text=m["text"]), ids=red, seed=s, rep=2, cost=cost(red)))
json.dump(jobs, open(os.path.join(D, "jobs", stage + ".json"), "w"), ensure_ascii=False)
print(stage, "заданий", len(jobs), "оценка, с:", round(sum(j["cost"] for j in jobs)))
```

### `runner.py`

```python
"""Исполнитель заданий: NW рабочих копий (на 2f4914835); у задания версия файла тестов (before/after), мутация или её нет,
перечень тестов, зерно, номер повтора. До срока DEADLINE берёт новые задания; готовые (есть meta) пропускает."""
import json, os, signal, subprocess, sys, threading, time
JOBS, D, NW, DEADLINE = sys.argv[1], sys.argv[2], int(sys.argv[3]), float(sys.argv[4])
PY = "<PYTHON>"; TOOLS = os.path.join(D, "tools")
TF = "tests/test_01m6kb0sjhda4d4gnem7pgz40p_decision_reject.py"
OUT = os.path.join(D, "runs"); os.makedirs(OUT, exist_ok=True)
jobs = json.load(open(JOBS)); lock = threading.Lock(); queue = [j for j in jobs if not os.path.exists(os.path.join(OUT, j["id"] + ".meta"))]
queue.sort(key=lambda j: -j.get("cost", 1))
VER_REV = {"before": "1e813f7fb1b7b0ca45298c6354f75c5d0d4f5773", "after": "2f4914835bff5dcb37116041beb61653ec687eba"}
def show(wt, rev, path): return subprocess.run(["git", "-C", wt, "show", f"{rev}:{path}"], capture_output=True, check=True).stdout
def apply(raw, sp, text):
    lines = raw.split(b"\n"); l0, c0, l1, c1 = sp
    lines[l0-1:l1] = [lines[l0-1][:c0] + text.encode() + lines[l1-1][c1:]]
    return b"\n".join(lines)
def put(path, data, stamp):
    open(path, "wb").write(data); os.utime(path, (stamp, stamp))
counter = [0]
def work(k):
    wt = os.path.join(D, f"w{k}")
    while True:
        with lock:
            if not queue or time.time() + max(150, 2.5 * queue[0].get("cost", 60)) > DEADLINE: return
            j = queue.pop(0); counter[0] += 1; n = counter[0]
        touched = []
        try:
            stamp = 1_900_000_000 + n * 10
            if j["ver"] == "before":
                put(os.path.join(wt, TF), show(wt, VER_REV["before"], TF), stamp); touched.append(TF)
            m = j.get("mut")
            if m:
                orig = show(wt, "HEAD", m["file"]); new = apply(orig, m["span"], m["text"])
                compile(new, m["file"], "exec"); put(os.path.join(wt, m["file"]), new, stamp); touched.append(m["file"])
            ids = os.path.join(OUT, j["id"] + ".ids"); open(ids, "w").write("\n".join(j["ids"]))
            res = os.path.join(OUT, j["id"] + ".tsv")
            if os.path.exists(res): os.remove(res)
            files = sorted({t.split("::")[0] for t in j["ids"]})
            env = dict(os.environ, PYTHONPATH=TOOLS, PYTHONDONTWRITEBYTECODE="1", PILOT_IDS=ids, PILOT_OUT=res, PILOT_SEED=j["seed"])
            env.pop("ARTEL_SESSION_ID", None)
            if j.get("cov"): env["COV_OUT"] = os.path.join(OUT, j["id"] + ".cov.json")
            limit = int(max(300, 3 * j.get("cost", 60) + 200))
            cmd = ["timeout", "-s", "KILL", str(limit + 30), PY, "-m", "pytest", *files, "-p", "no:xdist", "-p", "no:cacheprovider",
                   "-p", "pilotplug", *(["-p", "covplug"] if j.get("cov") else []), "-q", "-p", "timeout", "-o", "timeout=120"]
            t0 = time.time(); timed = 0
            proc = subprocess.Popen(cmd, cwd=wt, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, start_new_session=True)
            try: tail = proc.communicate(timeout=limit)[0][-600:]
            except subprocess.TimeoutExpired:
                timed = 1; os.killpg(proc.pid, signal.SIGKILL); tail = proc.communicate()[0][-600:]
            last = tail.decode(errors="replace").strip().splitlines()[-1] if tail.strip() else ""
            open(os.path.join(OUT, j["id"] + ".meta"), "w").write(f"{j['id']}\tw{k}\t{proc.returncode}\t{timed}\t{time.time()-t0:.1f}\t{last}\n")
        except Exception as e:
            open(os.path.join(OUT, j["id"] + ".err"), "w").write(repr(e))
        finally:
            for p in touched:
                put(os.path.join(wt, p), show(wt, "HEAD", p), 1_800_000_000 + n * 10)
            st = subprocess.run(["git", "-C", wt, "status", "--porcelain"], capture_output=True, text=True).stdout.strip()
            if st: open(os.path.join(OUT, f"DIRTY-w{k}.txt"), "a").write(f"{j['id']}\n{st}\n")
ths = [threading.Thread(target=work, args=(k,)) for k in range(NW)]
[t.start() for t in ths]; [t.join() for t in ths]
left = sum(1 for j in jobs if not os.path.exists(os.path.join(OUT, j["id"] + ".meta")))
print(f"готово; осталось заданий {left}")
```

### `analyze.py`

```python
"""Сводка исходов: исходная выборка (after) и свежая (before/after)."""
import json, os, re, sys
sys.path.insert(0, os.path.dirname(__file__)); from common import *
short = lambda t: t.split("::")[-1]
def catchers(key, ver, ids):
    """(пойманы на всех зёрнах 2/2, красные хоть раз, пределы времени, недоисполнено)"""
    per = {}; to = set(); miss = False; anyred = set()
    for s in SEEDS:
        r1 = read_tsv(f"{key}-{ver}-{s}-r1")
        if r1 is None: miss = True; continue
        r2 = read_tsv(f"{key}-{ver}-{s}-r2") or {}
        ok = set()
        for t in ids:
            a = r1.get(t); b = r2.get(t)
            if a and a[1] or b and b[1]: to.add(t)
            if a and a[0]: anyred.add(t)
            if a and a[0] and not a[1] and b and b[0] and not b[1]: ok.add(t)
        per[s] = ok
    allc = set.intersection(*per.values()) if len(per) == 3 else set()
    return allc, anyred, to, miss
jobs = {j["id"]: j for p in ("stage1",) for j in json.load(open(os.path.join(D, "jobs", p + ".json")))}
def ids_of(key, ver):
    j = jobs.get(f"{key}-{ver}-s1-r1"); return j["ids"] if j else []
names = {}
for l in open(os.path.join(D, "mat/outcomes.tsv")):
    m = re.match(r"# (t\d\d)\t(\S.*?)\t", l)
    if m: names[m.group(1)] = m.group(2)
red_ = set(json.load(open(os.path.join(D, "mat/passport.json")))["redundant"])
tr = {r["id"]: r for r in json.load(open(os.path.join(D, "work/transfer.json")))}
sel = json.load(open(os.path.join(D, "work/orig_sample.json")))
out = {"orig": [], "fresh": []}
for i in sel:
    r = tr[i]; c, anyred, to, miss = catchers(f"o{i}", "after", ids_of(f"o{i}", "after"))
    before = sorted(set.intersection(*[set(r["red"][s]) for s in SEEDS]))
    out["orig"].append(dict(id=i, qual=r["qual"], kind=r["kind"], line_pin=r["line"], line_now=r["line_now"], seg=r["seg"],
        before_catchers=[names[t] for t in before], before_removed_only=all(names[t] in red_ for t in before),
        strict=sorted(short(t) for t in c if t.startswith(TF)), new=sorted(short(t) for t in c if t in N14),
        anyred=len(anyred), timeouts=sorted(short(t) for t in to), incomplete=miss))
for r in json.load(open(os.path.join(D, "work/fresh.json"))):
    cb, arb, tob, mb = catchers(r["fid"], "before", ids_of(r["fid"], "before"))
    ca, ara, toa, ma = catchers(r["fid"], "after", ids_of(r["fid"], "after"))
    out["fresh"].append(dict(fid=r["fid"], qual=r["qual"], kind=r["kind"], line=r["span"][0], seg=r["seg"], text=r["text"],
        before_catchers=sorted(short(t) for t in cb), before_anyred=len(arb), before_timeouts=sorted(short(t) for t in tob),
        strict=sorted(short(t) for t in ca if t.startswith(TF)), extra=sorted(short(t) for t in ca if t in FRESH_EXTRA),
        new14=sorted(short(t) for t in ca if t in N14), after_anyred=len(ara), after_timeouts=sorted(short(t) for t in toa),
        n_before=len(ids_of(r["fid"], "before")), n_after=len(ids_of(r["fid"], "after")), incomplete=mb or ma))
json.dump(out, open(os.path.join(D, "work/summary.json"), "w"), ensure_ascii=False, indent=1)
o = out["orig"]; f = out["fresh"]
print("исходная выборка", len(o), "| поймано строго файлом", sum(1 for x in o if x["strict"]), "| файлом или 14 новыми", sum(1 for x in o if x["strict"] or x["new"]),
      "| недоисполнено", sum(1 for x in o if x["incomplete"]))
for x in o:
    if not x["strict"]: print("  не поймана файлом:", x["id"], x["qual"], x["kind"], x["line_now"], repr(x["seg"][:60]), "новые:", x["new"], "до:", x["before_catchers"], "красных хоть раз:", x["anyred"], "пределы:", x["timeouts"])
req = [x for x in f if x["before_catchers"]]
print("свежая", len(f), "| поймано до правки на всех зёрнах", len(req), "| после строго файлом", sum(1 for x in req if x["strict"]),
      "| файлом или AC-7…14,16,17", sum(1 for x in req if x["strict"] or x["extra"]), "| недоисполнено", sum(1 for x in f if x["incomplete"]))
for x in req:
    if not (x["strict"] or x["extra"]): print("  ПОТЕРЯНА:", x)
    elif not x["strict"]: print("  держит только новый тест:", x["fid"], x["qual"], x["kind"], x["line"], x["extra"])
for x in f:
    if not x["before_catchers"]: print("  до правки не поймана:", x["fid"], x["qual"], x["kind"], x["line"], "красных хоть раз до/после:", x["before_anyred"], x["after_anyred"], "после поймана:", x["strict"] + x["new14"])
```

### `locked.sh`

```bash
#!/bin/bash
# Запуск исполнителя под замком полных прогонов машины: $1 — файл заданий, $2 — число рабочих.
D=<ПАПКА_ПРОВЕРКИ>
cd <РЕПОЗИТОРИЙ> || exit 9
DL=$(( $(date +%s) + 850 ))
env -u ARTEL_SESSION_ID .artel/venv/bin/python orchestrator/artel.py suite-lock --reason "AC-1 01M8VV01 задним числом" --limit 890 -- /usr/bin/python3 -I $D/tools/runner.py "$1" $D "$2" $DL
echo "suite-lock rc=$?"
```

### `loop.sh`

```bash
#!/bin/bash
# Повторяет запуск под замком, пока не исполнены все задания $1; занятый замок — ожидание 60 с.
D=<ПАПКА_ПРОВЕРКИ>
for i in $(seq 1 40); do
  left=$(/usr/bin/python3 -I -c "import json,os,sys; j=json.load(open(sys.argv[1])); print(sum(1 for x in j if not os.path.exists(os.path.join(sys.argv[2],'runs',x['id']+'.meta'))))" "$1" $D)
  echo "$(date +%T) раунд $i: осталось $left"
  [ "$left" = 0 ] && break
  out=$($D/tools/locked.sh "$1" "$2" 2>&1); echo "$out" | tail -3
  echo "$out" | grep -q 'замок полных прогонов машины держит' && sleep 60
done
```
