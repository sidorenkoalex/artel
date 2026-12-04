---
task: 01M8ZD55CB9BZM4797HJSVXF0J
type: plan
author_role: developer
status: ready
schema_version: 5
---

# PLAN: снять проверку метки размера

## Подход
Чистое удаление мёртвой ветки «правило размера включено» (ADR-0033 п.15):
снизу вверх — разбор в `orchestrator/test_lint.py`, параметры и помощники
guard, поле профиля и подполе схемы, затем три пути вызова. Имена раздела
`test_lint.py`, которые зовёт правило «предмет теста», остаются как есть
(перечень требования 1, проверен grep'ом по `orchestrator/ scripts/ tests/`).
Тесты — по мандату ANSWER-1: четыре файла удаляются целиком,
`tests/test_01m6y2p1jdcffc88nr1jcrwwh9_shared_state_rules.py` правится по
пунктам а–г требования 6. Долгоживущие тесты test_author (`tests/test_targets.py`,
три функции в `tests/test_test_lint.py`) не трогаются.

## Шаги
1. `orchestrator/test_lint.py`: удалить раздел размера (`SIZE_*`,
   `HEAVY_*`, `USEFIXTURES_MARK`, `PROCESS_MODULES`, `OS_*`, `_base_name`,
   `heavy_sandbox_names`, `_size_value`, `_size_shown`, `_module_size_marks`,
   `has_module_size_mark`, `_test_size_marks`, `_imported_names`,
   `_heavy_classes`, `_small_findings`, `_medium_findings`, `size_findings`),
   оставить имена требования 1; поправить комментарий раздела, докстринги
   модуля и `_mark_name`.
2. `scripts/guard.py`: снять `size_marks`/`sandbox_sources` у
   `long_lived_errors_from_files`, удалить `SIZE_ADR`, `_size_rules_apply`,
   `sandbox_sources_from_dir`, `PLANK_LABEL_RE`; комментарий над
   `_is_pytestmark_assign`.
3. `orchestrator/project_profile.py`, `orchestrator/targets.py`: поле профиля,
   `size_marks_required`, `sandbox_sources_at`, импорт `test_lint` (и
   `gitcmd`: после снятия `sandbox_sources_at` у него в модуле нет
   пользователей, тесты его не подменяют); подполе
   схемы, `SIZE_MARKS_REQUIRED`, ветка проверки значения.
4. Пути: `orchestrator/advance_gates/tests_writing.py`, `orchestrator/amend.py`
   (с комментарием над `_labelled_long_lived_errors` о `lint_base`),
   `orchestrator/preflight.py`.
5. Тесты: удалить четыре файла; правка shared_state_rules по а–г.
6. Карта `python3 scripts/codebase_map.py`; прогон затронутых тестов и планки
   (`plank-run`), guard.

## Покрытие требований

| Требование | Шаг |
|---|---|
| 1 | 1 |
| 2 | 2 |
| 3 | 3 |
| 4 | 3 |
| 5 | 4 |
| 6 | 5 (перенос `test_sandbox_source_path` уже сделал test_author) |
| 7 | — (метки в `tests/` не трогаются) |
| 8 | 4 (комментарий); AC-4/AC-5 — test_author |

## Влияние на систему
Удаляется только ветка, недостижимая ни у одного проекта (ни `targets.yaml`,
ни `.artel/targets.yaml` не несут `size_marks`). Прочие проверки
`long_lived_errors_from_files` и их порядок не меняются; тексты отказов
путей `tests_writing`/`amend-tests`/`preflight` не меняются. Ключ
`size_marks` в записи проекта теперь — отказ схемы «неизвестное подполе/поле»
(AC-1). Снятие тестов — по мандату Оператора (ANSWER-1, матрица
неослабления). Откат — revert merge-коммита.

## Проверка
- `python3 -m pytest` по затронутым модулям: `test_01m6y2p1…_shared_state_rules`,
  `test_test_lint`, `test_targets`, `test_long_lived_manifest`,
  `test_01m5aa5ts90rdj2afxb882wtpd_labelled_gates` — 134 passed;
  `test_amend`, `test_amend_long_lived`, `test_preflight`,
  `test_project_profile`, `test_project_profile_gates`, `test_invariants` —
  156 passed.
- `plank-run`: 3 passed (AC-2, AC-3, AC-6).
- Мутация правленого `test_ac6_plank_file_has_no_size_line_but_keeps_move_refusal`
  (отказ переноса снят с метки снимка `tasks/…`) — вариант `snapshot` красный;
  код возвращён.
- grep по `orchestrator/ scripts/ tests/`: ссылок на удалённые имена нет.

## Риски
- Гейт неослабления может назвать помощник, которым пользовались только
  удалённые тесты, — по SPEC это эскалация.

## Предложения системе
- Проверка сторожа мутацией (skills/coding-standards.md) на практике — временная
  правка кода и ручной откат: подмена в процессе через `pytest.main` отклонена
  сторожем `conftest.py` как «полный прогон». Команда пульта `mutation-run`
  в скиле разработчика не названа — стоит сослаться на неё там.
