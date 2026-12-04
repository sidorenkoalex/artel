---
task: 01M8ZD55CB9BZM4797HJSVXF0J
type: review
author_role: reviewer
status: approved
iteration: 1
schema_version: 5
---

# REVIEW: снять проверку метки размера

## Фаза A: план
Таблица покрытия PLAN полна (требования 1–8; 6 и 8 частично — за test_author, что совпадает с распределением работ требования 6 SPEC). Шаги — единицы размера MR. «Влияние на систему» совпадает с diff: 7 модулей кода, 4 удалённых файла тестов, правка shared_state_rules, два файла test_author. Единственное отступление сверх буквы SPEC — снятие импорта `gitcmd` из `orchestrator/project_profile.py` — заявлено в PLAN (шаг 3): после удаления `sandbox_sources_at` у импорта нет пользователей, подмен `project_profile.gitcmd` в `tests/`/`orchestrator/` нет (grep пуст). Откат — revert merge-коммита.

## Соответствие SPEC

| Требование | Вердикт | Комментарий |
|---|---|---|
| 1 | OK | Раздел размера в `orchestrator/test_lint.py` удалён; остающиеся имена (`SANDBOX_SOURCE_PATH`, `is_sandbox_source_path`, `_dotted`, `_mark_name`, `_function_params`, `_is_child_literal`, `_carries_child`, `_subprocess_calls`, `CHILD_*`, `SUBPROCESS_CALLS`) на месте и используются правилом «предмет теста» (`test_lint.py:586–660`, `:915`); `_bound_names`/`_walk_own` живут ради других правил. Комментарий раздела, докстринг `_mark_name` (`pt.main` → `pytest.main`) и модуля исправлены по тексту SPEC. |
| 2 | OK | `long_lived_errors_from_files` без `size_marks`/`sandbox_sources`, `lint_base` остался; `SIZE_ADR`, `_size_rules_apply`, `sandbox_sources_from_dir`, `PLANK_LABEL_RE` удалены; порядок прочих проверок не тронут; комментарий у `_is_pytestmark_assign` исправлен. |
| 3 | OK | Поле `Profile.size_marks`, оба заполнения, `size_marks_required`, `sandbox_sources_at`, импорт `test_lint` удалены; в `targets.py` — подполе, `PROFILE_OPTIONAL`, `SIZE_MARKS_REQUIRED`, ветка `_profile_value_error`. |
| 4 | OK | Ключ отвергается общим путём «неизвестное подполе/поле» — `tests/test_targets.py` зелёный во всех 4 случаях. |
| 5 | OK | `tests_writing` (оба места), `amend-tests` (`_sandbox_sources` удалён, параметр снят у 4 функций и передач, комментарии `:1523`, `:1844` только о базе линта), `preflight` (`_groups`, `_long_lived`, `cmd_preflight`). Тексты отказов прочих проверок не менялись. |
| 6 | OK | Четыре файла удалены; shared_state_rules — пункты а–г: `..._keeps_size`, пары размера, помощники и `NO_SIZE_MARK` сняты; `test_ac6_plank_file…` оставил утверждение «перенеси файл в tests/» и оба варианта, литералы, id вымышленный, метка снимка через `"/".join`; `test_ac7…` — две пары `scope=`, `random.Random(20261204)`, «Ловит мутацию» прежняя; строка «Красен до реализации» модуля дословно. Перенос `test_sandbox_source_path` (test_author) — утверждения и варианты те же (AC-6 планки зелёный). |
| 7 | OK | Метки `pytest.mark.size` в остальных файлах не тронуты. |
| 8 | OK | AC-4/AC-5 в `tests/test_test_lint.py`; комментарий над `_labelled_long_lived_errors` о `lint_base` добавлен. |

Сверка изменённых утверждений: единственное изменённое утверждение (`test_ac6_plank_file…`, снят `assert not having(errors, NO_SIZE_MARK)`) и сужение `MUTATION_PAIRS` покрыты мандатом ANSWER-1 и ровно ему соответствуют; утверждение переноса и `(True, False)` пар `scope=` сохранены. Сужения данных под неизменными утверждениями нет: `LONG_LIVED_SAMPLE`, `seeded()`, тесты AC-1 файла не менялись. Новых функций в `tests/sandbox.py` нет.

## Замечания

Нет.

## Реестр замечаний

| id | статус | файл/строка | суть | последствие | решение |
|---|---|---|---|---|---|

## Вердикт
approved

## Проверено исполнением
- `grep -rnE "size_marks|sandbox_sources|size_findings|heavy_sandbox|has_module_size_mark|SIZE_ADR|_size_rules_apply|PLANK_LABEL_RE|SIZE_MARKS_REQUIRED|sandbox_sources_at|size_marks_required|_sandbox_sources|HEAVY_|SIZE_MARK" orchestrator scripts tests` — вхождения только в `tests/test_targets.py` (тест AC-1), остатков кода нет.
- AST-проверка неиспользуемых импортов верхнего уровня по 10 изменённым файлам — пусто; grep подмен `project_profile.gitcmd`/`project_profile.test_lint` — пусто.
- `python3 -m pytest -q -p no:cacheprovider tests/test_targets.py tests/test_test_lint.py tests/test_01m6y2p1jdcffc88nr1jcrwwh9_shared_state_rules.py tests/test_long_lived_manifest.py tests/test_project_profile.py tests/test_preflight.py` — 115 passed, 5 subtests passed.
- `python3 -m pytest -q -p no:cacheprovider tests/test_amend.py tests/test_amend_long_lived.py tests/test_01m5aa5ts90rdj2afxb882wtpd_labelled_gates.py` — 76 passed, 66 subtests passed (5:40).
- `artel.py plank-run 01M8ZD55CB9BZM4797HJSVXF0J` — 3 passed (AC-2, AC-3, AC-6), код выхода pytest 0.
- CI коммита 4d774581 — зелёный (21 проверка, по пакету).

## Предложения системе
- Песочница Bash шага ревью отклоняет `python3 - <<'EOF'` со скобками и кавычками (эвристика «expansion obfuscation») — временную мутацию в процессе приходится заменять рассуждением; стоит дать ревьюверу команду пульта `mutation-run` и назвать её в skills/review-checklist.md (тот же запрос, что в PLAN разработчика).
