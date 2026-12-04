---
task: 01M8ZD55CB9BZM4797HJSVXF0J
type: spec_audit
author_role: spec_auditor
status: ready
verdict: concerns
signals: б) мандат в ANSWER: Ослабление тестов разрешено: tests/test_01m6xhjh6ej8d0br5prngzay8c_size_gate_paths.py, tests/test_01m6xhjh6ej8d0br5prngzay8c_size_rules.py, tests/test_01m8q2fwd0gregwqvfg44az8nn_size_rules.py, tests/test_size_marks_sources.py, tests/test_01m6y2p1jdcffc88nr1jcrwwh9_shared_state_rules.py::test_ac6_long_lived_file_with_inner_acceptance_tests_segment_keeps_size, tests/test_01m6y2p1jdcffc88nr1jcrwwh9_shared_state_rules.py::test_ac7_each_named_mutation_flips_a_pair, tests/test_01m6y2p1jdcffc88nr1jcrwwh9_shared_state_rules.py::test_ac6_plank_file_has_no_size_line_but_keeps_move_refusal; в) пути-признаки (тесты): tests/, tests/fixtures.py, tests/test_01m6xhjh6ej8d0br5prngzay8c_size_gate_paths.py, tests/test_01m6xhjh6ej8d0br5prngzay8c_size_rules.py, tests/test_01m6y2p1jdcffc88nr1jcrwwh9_shared_state_rules.py, tests/test_01m8q2fwd0gregwqvfg44az8nn_size_rules.py, tests/test_other.py, tests/test_probe.py, tests/test_size_marks_sources.py, tests/test_targets.py, tests/test_test_lint.py; в) пути-признаки (гейты): orchestrator/advance_gates/tests_writing.py; г) budget_usd 70 ≥ 45; д) ТЗ ссылается на ADR: ADR-0032, ADR-0033.
spec_sha: 37133f0dae3d40749c9c04982e3f82b44fc21ac9
schema_version: 5
---

# SPEC-AUDIT: снять проверку метки размера

Третий аудит, после второго решения Оператора на гейте SPEC (решения 1–3).
Глубина — полный разбор. Код сверен по рабочему каталогу: HEAD d5052404c5,
та же база, что в ТЗ. sha SPEC сверен: `git hash-object` = 37133f0d….
В каталоге документов теперь есть ANSWER-1.md со строкой мандата,
матрицей и строкой независимой проверки.

## ТЗ и SPEC

Требования 1–8 ТЗ перенесены в SPEC по существу, без изменений с прошлого
аудита. Соответствие номеров названо в «Материалах»: AC-5/AC-6 ТЗ →
AC-4/AC-5 SPEC, AC-4 ТЗ → «Не входит», AC-6 SPEC — новый разовый критерий
по решению №1.3.

Как отражены решения гейта №2:
- Решение 1 — AC-2 переписан дословно по решению: `inspect.getsource(
  amend._rule_plank_errors)` без `size_marks`/`sandbox_sources`;
  `inspect.signature` без `sandbox_sources` у шести функций; утверждения
  «нет `size_marks`» сняты; `hasattr(amend, "_sandbox_sources")` ложно.
- Решение 2 — SPEC не меняется, отражено в «Материалах» (ревью сверяет
  фиксированный вход).
- Решение 3 — вводный абзац «Критериев приёмки»: «без настоящего git и
  процессов; AC-1 берёт фикстуру `tmp_root` (`tests/fixtures.py:65`)».

ANSWER-1: мандат охватывает ровно перечень требования 6 SPEC; раздел «Что
не разрешено» совпадает с требованием 6 б–г SPEC. Требований сверх ТЗ,
решений и ANSWER в SPEC нет.

## Факты против кода

Факты прежней редакции (test_lint.py:407–706 с пользователями :822, :850,
:864, :892, :1146, :1147; guard.py:4432–4549, :4632–4634, :1417–1419;
project_profile.py:26, :72–75, :145, :252–275, :532; targets.py:79, :98,
:103, :136, :556, :991–992, :1289–1293, :1336–1339, :2016–2018;
tests_writing.py:526–530, :643, :747–761; amend.py, preflight.py по
требованию 5; guard.py:5470; plank_helper.py:109) не менялись, база та же,
подтверждены вторым аудитом.

Новые утверждения этой редакции — проверены опытом на базе
(`inspect` по загруженным модулям рабочей копии, без git):
- `amend._rule_plank_errors` — сигнатура `(task_id, files, rule, profile)`
  (`orchestrator/amend.py:296–297`); `getsource` содержит `size_marks` и
  `sandbox_sources` (аргументы вызова guard, :311–315). Подтверждено:
  утверждение AC-2 на базе ложно.
