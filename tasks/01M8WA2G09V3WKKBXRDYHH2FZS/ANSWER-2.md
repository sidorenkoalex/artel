---
task: 01M8WA2G09V3WKKBXRDYHH2FZS
type: answer
author_role: operator
status: ready
schema_version: 2
---

# ANSWER-2: ответ Оператора

## Ответы

Основание: находка CR-2026-12-02-16 ревизии 02.12, ТЗ `TZ-CR16-push-hook-refusal.md`, требование 9 SPEC; ответ ANSWER-1 п.1 (канал — мандат на гейте SPEC); правило ADR-0033, поправка 02.12.2026, А7а. Права этапа: слово Оператора «даю права волны g этой сесии и всем вложенным» (02.12, в сессии анализа), подтверждено в сессии заведения «Да, обеим» (02.12); вид утверждений прежний, каждая строка матрицы — «свойство сохраняется». Этот ответ несёт только мандат тестов.

1. Что разрешено. Смена ожидаемых значений при том же виде утверждения ровно под требования 1–4 SPEC (отказ серверного хука получает причину «отказ серверной проверки» и свой совет):
   - `tests/test_01m5rwnjezt6ya2vp7jk6f3rxs_one_push_per_command.py::test_rejected_origin_one_failure_per_command_then_success`, строка 346: `startswith(artifact_branch.PUSH_REASON_NON_FAST_FORWARD)` → `startswith(artifact_branch.PUSH_REASON_HOOK)`; строка 347: `endswith("— свести merge-коммитом")` → `endswith(artifact_branch.PUSH_HOOK_ADVICE)`; докстринг (строки 334–335) — только слова о прежнем тексте отказа;
   - `tests/test_artifact_branch_server_retry.py::AttemptPushRetryTest::test_server_then_other_reason_stops_retry`, строка 120: `assertEqual(reason, artifact_branch.PUSH_REASON_NON_FAST_FORWARD)` → `assertEqual(reason, artifact_branch.PUSH_REASON_HOOK)`; докстринг (строки 111–112) — только название причины последнего ответа.

2. Что не разрешено. Прочие утверждения обеих функций (одна запись отказа на команду, одна запись успеха после снятия хука, отсутствие недосланных; число попыток и пауз — строки 121–123), помощники, фикстуры, имена функций, строки «Ловит мутацию». Прочие тесты отправки документов (`tests/test_artifact_branch_push.py`, остальные классы `tests/test_artifact_branch_server_retry.py`) не трогаются.

## Мандат

Ослабление тестов разрешено: tests/test_01m5rwnjezt6ya2vp7jk6f3rxs_one_push_per_command.py::test_rejected_origin_one_failure_per_command_then_success, tests/test_artifact_branch_server_retry.py::AttemptPushRetryTest::test_server_then_other_reason_stops_retry

## Матрица неослабления

| Что меняется | Какое свойство сейчас держит (тест, гейт, лимит, проверка — файл:строка) | Остаётся ли свойство после изменения | Чем покрыто после (тест файл:строка) или «не покрыто» | Решение |
|---|---|---|---|---|
| tests/test_01m5rwnjezt6ya2vp7jk6f3rxs_one_push_per_command.py::test_rejected_origin_one_failure_per_command_then_success (строка 346) — ожидаемая причина записи отказа | отказ настоящего хука pre-receive записан в журнал с классифицированной причиной | да — причина проверяется на настоящем хуке тем же утверждением, ожидается «отказ серверной проверки» | tests/test_01m5rwnjezt6ya2vp7jk6f3rxs_one_push_per_command.py::test_rejected_origin_one_failure_per_command_then_success с новым значением; AC-1 и AC-3 нового файла tests/test_artifact_branch.py | ок |
| tests/test_01m5rwnjezt6ya2vp7jk6f3rxs_one_push_per_command.py::test_rejected_origin_one_failure_per_command_then_success (строка 347) — ожидаемое окончание текста записи | запись отказа несёт совет Оператору | да — совет проверяется окончанием текста, теперь `PUSH_HOOK_ADVICE`; совет «свести merge-коммитом» для настоящего расхождения истории держит tests/test_artifact_branch_push.py без изменений | tests/test_01m5rwnjezt6ya2vp7jk6f3rxs_one_push_per_command.py::test_rejected_origin_one_failure_per_command_then_success; tests/test_artifact_branch_push.py::PushNonFastForwardTest::test_journals_both_sha_direction_and_the_merge_hint; AC-6 нового файла | ок |
| tests/test_artifact_branch_server_retry.py::AttemptPushRetryTest::test_server_then_other_reason_stops_retry (строка 120) — ожидаемая причина последнего ответа | повтор «сервер» прекращается на ответе другой причины (строки 110–123) | да — тот же `assertEqual` с точным значением, число попыток и пауз прежнее | tests/test_artifact_branch_server_retry.py::AttemptPushRetryTest::test_server_then_other_reason_stops_retry с новым значением; AC-1 нового файла tests/test_artifact_branch.py | ок |
| докстринги обеих функций (строки 334–335 и 111–112) | описание теста, проверок не несёт | да | tests/test_01m5rwnjezt6ya2vp7jk6f3rxs_one_push_per_command.py::test_rejected_origin_one_failure_per_command_then_success, tests/test_artifact_branch_server_retry.py::AttemptPushRetryTest::test_server_then_other_reason_stops_retry — утверждения без изменений сверх строк 346–347 и 120 | ок |

Независимая проверка: второй аудит SPEC задачи (SPEC-AUDIT.md, spec_sha 81ec3e34, вердикт concerns) сверил с кодом обе функции требования 9 и прочие тесты с настоящим хуком: свойство «остаётся» во всех строках, совет и пара sha при non-fast-forward покрыты tests/test_artifact_branch_push.py:161–176 без изменений; замечание — только отсутствие строки мандата (М-1), которую несёт этот ответ.
