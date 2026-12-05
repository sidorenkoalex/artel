---
task: 01M92NG6FTM7C8RTYMY12TZZMH
type: review
author_role: reviewer
status: approved
iteration: 1
schema_version: 5
---

# REVIEW: основание обязательно для `approve --accept-audit-fail`, `approve --no-answer` и `zone-release`

## Фаза A: план
Таблица покрытия PLAN полна (требования 1–10 → шаги 1–3), шаги размера MR,
подход повторяет образцы `--accept-red` и `_reason_arg`. «Влияние на систему»
совпадает с diff: 7 файлов кода и документа + 9 файлов тестов из зоны SPEC, вне
зоны ничего (кроме сгенерированной `docs/codebase-map.md`). Откат — revert.

## Соответствие SPEC

| Требование | Вердикт | Комментарий |
|---|---|---|
| 1 | OK | `orchestrator/artel.py::_approve_reason_flag` — отказ, если ключ последний, значение пустое, пробельное или начинается с `--`; текст `artel.py approve <id> --accept-audit-fail "<основание>"`. Отказ в диспетчере, до `fsm.cmd_approve` |
| 2 | OK | то же для `--no-answer` |
| 3 | OK | `_approve_reason_flag_index` берёт первое вхождение, которое не стоит значением ключей `--accept-red`/`--fixes-main`/`--during-canary`/`--note`. Позиции попадают в `_approve_reason_indices`, а через него — в `_approve_sha_arg` и `_approve_bool_flag`. Закрытые имена сохранены. Пробой проверены `--note --no-answer H` (→ sha H, ключа нет) и пары ключей вокруг sha |
| 4 | OK | `fsm.cmd_approve`/`_cmd_approve`/`_approve_spec_gate`/`_approve_escalated` — `str \| None`, проверки только по истинности, строковых методов у значения нет |
| 5 | OK | `fsm.py:1572` (`ACCEPTED_FAIL_ACTION`) и `fsm.py:1887` (`ESCALATION_CLEARED_WITHOUT_ANSWER_ACTION`, после текста эскалации) — `основание: <текст>`. Другие ветки не тронуты |
| 6 | OK | `zone_lock.cmd_zone_release(task_id, reason=None)` — отказ первым действием, до БД; та же запись `RELEASE_ACTION` со словами «осознанный риск» и строкой основания; диспетчер передаёт `_reason_arg(rest)` |
| 7 | OK | все места есть (grep по `orchestrator/` и `docs/operator-session.md`); `fsm.py:1953/1961` — отказы по состоянию, ввод в них не предлагается. Планка AC-9 зелёная |
| 8 | OK | прочие ключи, `ci-rerun`, `kill`, `amend-tests` и читатели `RELEASE_ACTION` не тронуты |
| 9 | OK | diff каждой функции перечня сверен с описанием её правки (см. ниже) |
| 10 | OK | других тестов в diff нет |

Сверка функций требования 9 (по указанию Оператора и ANSWER-1 п.3):
- `test_sha_is_kept_next_to_no_answer_flag`: основание добавлено в оба списка, `assertTrue` заменён на `assertEqual(основание)`, утверждение о sha прежнее;
- `test_flag_on_escalation_without_marker_writes_no_cleared_record`, `test_ac5_…`, `test_ac7_…`: изменён только вход;
- `test_ac4_no_answer_flag_returns_…`: вход и новое `assertTrue` об основании в записи `noted`, прежние утверждения на месте;
- две функции `AdviceAfterMarkedEscalationTest::test_ac8_…`: отдельный `assertIn(f'{NO_ANSWER_FLAG} "<основание>"')` — форма, разрешённая ANSWER-1 п.2; прежние утверждения не тронуты;
- три функции `AcceptAuditFailTest::test_ac20_…`: основание после `FLAG` во всех вызовах с ключом, в двух — добавлено утверждение «основание в записи operator с `fail`»; проверки отказа «не совпадает» и отказа без ключа прежние;
- четыре функции `ZoneLockTest`, помощники `ZoneWaitSandbox.interrupted_wait`, `Pult.release_zone`, вызов в `StartRefusalAfterExitTest`, `AutoStopVerdictTest` — изменено ровно то, что описано в SPEC. `assertNotIn` при `pass` на месте.

Новые тесты: в AC-1 вызов привязан к подписи через `inspect.signature().bind`. AC-2 проверяет 8 случаев с пустой записью вызова. В AC-3 подмена с подписью `(task_id, reason=None)`. В AC-4 первая проверка — по подписи, ожидание зоны до вызовов подтверждено явно. AC-8 подставляет два id. У всех есть «Ловит мутацию» с наблюдаемым расхождением и «Группа: долгоживущий»; у планки AC-9 — «Группа: разовый», AC-5…7 помечены `ci` с ключевыми словами.

## Замечания

Нет замечаний уровня blocker, major или minor.

Наблюдение без замечания: `docs/operator-session.md:330` — строка абзаца о `zone-release` после правки не перенесена по ширине (около 140 символов). Это косметика, на рендер Markdown не влияет.

## Реестр замечаний

| id | статус | файл/строка | суть | последствие | решение |
|---|---|---|---|---|---|

## Вердикт
approved

## Проверено исполнением
- `artel.py plank-run 01M92NG6FTM7C8RTYMY12TZZMH`: `test_ac9_hints_offer_reason.py` — 1 passed, код выхода pytest 0.
- `python3 -m pytest -q -p no:cacheprovider tests/test_artel.py tests/test_config.py tests/test_zone_lock.py tests/test_approve_no_answer_units.py tests/test_spec_audit_gate.py`: 55 passed, 12 subtests passed.
- `python3 -m pytest -q -p no:cacheprovider tests/test_01m44enw1b73z80pr73hp1c9cg_answer_args_no_answer.py tests/test_01m4mqagrwmwr0gfdm9086p3td_spec_audit_flow.py -k "NoAnswer or Advice or AcceptAuditFail"`: 8 passed, 7 subtests passed.
- Пробный разбор `artel._approve_sha_arg`/`_approve_no_answer_arg`/`_approve_accept_audit_fail_arg`:
  - `[T, --no-answer, --accept-red]` → отказ с синтаксисом `--no-answer`;
  - `[T, --note, --no-answer, H]` → sha H, ключ `None`;
  - `[T, --no-answer, r, --accept-audit-fail, q, H]` → H, r, q;
  - `[T, H, --accept-red, x, --no-answer, r]` → H, r, `None`.
- `grep` по `orchestrator/` и `docs/operator-session.md` на `--no-answer|--accept-audit-fail|zone-release |NO_ANSWER_FLAG|ACCEPT_FAIL_FLAG`: все места, где ключ предлагается к вводу, идут с основанием.
- Временную мутацию AC-1 (`rest.index`) запустить не удалось: составную команду правки отклонил клиент. Вместо неё разобрал по коду: при `rest.index` случай 3 отдаёт `H` основанием `--accept-audit-fail`, и sha становится `None` — тест покраснеет.
- CI коммита a8a48a90 зелёный (21 проверка, по пакету).

## Предложения системе
- Приём «временная мутация» скила review-checklist требует править код и откатывать правку. Составную команду (копия, правка, прогон, возврат) клиент роли отклоняет как требующую подтверждения. Нужна команда пульта (вроде `mutation-run <id> <файл> <патч> <тесты>`), иначе приём на практике не исполняется.
