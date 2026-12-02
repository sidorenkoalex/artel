---
task: 01M8WA2G09V3WKKBXRDYHH2FZS
type: plan
author_role: developer
status: ready
schema_version: 5
---

# PLAN: отказ серверной проверки при отправке документов — своя причина и остановка на повторе

## Подход
Новая причина `PUSH_REASON_HOOK` встаёт в классификатор отказа отправки
(`orchestrator/artifact_branch.py`, `classify_push_failure`) между
признаками 5xx и правилом «прочее `rejected` — non-fast-forward».
Признак — регулярное выражение по строке `[remote rejected]`, у которой
текст в последних скобках строки оканчивается `hook declined`
(`re.IGNORECASE`); слова в строках `remote:` признаком не считаются.
Закрытое имя `_classify_push_failure` остаётся псевдонимом публичной
функции. Запись журнала (`journal_push_outcome`, бывшая
`_journal_push_outcome` — внешних вызовов у неё не было) для причины хука
пишет одну строку `отказ серверной проверки: <hook_refusal_text> — <PUSH_HOOK_ADVICE>`
и возвращается до ветки non-fast-forward: git и сеть не трогаются.
Повтор хука по журналу (`repeated_hook_refusal`) — чистая функция над
записями журнала. Цикл `auto` после записи старта запоминает число записей
журнала и на верху каждой итерации, сразу после проверки команды stop и до
ветки `verifying`, зовёт стоп-кран `_hook_refusal_stop`: непустой исход —
штатная остановка `auto_stop` с алертом attention, подсказка называет
`artel.py log <id>` и `artel.py auto <id>`; состояние не меняется.
Строка повторного запуска в подсказке собирается
`cycle_hint.launch_text(conn, task_id, "auto")`, как у прочих остановок
`auto.py` (возврат из verifying: f-строка мимо `cycle_hint` нарушала
`tests/test_01m3xtfjcc5tg63fhw907gqm4d_launch_hint.py::LaunchHintTest::test_ac7_no_bare_cycle_hint_literals_outside_cycle_hint`).

Бюджет SPEC ($45) не переоценивается: два модуля кода, две правки тестов
по мандату.

## Шаги
1. `orchestrator/artifact_branch.py`: `PUSH_REASON_HOOK`, `PUSH_HOOK_ADVICE`,
   `classify_push_failure` (+ псевдоним `_classify_push_failure`),
   `hook_refusal_text`, `repeated_hook_refusal`, публичная
   `journal_push_outcome` с веткой хука; докстринги модуля и
   классификатора называют новую причину.
2. `orchestrator/auto.py`: импорт `artifact_branch`, `_hook_refusal_stop`,
   запомненное число записей журнала после записи старта, вызов на верху
   итерации после проверки stop.
3. Правка тестов по мандату (требование 9, ANSWER-1/ANSWER-2):
   `tests/test_artifact_branch_server_retry.py:120` и докстринг `:111–112`;
   `tests/test_01m5rwnjezt6ya2vp7jk6f3rxs_one_push_per_command.py:346–347`
   и докстринг `:334–335` — ровно значения из раздела «Матрица
   неослабления».
4. Регенерация `docs/codebase-map.md`.
5. (Ревью, итерация 1, R1-F1) Долгоживущий сторож остановки цикла —
   `tests/test_auto.py::test_auto_stops_on_second_hook_refusal`:
   песочница `light_transition`, без импорта `orchestrator.artifact_branch`
   и `orchestrator.gitcmd` (признак «git-модуль», ANSWER-3) — отказы
   хука пишутся в журнал литералами действия «push артефактной ветки
   FAILED» и текста «отказ серверной проверки: …». Случаи: `in_dev` с
   двумя отказами до старта (ровно один шаг роли), `in_dev` без отказов
   до старта (два шага — одного отказа мало), `verifying` с одним
   отказом (ровно один опрос CI). R1-F2 — перенос строки импорта
   `orchestrator/auto.py:17–20`.

Проверено: `plank-run` — 29 passed; `python3 -m pytest
tests/test_artifact_branch_server_retry.py
tests/test_01m5rwnjezt6ya2vp7jk6f3rxs_one_push_per_command.py
tests/test_artifact_branch_push.py tests/test_auto_cycle.py
tests/test_auto_escalated_return_rework_gate.py
tests/test_01m44enqcrk02t2mwzb9hc3xhh_origin_push.py
tests/test_01m5qr7kgyznvwdp5h86s9py04_origin_push_checks.py
tests/test_artifact_branch_new_parent.py` — 144 passed.
После возврата из verifying: `tests/test_01m3xtfjcc5tg63fhw907gqm4d_launch_hint.py
tests/test_auto_cycle.py` — 71 passed; `plank-run` — 29 passed.
После ревью (итерация 1): `tests/test_auto.py tests/test_auto_cycle.py
tests/test_01m3xtfjcc5tg63fhw907gqm4d_launch_hint.py
tests/test_codebase_map.py` — 108 passed; `plank-run` — 29 passed.
Сторож `tests/test_auto.py` проверен временными мутациями (каждая
возвращена): вызов `_hook_refusal_stop` убран — 3 failed; `since`=0 —
failed `in_dev-2-1`; проверка пропущена в `verifying` — failed
`verifying-1-0`; `repeated_hook_refusal` довольствуется одним отказом —
failed `in_dev-0-2`; текст отказа не в причине — failed; `alert=False` —
failed. Проверки guard на файле (заявка мутации, линт детерминизма,
стиль pytest, сетевые адреса, признаки долгоживущего файла) — пусто.

## Покрытие требований

| Требование | Шаг |
|---|---|
| 1 | 1 |
| 2 | 1 |
| 3 | 1 |
| 4 | 1 |
| 5 | 1 |
| 6 | 2, 5 |
| 7 | 1 (ветки прочих причин не тронуты; AC-6, `tests/test_artifact_branch_push.py`) |
| 8 | 1 |
| 9 | 3 |

## Влияние на систему
- Классификация: меняется только исход для `[remote rejected] … (… hook declined)`,
  прежде «non-fast-forward»; порядок локального отказа, 5xx, «сеть», «нет
  origin» и повтор 5xx прежние. Отказ хука, как и прежде, не повторяется
  внутри отправки.
- Тесты: две функции правятся строго по мандату требования 9 тем же видом
  утверждения; прочие утверждения не тронуты, тесты не удаляются.
  Свойства AC-1–AC-6 держит разовая планка (решение ANSWER-3: новый
  `tests/test_artifact_branch.py` не создаётся). Планка после мержа не
  гоняется, поэтому остановку `auto` (требования 5–6) после мержа держит
  новый `tests/test_auto.py` (R1-F1) — без импортов git-модулей.
- `auto`: лишнее чтение журнала задачи на итерацию (`store.task_steps`) —
  цена одного SELECT; `run` вне `auto`, надзор эпика, гейт мержа не
  меняются.
- Откат — revert merge-коммита задачи.

## Риски
- Сервер с иным текстом в скобках (`(cannot lock ref …)`, `(missing
  necessary objects)`) по-прежнему пишется как «non-fast-forward» — вне
  объёма SPEC («Не входит»).

## Предложения системе
- `task-rm` не удаляет файл планки, уже сохранённый в ссылке документов
  (`acceptance_tests/test_escalation.py` этой задачи остался пустым
  докстрингом, записка test_author) — нужна команда удаления документа
  из ссылки для роли либо Оператора.
