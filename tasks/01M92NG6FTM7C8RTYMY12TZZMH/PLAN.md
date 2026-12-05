---
task: 01M92NG6FTM7C8RTYMY12TZZMH
type: plan
author_role: developer
status: ready
schema_version: 5
---

# PLAN: основание обязательно для `approve --accept-audit-fail`, `approve --no-answer` и `zone-release`

## Подход
Образцы — `--accept-red` (разбор основания в диспетчере, отказ до вызова
`fsm.cmd_approve`, строка `основание: <текст>` в журнале) и `ci-rerun --reason`
(`_reason_arg`).

- `orchestrator/artel.py`: `_approve_no_answer_arg`/`_approve_accept_audit_fail_arg`
  возвращают основание либо `None` через общий помощник `_approve_reason_flag`;
  отказ (ключ последним, пустое/пробельное, начинается с `--`) — `sys.exit` с
  синтаксисом `artel.py approve <id> <ключ> "<основание>"`. Позиции пар этих ключей
  добавлены в `_approve_reason_indices`, но не первым вхождением текста
  (`rest.index`), а первым вхождением, которое не стоит значением прежних ключей
  (`--accept-red`/`--fixes-main`/`--during-canary`/`--note`) — так ключ-значение
  `--accept-red` не забирает следующий аргумент (AC-1, случаи 3–4; SPEC, материал 5).
  Позиции прежних ключей считаются как раньше — их разбор не меняется.
  `zone-release` — `zone_lock.cmd_zone_release(rest[0], _reason_arg(rest))`.
- `orchestrator/fsm.py`: параметры `no_answer`/`accept_audit_fail` — `str | None = None`;
  проверки только по истинности; основание дописывается строкой `основание: <текст>`
  в записи `ESCALATION_CLEARED_WITHOUT_ANSWER_ACTION` (после текста эскалации) и
  `spec_audit.ACCEPTED_FAIL_ACTION`. Подсказки отказов — с `"<основание>"`.
- `orchestrator/zone_lock.py`: `cmd_zone_release(task_id, reason=None)` — отказ
  первым действием (до БД), запись `RELEASE_ACTION` с прежним текстом и строкой
  `основание: <текст>`.
- Подсказки: `config.ESCALATED_ROLE_STEP_HINT`, `config.AUTO_STOP_ZONE_WAIT`,
  `auto.py` (spec_gate при `fail`, потолок ожидания зоны),
  `doctor/hung_test_watchdog.check_zone_waits`, справка `artel.py`,
  `docs/operator-session.md`.
- Тесты требования 9 — правка входов/утверждений ровно как описано в SPEC
  (мандат ANSWER-1 на шесть функций, остальные 13 позиций — по ANSWER-1 п.2).

Бюджет SPEC ($45) не переоценивается.

## Шаги
1. Диспетчер `artel.py` + `fsm.py` + `zone_lock.py` (требования 1–6).
2. Подсказки и справка (требование 7), `docs/operator-session.md`.
3. Правка существующих тестов по требованию 9; прогон затронутых файлов тестов и
   планки (`plank-run`); карта `scripts/codebase_map.py`; guard.

## Покрытие требований

| Требование | Шаг |
|---|---|
| 1 | 1 |
| 2 | 1 |
| 3 | 1 |
| 4 | 1 |
| 5 | 1 |
| 6 | 1 |
| 7 | 2 |
| 8 | 1, 2 (не трогается) |
| 9 | 3 |
| 10 | 3 |

## Влияние на систему
Ужесточение: три операторских способа снять гейт/блокировку требуют основания,
видимого в журнале. Названия записей, акторы, переходы и чтение `RELEASE_ACTION`
(`zone_lock`, `answer.py` — по действию) не меняются. Разбор прочих ключей `approve`
прежний (позиции прежних ключей считаются тем же `rest.index`). Гейты и тесты не
ослабляются: правки существующих тестов — по мандату ANSWER-1, каждая строже
прежней (основание во входе, дополнительное утверждение). Откат — revert
merge-коммита.

Проверено в шаге:
- `plank-run` (AC-9): 1 passed. Перечень мест требования 7 после правки — все с
  основанием: `fsm.py` — отказ гейта SPEC при `fail` и отказ approve без ANSWER
  (ключ из константы + `"<основание>"`); `auto.py` — подсказка `spec_gate` при
  `fail` и подсказка потолка ожидания зоны; `config.py` —
  `ESCALATED_ROLE_STEP_HINT`, `AUTO_STOP_ZONE_WAIT`; `doctor/hung_test_watchdog.py`
  — `zone-release <id> --reason "<основание>"` без `artel.py`; справка `artel.py` —
  абзац аудита SPEC, строка `approve`, строка `zone-release`, абзац ожидания зоны,
  абзац ANSWER, абзац `--no-answer`; `docs/operator-session.md` — абзацы о
  `--no-answer`/`--accept-audit-fail` (~258) и `zone-release` (~321), оба называют
  журнал.
- Тесты затронутых модулей (15 файлов: правленые по требованию 9, новые AC-1–4/8,
  файлы «только чтения» SPEC) — 266 passed; плюс `test_auto_cycle.py`,
  `test_01m4jc5b3tyfcvy51rkz1am1vf_zone_queue_start.py`, `test_doctor*.py` — 277 passed.
- `guard.assertion_changes`/`weakened_helpers` по семи правленым файлам тестов
  относительно main: находки только у
  `ApproveArgsTest::test_sha_is_kept_next_to_no_answer_flag` и
  `AutoStopVerdictTest::test_gate_stop_names_fail_verdict_and_the_flag` — обе в
  мандате ANSWER-1; строки «Ловит мутацию» на месте у всех изменённых функций.
- Карта `docs/codebase-map.md` регенерирована.

## Риски
- Справка `artel.py`: строка продолжения с отступом ровно в два пробела в блоке
  «Команды:» читается как новая команда (SPEC, материал 4) — проверяется
  `tests/test_01m5m0kqpv0fj9nsmdcq3xb76w_help_registry.py`.

## Предложения системе
- Нет команды пульта для локальной сверки правленых тестов с рубежом неослабления
  (`guard.assertion_changes`/`weakened_helpers` против main) до сдачи шага —
  пришлось писать временный сценарий в каталоге документов и убирать `task-rm`;
  кандидат — флаг `preflight` для роли developer.
- `python3 -m pytest -n 4` в рабочей копии роли валит всех воркеров xdist («node
  down: Not properly terminated») — затронутые модули прогоняются только
  последовательно (~7,5 мин на 15 файлов).