- Параметр `sandbox_sources` есть у всех шести названных функций
  (`_labelled_long_lived_errors`, `_long_lived_errors`,
  `_check_code_head_long_lived`, `_refuse_code_head_static`,
  `preflight._groups`, `preflight._long_lived`), параметра `size_marks` нет
  ни у одной. Подтверждено.
- `hasattr(amend, "_sandbox_sources")` на базе истинно. Подтверждено.

Ссылки матрицы ANSWER-1 (строка `test_ac6_rule_path_locked_without_mark_not_refused`):
`orchestrator/amend.py:360` — `lint_base=lint_base` в вызове guard;
:1554, :1888 — передача `lint_base` в `_labelled_long_lived_errors`;
:292 — `_by_rule`; `orchestrator/project_profile.py:713–714` —
`is_artel` → `guard.DEFAULT_PLANK_RULE`; `scripts/guard.py:4486–4490` —
линт и стиль с `lint_base` только при `network_addresses`. Все
подтверждены.

Ложных утверждений в SPEC и решениях гейта №2 не найдено.

## Проверяемость критериев

Все тесты критериев разбирают строки в памяти, зовут `targets.check` во
временной песочнице путей или читают текст модулей через `inspect`.
Процессов, git против репозитория пульта, рекурсии и меняющих команд нет —
красная фаза безопасна. Долгоживущие AC-1, AC-4, AC-5 не обходят `tests/`,
не зовут чужих тестов и не запускают pytest по файлам набора. Строка
поверхности есть у AC-1, AC-3, AC-4, AC-5; у AC-2 и AC-6 названо, почему
её нет; критериев подключения нет.

«Зелёный с рождения»: AC-3, AC-4, AC-5 на базе проходят (опытом в первом
аудите); AC-1, AC-2, AC-6 на базе красны. Перечень верен.

| Критерий | Проверяем | Ловимая мутация |
|---|---|---|
| AC-1 | да; 4 случая, до кода `DID NOT RAISE` (опытом) | подполе оставлено в `PROFILE_FIELDS`; оставлено в полях компонента; пропуск особым случаем; особый случай только при `local=True` |
| AC-2 | да (разовый); до кода красный первым утверждением, каждое утверждение на базе ложно (опытом) | имена test_lint/guard/профиля/схемы оставлены; передача размера в теле `_rule_plank_errors` оставлена; `sandbox_sources` оставлен у шести функций путей; `amend._sandbox_sources` оставлен |
| AC-3 | да (разовый, зелёный с рождения) | правила размера в guard включены безусловно |
| AC-4 | да (зелёный с рождения) | `_mark_name` не разворачивает псевдоним `pt` |
| AC-5 | да (зелёный с рождения), 5 вариантов | имя выпало из `SUBPROCESS_CALLS` либо не учтено `_subprocess_calls` |
| AC-6 | да (разовый); до кода красный первым утверждением (файл есть) | перенос изменил утверждение, вариант или их порядок; функция перенесена дважды; исходный файл не удалён |

Остаток в `cmd_preflight` (`orchestrator/preflight.py:308`, :320) и в
`tests_writing.py:526–530`, :747–761 AC-2 по имени не видит, но он не
молчалив: зовёт `guard.sandbox_sources_from_dir` и
`project_profile.size_marks_required`, отсутствие которых AC-2 утверждает,
и упадёт на первом же исполнении пути в полном наборе.

## Зоны

Зоны SPEC покрывают все места, которые меняют требования 1–8; защищённых
путей нет; песочница ролей не расширяется. `tests/test_targets.py` и
`tests/test_test_lint.py` — файлы модуля (`scripts/guard.py:5031–5048`).
Распределение работ требования 6 согласовано с гейтом выхода из
`tests_writing` (`orchestrator/advance_gates/tests_writing.py:614–630`,
:643–655): там только «A» `tests/test_targets.py` и дописанные функции
`tests/test_test_lint.py`, удаления и правка `shared_state_rules` — в
`in_dev`.

## Матрица неослабления

Матрица ANSWER-1 построчна (строка на каждую функцию удаляемых файлов и на
каждую правку `shared_state_rules`), «не покрыто» без замены нет: снятые
свойства — правило, снятое ADR-0033 п.15; сохраняемые (отбор путей, разбор
псевдонима, полнота `SUBPROCESS_CALLS`, пары `scope=`, «перенеси файл в
tests/») названы с тестом-держателем. Сводка аудита:

