---
task: 01M8Y3AMYESVF3JK1AK4KX18KQ
type: review
author_role: reviewer
status: approved
iteration: 1
schema_version: 5
---

# REVIEW: итог задания CI принимается для дерева с приложениями PLAN в режиме `full_suite: ci`

## Фаза A: план
- Таблица покрытия полна: требования 1–5 → шаг 1. Шаг один, но правка —
  одна строка вызова, размер MR соответствует.
- Подход повторяет уже существующую механику режима `local`
  (`orchestrator/acceptance.py:5313-5320`) — конфликта с архитектурой нет.
- «Влияние на систему» совпадает с diff: меняется только
  `orchestrator/acceptance.py` (`_ci_job_run`) и карта кода; `targets.yaml`,
  `fsm.py`, `_appendix_ci_refusal`, гейт мержа не тронуты. Откат — revert одного коммита.

## Соответствие SPEC

| Требование | Вердикт | Комментарий |
|---|---|---|
| 1 | OK | `acceptance.py:5570-5577`: `base = entry.get("base") or config.MAIN_BRANCH`, тот же `base` и в `_ci_result_conditions`, и в лямбде `_appendix_ci_refusal(conn, task_id, repo, head, base)`. |
| 2 | OK | Пустая причина → `bases` = (`CI_BASIS_APPENDICES`) (`_ci_result_conditions`, 5368-5372), исход — `ci.job_full_suite`, основание дописывает `_basis_suffix(bases)` в запись. |
| 3 | OK | Непустая причина → ветка `if reason:` в `_ci_job_run`: `FULL_SUITE_NOT_STARTED`, причина в `detail` после нормализации пробелов. |
| 4 | OK | `appendix_refusal` зовётся только при `gate_tree != head_tree` (5368). |
| 5 | OK | Режим `local` и условия 3а–3з не тронуты; `both` идёт через `_ci_job_suite_run` → `_ci_job_run`, локальная половина без изменений. Для проекта не-артели `_appendix_ci_refusal` возвращает `TREE_DIFFERS` (5455-5456), то есть поведение прежнее. |

## Замечания
Замечаний нет.

Тесты: оба долгоживущих файла задачи покрывают AC-1…AC-3 через публичную
`acceptance_suite`, у каждого метода есть заявка «Ловит мутацию» с
наблюдаемым расхождением. AC-1 сверяет кортеж аргументов `(task_id, sha, base)`
и `repo`, а также утверждает `s.base != config.MAIN_BRANCH`, поэтому
мутацию «база `config.MAIN_BRANCH`» тест видит. В AC-3 есть «Зелёный с рождения» с
названным свойством. Зерно закреплено по ANSWER-1 (`amend-tests`, коммит
5153d099d): утверждения не менялись. Свойство закрыто в `tests/`, а не
только планкой: планки у задачи нет. Утверждения существующих тестов не
менялись: в diff `tests/` нет ничего, кроме файлов задачи из перечня лока.

## Реестр замечаний

| id | статус | файл/строка | суть | последствие | решение |
|---|---|---|---|---|---|

## Вердикт
approved

## Проверено исполнением
- `python3 -m pytest -q -p no:cacheprovider tests/test_01m8y3amyesvf3jk1ak4kx18kq_ci_appendix_tree.py tests/test_01m8y3amyesvf3jk1ak4kx18kq_ci_equal_trees.py tests/test_01m6trky1a41qszmcxy9tkyxg7_ci_result.py tests/test_01m5xzskk8gzteca2kwafhe029_ci_full_suite.py` — 82 passed за 112.63 с.
- `artel.py plank-run 01M8Y3AMYESVF3JK1AK4KX18KQ` вернул отказ: в `refs/artifacts/01M8Y3AMYESVF3JK1AK4KX18KQ` нет `test_*.py`. Планки у задачи нет, все AC закрыты долгоживущими тестами `tests/`.
- `python3 scripts/codebase_map.py` на голове ветки: в выводе по сравнению с закоммиченной картой отличается только `built_at_sha`, то есть карта свежая. Перегенерированный файл вернул `git checkout -- docs/codebase-map.md`.
- Временную мутацию (база `config.MAIN_BRANCH` в лямбде) прогнать не удалось: составная команда с правкой файла не получила разрешения. Чувствительность проверена чтением: AC-1 утверждает `base == s.base` и `s.base != config.MAIN_BRANCH`.

## Предложения системе
- Миссия шага ревью: `plank-run` у задачи, где все AC закрыты долгоживущими тестами `tests/`, отвечает «отказ — планки нет». Стоит сделать это штатным исходом с пометкой «AC в tests/», а не отказом, чтобы ревьювер не разбирал его как сбой.
