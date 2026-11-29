---
task: 01M8MNQQDCPT4BV0MFK9VFMQYM
type: review
author_role: reviewer
status: approved
iteration: 1
schema_version: 5
---

# REVIEW: doctor: строка пробной отправки не поднимает ложный отказ и оповещение у проекта под белым списком отправок

## Фаза A: план
- Таблица покрытия PLAN полна: требования 1–7 привязаны к шагам 1–3.
- Шаги размера MR: код, документация с картой, прогон. Подход (функция
  правила + ранний `skip` в `check_artifacts_push`) не расходится с
  архитектурой: ветки `ROLE_SKIP`/`NOT_APPLICABLE` в `project_entry_checks`
  стоят раньше и не тронуты.
- «Влияние на систему» сходится с diff: изменены только
  `orchestrator/doctor/project_checks.py` и `docs/target-onboarding.md`
  (плюс регенерированная карта). Откат описан. Риск «сигнатура расширена»
  проверен: `grep` по `orchestrator tests scripts` нашёл одного вызывающего,
  `project_checks.py:64`.

## Соответствие SPEC

| Требование | Вердикт | Комментарий |
|---|---|---|
| 1 | OK | `project_checks.py:143-145`: при причине — возврат до `gitcmd.in_repo`; мутация 3 (причина подавлена) — шпион увидел `push --dry-run` |
| 2 | OK | Константа `PUSH_WHITELIST_SKIP` (`:28-31`) склеивается в текст требования 2 дословно (сверено тестом AC-1 по `vars(project_checks)`); пропуск стоит раньше `clone.is_dir()` |
| 3 | OK | git не запускается → `gitcmd` не доходит до оповещения/журнала; тест AC-2 проверяет отсутствие оповещения `branch_push_whitelist` в БД песочницы |
| 4 | OK | `artifacts_push_skip_reason` зовёт `doctor.targets.push_whitelisted(entry)`, своего сравнения `merge_gate` нет |
| 5 | OK | `NOT_APPLICABLE` и `ROLE_SKIP` не тронуты; прежние тесты (`test_01m545edths47hsb59akc1ez9c_project_token.py`, `test_01m6ezxvfgh5z2876xwmqg35fp_gitlab_doctor_lines.py`) зелёные |
| 6 | OK | `gitcmd.py`, `targets.py`, хук `pre-push` в diff отсутствуют |
| 7 | OK | `docs/target-onboarding.md:114-120`: «не проверено» под белым списком; у прочих проб запускается, зелёный итог правил хостинга о содержимом не доказывает; слова про «отказ политики клона» убраны; совет сверять первую отправку после `new` сохранён; остальной раздел не менялся |

Тесты: `tests/` в диапазоне задачи изменён только добавлением двух
долгоживущих файлов задачи. Существующие тесты не тронуты, ослаблений нет.
Разработчик свои тесты не добавлял, поэтому повтора долгоживущих нет.
Оба файла помечены `Группа: долгоживущий` и проверяют свойства кода, а не
факты задачи — граница групп соблюдена. Заявки «Ловит мутацию» исполнимы,
три из них проверены временной мутацией (ниже). Размеры соответствуют SPEC:
AC-1 малый, без песочницы и git; AC-2/AC-3 средние, с песочницей и локальным git.

Указание Оператора на гейте SPEC — сверено по долгоживущим файлам:
1. Случай «без ключа `merge_gate`» есть (`push_skip_rule.py`, параметр
   `MISSING`), строка заявки с `merged_by_project_people`/сравнением
   `merge_gate` присутствует. Мутация `entry.get("merge_gate") ==
   "target-human"` красит именно этот случай.
2. В тестах значение `target-human`, `project` не используется.
3. Шпион стоит на `doctor.gitcmd.git` (плюс подмена `subprocess`), и в
   `test_ac2` оба утверждения есть одновременно: `spies.pushes() == []` и
   `whitelist_alerts() == []`.
Расхождений с указанием нет.

## Замечания

Нет.

## Реестр замечаний

| id | статус | файл/строка | суть | последствие | решение |
|---|---|---|---|---|---|

## Вердикт
approved

## Проверено исполнением
- `python3 -m pytest -q -p no:cacheprovider tests/test_01m8mnqqdcpt4bv0mfk9vfmqym_push_skip_doctor.py tests/test_01m8mnqqdcpt4bv0mfk9vfmqym_push_skip_rule.py tests/test_01m6ezxvfgh5z2876xwmqg35fp_gitlab_doctor_lines.py tests/test_01m545edths47hsb59akc1ez9c_project_token.py`: 64 passed, 86 subtests passed.
- `artel.py plank-run 01M8MNQQDCPT4BV0MFK9VFMQYM`: отказ «планки нет: в refs/artifacts/… нет файлов test_*.py». Все критерии задачи живут в долгоживущих файлах `tests/`, их прогон указан выше.
- Временные мутации в `orchestrator/doctor/project_checks.py`, после каждой код возвращён, `git status` чистый, оба файла задачи снова зелёные (7 passed):
  1. `push_whitelisted(entry)` → `entry.get("merge_gate") == "target-human"`: `push_skip_rule.py` красный на случае «без ключа merge_gate».
  2. Проверка `clone.is_dir()` перенесена раньше причины пропуска: `push_skip_doctor.py::test_ac2[клона нет]` красный.
  3. Причина пропуска подавлена (`reason = None`): `test_ac2` красный в обоих случаях. Шпион видел `push --dry-run … HEAD:refs/artifacts/doctor-push-probe`, в БД появилось оповещение `branch_push_whitelist`, строка `fail`.
- `python3 scripts/codebase_map.py`: расходится только строка `built_at_sha`, то есть карта по содержимому свежая. Файл возвращён к закоммиченному виду.

## Предложения системе
- `artel.py plank-run` у задачи, у которой все критерии живут в долгоживущих `tests/` и файлов в `acceptance_tests/` нет, отвечает «отказ — планки нет». Ревьюверу стоило бы видеть штатное сообщение, например «планка пуста, критерии — в долгоживущих файлах: …», а не отказ.