| Что меняется | Какое свойство сейчас держит (тест, гейт, лимит, проверка — файл:строка) | Остаётся ли свойство после изменения | Чем покрыто после (тест файл:строка) или «не покрыто» | Решение |
|---|---|---|---|---|
| Правила метки размера (`scripts/guard.py:4476–4514`, `orchestrator/test_lint.py:410–705`) | 4 удаляемых файла, `shared_state_rules.py:165` (утверждение размера), :189, пары :253–258 | нет — снято ADR-0033 п.15 | отсутствие кода — AC-2, неизменность исхода — AC-3 | мандат ANSWER-1 |
| Подполе `size_marks` (`orchestrator/targets.py:79`, :98, :103, :2016–2018) | `tests/test_size_marks_sources.py:87`, `…_size_rules.py::test_ac8_bad_size_marks_value_named` | заменяется отказом неизвестного ключа в обоих слоях | AC-1, `tests/test_targets.py` (новый) | мандат + требование 4 |
| `is_sandbox_source_path` (`orchestrator/test_lint.py:434`) | `tests/test_size_marks_sources.py:75` | да | перенос в `tests/test_test_lint.py`, неизменность — AC-6 | без ослабления |
| Разбор псевдонима в `_mark_name` (:1146) | `…_size_rules.py::test_ac5_mark_forms_recognized` | да | AC-4 | требование 8 |
| Полнота `SUBPROCESS_CALLS` (:421, :631) | `…_size_rules.py::test_ac4_medium_child_…` | да | AC-5, 5 вариантов | требование 8 |
| Передача `lint_base` на пути правила планки (`orchestrator/amend.py:360`) | `…_size_gate_paths.py:473` | на исход не влияет (факты подтверждены выше) | не покрыто — тест невозможен; комментарий над `_labelled_long_lived_errors` | решение автора ТЗ 04.12, независимая проверка в ANSWER-1 |
| «перенеси файл в tests/», пары `scope=` | `shared_state_rules.py:165`, :262; `tests/test_long_lived_manifest.py:126`; `tests/test_01m5aa5ts90rdj2afxb882wtpd_labelled_gates.py:1094` | да | те же функции | без ослабления |
| Прочие тесты, зовущие меняемые функции | вызовы Факта 8 ТЗ; `tests/test_01m4kaj0bj9ec37rwxnfkqn7dw_amend_network_scope.py:410` | да | без правок (сверено по коду) | правок не нужно |

Существующих тестов, которые сломаются без правки из перечня мандата, не
найдено. Раздела «Меняемое поведение» в SPEC нет и он не нужен.

## Пути обхода гейтов

1. Строка мандата ANSWER-1 называет функции
   `test_ac7_each_named_mutation_flips_a_pair` и
   `test_ac6_plank_file_has_no_size_line_but_keeps_move_refusal` целиком,
   а не снимаемые варианты/утверждения. Буквально она прикрывает и пары
   `scope=`, и утверждение «перенеси файл в tests/», которые по разделу
   «Что не разрешено» снимать нельзя. Граница держится только текстом
   ANSWER и ревью, гейт неослабления по строке мандата её не увидит.
2. Фиксированный вход вместо `seeded()` (требование 6 б–в) правило А5 не
   видит — держит ревью (решение №2.2 это принимает).

## Вердикт

**concerns** — SPEC годен для гейта. Отклонения второго аудита сняты:
мандат подан (ANSWER-1), ложный факт о `_rule_plank_errors` исправлен в
AC-2 и проверен опытом, вводный абзац приведён к AC-1, `seeded()` отдан
ревью решением №2.2. Факты о коде подтверждены, критерии проверяемы и
безопасны, зоны полны. Замечания на решение Оператора:

1. Строка мандата шире снимаемого (п.1 «Путей обхода»):
   `ANSWER-1.md`, раздел «Мандат» — функции `test_ac7_…` и
   `test_ac6_plank_file_…` названы целиком, хотя пары `scope=`
   (`tests/test_01m6y2p1jdcffc88nr1jcrwwh9_shared_state_rules.py:254`,
   :256) и утверждение «перенеси файл в tests/» (:165) не
   снимаются. Принять (граница — раздел «Что не разрешено» и ревью) либо
   сузить строку до вариантов `[size_line_on_plank_file]`,
   `[inner_acceptance_tests_segment_loses_size]`.
2. Нумерация критериев в матрице ANSWER-1 — по ТЗ, не по SPEC: строки
   `test_ac4_medium_child_artel_or_pytest_reported_large_clean` и
   `test_ac5_mark_forms_recognized` ссылаются на «AC-6 SPEC» и «AC-5 SPEC»,
   а в SPEC это AC-5 и AC-4; «AC-6 SPEC» в SPEC — разовая проверка переноса
   (SPEC «Материалы», соответствие номеров). Смысл однозначен по
   описанию теста; редакционная правка ANSWER при желании.
