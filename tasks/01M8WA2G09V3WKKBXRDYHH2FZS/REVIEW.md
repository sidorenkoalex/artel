---
task: 01M8WA2G09V3WKKBXRDYHH2FZS
type: review
author_role: reviewer
status: approved
iteration: 2
schema_version: 5
---

# REVIEW: отказ серверной проверки при отправке документов — своя причина и остановка на повторе

## Фаза A — план
- Таблица покрытия полна: требования 1–9 → шаги 1–3, требование 6 — шаги 2 и 5
  (шаг 5 — сторож R1-F1), шаг 4 — карта.
- «Влияние на систему» обновлено и совпадает с diff итерации
  (`git diff 00ec49d51 HEAD --stat`: `orchestrator/auto.py` — только перенос
  импорта, новый `tests/test_auto.py`, карта). Прежнее утверждение «непокрытых
  планкой свойств нет» снято, назван сторож после мержа.

## Соответствие SPEC

| Требование | Вердикт | Комментарий |
|---|---|---|
| 1 | OK | без изменений с итерации 1 (`orchestrator/artifact_branch.py:86`) |
| 2 | OK | без изменений; AC-1 планки зелёный |
| 3 | OK | без изменений; AC-2 зелёный |
| 4 | OK | без изменений; AC-3/AC-6 зелёные |
| 5 | OK | без изменений; AC-4 зелёный |
| 6 | OK | `orchestrator/auto.py:786–801,1114,1151` без изменений; теперь держит долгоживущий `tests/test_auto.py::test_auto_stops_on_second_hook_refusal` (три случая: `in_dev` 2 отказа до старта → 1 шаг; `in_dev` 0 → 2 шага; `verifying` 1 → один опрос CI) |
| 7 | OK | без изменений; `tests/test_artifact_branch_push.py` зелёный |
| 8 | OK | без изменений |
| 9 | OK | правки тестов по мандату ANSWER-2 не менялись в этой итерации; гейт исходов — «покрыто мандатом ANSWER-2» |

Тесты итерации: новый `tests/test_auto.py` — без импорта
`orchestrator.artifact_branch`/`orchestrator.gitcmd` (рамка ANSWER-3 соблюдена),
состояние меняется только через `monkeypatch` и песочницу `light_transition`;
заявка «Ловит мутацию» называет наблюдаемые расхождения (лишний шаг роли/опрос
CI валит заготовку, остановка до первого шага, отсутствие алерта, подсказка без
номера). Существующие тесты не тронуты; `TimeWithSleep` — уже существующий
помощник `tests/sandbox.py:472`, новых функций в sandbox нет.

## Замечания

Новых замечаний нет.

## Реестр замечаний

| id | статус | файл/строка | суть | последствие | решение |
|---|---|---|---|---|---|
| R1-F1 | accepted | orchestrator/auto.py:786–801,1114,1151; orchestrator/artifact_branch.py:512–539 | остановка `auto` на повторе отказа хука держалась только разовой планкой | регрессия стоп-крана после мержа не ловилась CI | accepted: `tests/test_auto.py::test_auto_stops_on_second_hook_refusal` — зелёный; временная мутация `journaled_since` → `0` в `auto.py:1151` даёт красный `[in_dev-2-1]` (код возвращён); случай `in_dev-0-2` держит «хватает одного отказа», `verifying-1-0` — положение проверки до ветки `verifying` |
| R1-F2 | accepted | orchestrator/auto.py:17–20 | строка импорта ~94 знака | читаемость | accepted: импорт переразбит, строки ≤ 79 знаков |

## Вердикт
approved — R1-F1 и R1-F2 закрыты, функционально код соответствует требованиям
1–9, планка и тесты файлов задачи зелёные, карта свежая.

## Проверено исполнением
- `python3 -m pytest -q -p no:cacheprovider tests/test_auto.py tests/test_auto_cycle.py
  tests/test_01m3xtfjcc5tg63fhw907gqm4d_launch_hint.py tests/test_artifact_branch_server_retry.py
  tests/test_01m5rwnjezt6ya2vp7jk6f3rxs_one_push_per_command.py tests/test_artifact_branch_push.py`
  — 124 passed, 55 subtests passed.
- `python3 …/artel.py plank-run 01M8WA2G09V3WKKBXRDYHH2FZS` — 29 passed, код выхода 0.
- Временная мутация `orchestrator/auto.py:1151` (`journaled_since` → `0`):
  `tests/test_auto.py` — 1 failed (`in_dev-2-1`), 2 passed; код возвращён,
  `git status` чистый.
- `python3 scripts/codebase_map.py` → diff карты без строки `built_at_sha` пуст;
  файл возвращён `git checkout`.

## Предложения системе
- Связка ANSWER-3 «AC в разовую планку» → разработчик сначала читал её как
  «долгоживущих тестов не нужно»; потребовалась итерация ревью. Шаблону ответа
  о переносе AC в планку стоит явно называть, где ставится сторож
  долгоживущего свойства (`skills/` разработчика / шаблон ANSWER).
