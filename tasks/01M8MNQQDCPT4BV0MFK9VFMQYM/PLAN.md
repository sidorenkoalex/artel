---
task: 01M8MNQQDCPT4BV0MFK9VFMQYM
type: plan
author_role: developer
status: ready
schema_version: 5
---

# PLAN: doctor: строка пробной отправки не поднимает ложный отказ и оповещение у проекта под белым списком отправок

## Подход
В `orchestrator/doctor/project_checks.py` — константа `PUSH_WHITELIST_SKIP`
(текст требования 2) и функция `artifacts_push_skip_reason(entry)`: возвращает
константу, если `doctor.targets.push_whitelisted(entry)`, иначе `None` — без
своего сравнения `merge_gate` (требование 4). `check_artifacts_push` получает
`entry` и первым делом спрашивает причину: есть — `skip` с ней, раньше
проверки наличия клона и без запуска git (требования 1–3). Ветка `ROLE_SKIP`
в `project_entry_checks` стоит раньше вызова `check_artifacts_push` и не
меняется — в процессе роли прежний пропуск роли; запись артели по-прежнему
отсекается `NOT_APPLICABLE` до всего (требование 5). `gitcmd.py`, хук отправки
и белый список флагов не трогаются (требование 6). Пункт 3 раздела «Отправка
и автор коммитов» `docs/target-onboarding.md` переписан (требование 7).

Свои тесты в `tests/` не добавлялись: все три AC покрыты долгоживущими файлами
задачи `tests/test_01m8mnqqdcpt4bv0mfk9vfmqym_push_skip_rule.py` и
`..._push_skip_doctor.py`, прежнее поведение — тестами, названными в SPEC «Не
входит».

## Шаги
1. `orchestrator/doctor/project_checks.py`: константа, `artifacts_push_skip_reason`,
   пропуск в `check_artifacts_push(check_name, clone, entry)`, передача `entry`
   из `project_entry_checks`.
2. `docs/target-onboarding.md`, пункт 3 — новый текст; `docs/codebase-map.md`
   регенерирована (`python3 scripts/codebase_map.py`).
3. Прогон: долгоживущие тесты задачи + `test_01m6ezxvfgh5z2876xwmqg35fp_gitlab_doctor_lines.py`,
   `test_01m545edths47hsb59akc1ez9c_project_token.py` — 64 passed; соседние
   тесты doctor проектов (github_ci_report, doctor_ci_token, doctor_components,
   doctor_lines, submodule_tokens, commit_author, ci_base_doctor,
   doctor_gitlab_ci_file, project_area, artel_predicate) — 253 passed.

## Покрытие требований

| Требование | Шаг |
|---|---|
| 1 | 1 |
| 2 | 1 |
| 3 | 1 |
| 4 | 1 |
| 5 | 1 (ветки ROLE_SKIP/NOT_APPLICABLE не тронуты), 3 |
| 6 | 1 (gitcmd.py, хук не правятся) |
| 7 | 2 |

## Влияние на систему
Меняется только строка `project-artifacts-push-<проект>` у проектов с
`merge_gate` ≠ `operator`: вместо `fail` и оповещения `branch_push_whitelist`
— `skip`. Белый список отправок и единая точка отправки не ослабляются —
проба просто не доходит до них. Сигнал о праве отправки у таких проектов
теперь даёт только первая отправка документов задачи (так и сказано в тексте
строки и в доке). Откат — revert merge-коммита.

## Риски
- Сигнатура `check_artifacts_push` расширена аргументом `entry`; других
  вызывающих в репозитории нет (`git grep`).

## Предложения системе
