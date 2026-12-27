---
task: 01MATGD13C8X7D7BW7ZC8AVFZE
type: answer
author_role: operator
status: ready
schema_version: 2
---

# ANSWER-13: ответ Оператора

## Ответы

Оператор разрешил один шаг разработчика по всему пакету регрессий CI 52075342861. Исправить только реализацию в согласованных зонах, актуализировать PLAN по правилам роли. SPEC, приложение PLAN, тесты, пороги, проверки и права не менять. Ограниченный остаток бюджета, работать адресно. Общий прогон и независимую матрицу повторит сессия. Прошлые 2310 проверок и 6 мутаций на 4163cbb прошли, но старые контракты нарушены.

Все 16 отказов воспроизведены на 4163cbb и до правки AC-10 на 357ca071, те же 13 тестов проходят на main 89adfdb. Ориентиры для одного исправления без подавления ошибок, распознавания тестов и обходов.

1. catalog.cmd_status выдаёт ID отдельной строкой второй раз. Сохранить одну строку на задачу с прежними токенами и зоной, JSON review_checkpoint= в ней. Сохранить AC-13 и разбор JSON.
2. approve/auto, четыре прямых вызова не дошли до lease. refuse_opened читает всю историю на раннем входе, TypeError в store.review_facts:2475. До захвата достаточно точного запроса наличия открытого пересмотра в store по task_id через имеющееся соединение, полный разбор только при необходимости. Сохранить ноль захватов и побочных эффектов при opened, повторную проверку перед процессом. Не переносить защиту за захват.
3. cmd_reject напрямую открывает БД до run_task_command, два нарушения делегирования. Обработать причину через штатную обвязку под lease, не потерять повтор и не дублировать записи.
4. runner ранний refuse -> hold -> snapshot -> evidence запускает git даже без истории. Устранить лишние обращения Git в штатном пути, при неподдерживаемом проекте и недоступном провайдере. Отделить вычисление запрета от чтения версий. Сохранить запрет при неполной истории, контроль версий, записи вердикта и проверки на всех входах.
5. Для done без роли восстановить прежнее сообщение «в состоянии done агент не запускается», без ложной неполной истории и без выдачи.
6. review_checkpoint.py:67 и прочие места — использовать единый источник fsm.TERMINAL_STATES, учесть цикл импортов.

Самопроверка по списку ниже, плюс относящиеся к изменениям закреплённые проверки по инструкции роли. Не запускать параллельные тяжёлые прогоны. Зафиксировать фактические результаты и остаточные риски. Не заявлять зелёный CI до проверки нового SHA.

tests/test_01m3xtf5506gf43hd51ece230t_role_refusal.py::DirectCallsTest::test_ac7_direct_calls_are_not_refused
tests/test_catalog_status_log.py::CmdStatusTokensTest::test_status_counts_a_step_written_by_both_carriers_once
tests/test_catalog_status_log.py::CmdStatusTokensTest::test_status_counts_tokens_of_a_journal_without_a_breakdown
tests/test_catalog_status_log.py::CmdStatusTokensTest::test_status_shows_a_dash_for_a_task_without_token_records
tests/test_catalog_status_log.py::CmdStatusTokensTest::test_status_shows_the_total_token_count_of_the_task
tests/test_01m5mhvrs39cdp5v4hbwy4k7wk_run_task_command.py::CommandsDelegateTest::test_ac4_commands_delegate_wrapping_to_run_task_command
tests/test_01m5tb6vdvv6am8dwpgvqe8cdw_terminal_literal_guard.py::test_ac16_no_terminal_literal_outside_fsm_and_sentinel_catches_one
tests/test_catalog_zone_overlap.py::ZoneForecastSuffixTest::test_status_line_carries_the_suffix
tests/test_review_package.py::CmdRunReviewPackageTest::test_developer_step_has_no_package
tests/test_runner_cli_journal.py::test_ac4_role_provider_sequence_with_unavailable_codex
tests/test_01m5w27cy7k7nr9347nkd8f0nx_unsupported_project.py::test_ac3_run_refuses_before_agent_and_git[gitlab]
tests/test_lease_run_task_command.py::CommandsLintTest::test_commands_delegate_to_run_task_command
tests/test_analyst_role.py::RunWithoutAgentTest::test_other_roleless_state_keeps_the_old_generic_message
