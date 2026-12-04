---
task: 01M8Y1F3H4E1WSP8RGMMP0NA8V
type: answer
author_role: operator
status: ready
schema_version: 2
---

# ANSWER-1: ответ Оператора

## Ответы

Эскалация 21:44Z — сбой связи (ENOTFOUND), не вопрос к SPEC. Перечень краснеющих тестов по решению гейта №2.1 собран вне шага роли — прогоном полного набора `tests/` с моделью проверки; он ниже целиком.

Что сделать (аналитику):
1. Полный набор `tests/` заново НЕ прогонять: прогон занимает около 25 минут и уже дважды обрывал шаг по пределу времени. Перечень ниже — результат такого прогона на пине cba6a881. Допустимо прогнать только файлы перечня (с моделью и без) для сверки.
2. Внести в SPEC требование «приспособление существующих тестов» по решению №2.1: каждый тест обоих разделов ниже (краснеющие и «отказ модели при зелёном тесте») — с одним способом без изменения утверждений (подмена `manual_check.approve_refuses` → `False` в общей песочнице или подготовке стенда файла; либо планка/SPEC стенда, при которых проверка законно пропускает). Тесты второго раздела — обязательно: без приспособления их путь молча перестаёт исполняться.
3. Зоны SPEC — файлы перечня и общие песочницы (`tests/sandbox.py`, `tests/merge_outcome_sandbox.py`), вместо прежнего списка решения №2.1 (тот был выборкой аудита).
4. `tests/test_invariants.py` в перечне нет — модель его не краснит; если реализация всё же краснит его тесты — эскалация с перечнем (правка только Оператором).
5. Главная причина отказа модели — «SPEC.md не прочитан» (84 из 96 вызовов): стенды тестов не кладут SPEC в артефактную ветку. Учесть при выборе способа приспособления.
6. Остальные отклонения аудита третьей редакции (AC-12/AC-13 и неназванное устройство подмены; исключение пустой планки по `guard.requires_ac_markup`, а не только `skip_tests`; номер строки стенда 520) — исправить в той же редакции.

Прогон: полный набор tests/ на пине cba6a88139b8ed9ddaa1eb3ad4253af592da876b, рабочая копия клона, 8 процессов, 04.12.2026; модель проверки по решениям гейта SPEC №1.1, №2.3, №2.4 — худший случай (отметок нет), чтение планки закрыто на отказ, исключение — `not guard.requires_ac_markup(meta)`; обёртка `fsm._approve_acceptance` и `fsm._approve_merge_gate` до исходного обработчика.
Итог прогона pytest: 81 failed, 11995 passed; в сводке провалов 75 различных идентификаторов. Из них 72 (16 файлов) — тест вызвал approve и модель отказала; 3 в `tests/test_01m4nz5w9ztkgtw7dgzqgmp2gp_two_sided_observation.py` падают и без модели (проверено отдельным прогоном: окружение рабочей копии), к задаче не относятся.

## Краснеющие тесты (по файлам)

### tests/test_01m5xzskk8gzteca2kwafhe029_ci_full_suite.py — 17
- `test_ac11_both_needs_both_sources_green[green-unknown-unknown]` — отказ модели: acceptance: SPEC.md не прочитан
- `test_ac11_both_needs_both_sources_green[red-unknown-unknown]` — отказ модели: acceptance: SPEC.md не прочитан
- `test_ac7_red_ci_job_is_honest_red_accepted_by_flag[failed-error]` — отказ модели: acceptance: SPEC.md не прочитан
- `test_ac7_red_ci_job_is_honest_red_accepted_by_flag[failed-failed]` — отказ модели: acceptance: SPEC.md не прочитан
- `test_ac7_red_ci_job_is_honest_red_accepted_by_flag[success-error]` — отказ модели: acceptance: SPEC.md не прочитан
- `test_ac7_red_ci_job_is_honest_red_accepted_by_flag[success-failed]` — отказ модели: acceptance: SPEC.md не прочитан
- `test_ac8_unknown_ci_job_refused_by_flag_and_autogate[allow_failure]` — отказ модели: acceptance: SPEC.md не прочитан
- `test_ac8_unknown_ci_job_refused_by_flag_and_autogate[canceled_clean]` — отказ модели: acceptance: SPEC.md не прочитан
- `test_ac8_unknown_ci_job_refused_by_flag_and_autogate[canceled_failed]` — отказ модели: acceptance: SPEC.md не прочитан
- `test_ac8_unknown_ci_job_refused_by_flag_and_autogate[failed_clean]` — отказ модели: acceptance: SPEC.md не прочитан
- `test_ac8_unknown_ci_job_refused_by_flag_and_autogate[failed_no_report]` — отказ модели: acceptance: SPEC.md не прочитан
- `test_ac8_unknown_ci_job_refused_by_flag_and_autogate[manual]` — отказ модели: acceptance: SPEC.md не прочитан
- `test_ac8_unknown_ci_job_refused_by_flag_and_autogate[no_job]` — отказ модели: acceptance: SPEC.md не прочитан
- `test_ac8_unknown_ci_job_refused_by_flag_and_autogate[report_empty]` — отказ модели: acceptance: SPEC.md не прочитан
- `test_ac8_unknown_ci_job_refused_by_flag_and_autogate[report_none]` — отказ модели: acceptance: SPEC.md не прочитан
- `test_ac8_unknown_ci_job_refused_by_flag_and_autogate[running]` — отказ модели: acceptance: SPEC.md не прочитан
- `test_ac8_unknown_ci_job_refused_by_flag_and_autogate[skipped]` — отказ модели: acceptance: SPEC.md не прочитан

### tests/test_01m3sf7dpfgez7vyeggxgtx49e_main_ci.py — 9
- `MergeGuardAfterSnapshotTest::test_ac1_clean_snapshot_merges_as_before` — отказ модели: merge_gate: SPEC.md не прочитан
- `MergeGuardAfterSnapshotTest::test_ac1_guard_violation_after_snapshot_refuses_before_push` — отказ модели: merge_gate: SPEC.md не прочитан
- `MergeGuardAfterSnapshotTest::test_ac1_guard_warnings_do_not_stop_merge` — отказ модели: merge_gate: SPEC.md не прочитан
- `MergeWaitsForMainCiTest::test_ac4_green_after_running_is_reported_green` — отказ модели: merge_gate: SPEC.md не прочитан
- `MergeWaitsForMainCiTest::test_ac4_red_is_reported_with_failed_checks` — отказ модели: merge_gate: SPEC.md не прочитан
- `MergeWaitsForMainCiTest::test_ac4_unfinished_ci_is_reported_after_15_to_20_minutes` — отказ модели: merge_gate: SPEC.md не прочитан
- `NextMergeRefusedOnRedMainTest::test_ac5_fixes_main_lifts_the_check_only_for_named_task` — отказ модели: merge_gate: SPEC.md не прочитан
- `NextMergeRefusedOnRedMainTest::test_ac5_red_main_refuses_next_merge` — отказ модели: merge_gate: SPEC.md не прочитан
- `RedMergeThenDocCommitTest::test_ac6_red_merge_then_doc_commit_keeps_main_red` — отказ модели: merge_gate: SPEC.md не прочитан

### tests/test_01m6trm2ekzjv2fxp6c5yne9fc_main_ci_wait.py — 9
- `test_ac1_after_merge_reads_new_head_once_without_pause` — отказ модели: merge_gate: SPEC.md не прочитан
- `test_ac2_next_merge_waits_running_main_until_green` — отказ модели: merge_gate: SPEC.md не прочитан
- `test_ac3_running_then_red_main_refuses_merge` — отказ модели: merge_gate: SPEC.md не прочитан
- `test_ac4_running_main_past_limit_refuses_counted_from_wait_start` — отказ модели: merge_gate: SPEC.md не прочитан
- `test_ac5_fixes_main_skips_waiting_and_records_reason` — отказ модели: merge_gate: SPEC.md не прочитан
- `test_ac6_unknown_main_passes_without_wait` — отказ модели: merge_gate: SPEC.md не прочитан
- `test_ac7_wait_moves_from_after_merge_to_next_merge` — отказ модели: merge_gate: SPEC.md не прочитан
- `test_ac8_gh_failure_during_wait_passes_at_once` — отказ модели: merge_gate: SPEC.md не прочитан
- `test_ac9_docs_ref_synced_when_main_wait_polls` — отказ модели: merge_gate: SPEC.md не прочитан

### tests/test_approve_acceptance_full_suite.py — 6
- `ApproveAcceptRedFlagTest::test_flag_is_not_needed_and_not_recorded_on_a_green_suite` — отказ модели: acceptance: SPEC.md не прочитан
- `ApproveAcceptRedFlagTest::test_flag_with_reason_passes_and_journals_the_reason` — отказ модели: acceptance: SPEC.md не прочитан
- `ApproveRedFullSuiteTest::test_green_suite_passes_to_merge_gate` — отказ модели: acceptance: SPEC.md не прочитан
- `ApproveRedFullSuiteTest::test_red_suite_refuses_and_keeps_the_task_in_acceptance` — отказ модели: acceptance: SPEC.md не прочитан
- `ApproveRedFullSuiteTest::test_refusal_names_the_flag_as_the_way_out` — отказ модели: acceptance: SPEC.md не прочитан
- `ApproveWithoutWorktreeTest::test_missing_worktree_skips_the_run_with_a_named_record` — отказ модели: acceptance: SPEC.md не прочитан

### tests/test_merge_outcome_module.py — 6
- `test_ac14_test_profile_and_multi_component_keep_prior_results` — отказ модели: merge_gate: планка пуста
- `test_ac2_finding_without_mandate_escalates_merge` — отказ модели: merge_gate: планка пуста
- `test_ac3_prepare_failures_keep_merge_gate_without_push` — отказ модели: merge_gate: планка пуста
- `test_ac7_base_is_merge_base_with_fetched_main_not_diff_base` — отказ модели: merge_gate: планка пуста
- `test_ac7_canary_from_db_and_in_dev_base_is_diff_base` — отказ модели: merge_gate: планка пуста
- `test_ac7_doc_only_lag_runs_gate_with_merge_base` — отказ модели: merge_gate: планка пуста

### tests/test_01m4begqavvwchfcw6bebb0xvt_ci_acceptance.py — 5
- `CiAcceptanceTest::test_ac1_matching_green_ci_skips_local_suite` — отказ модели: acceptance: SPEC.md не прочитан
- `CiAcceptanceTest::test_ac2_accepted_ci_is_recorded_on_transition_and_card` — отказ модели: acceptance: SPEC.md не прочитан
- `CiAcceptanceTest::test_ac3_different_tree_runs_local_suite_with_one_line_reason` — отказ модели: acceptance: SPEC.md не прочитан
- `CiAcceptanceTest::test_ac5_ci_no_answer_runs_local_suite_with_reason` — отказ модели: acceptance: SPEC.md не прочитан
- `CiAcceptanceTest::test_ac6_fresh_suite_always_runs_locally` — отказ модели: acceptance: SPEC.md не прочитан

### tests/test_01m44ep0d47f498tee08mngbyt_merge_gate_merge_after.py — 4
- `MergeGateDoneDependenciesTest::test_ac8_done_dependencies_merge_through_busy_window` — отказ модели: merge_gate: планка пуста
- `MergeGateDoneDependenciesTest::test_ac8_without_field_merges_as_before` — отказ модели: merge_gate: планка пуста
- `MergeGateKilledDependencyTest::test_ac7_killed_dependency_names_mandate_channel` — отказ модели: merge_gate: планка пуста
- `MergeGateUnfinishedDependencyTest::test_ac6_unfinished_dependency_refuses_before_merge_window` — отказ модели: merge_gate: планка пуста

### tests/test_01m48wt5x7zc7332drh85vy19d_suite_reuse.py — 4
- `ApproveReuseTest::test_ac11_fresh_flag_replaces_saved_result` — отказ модели: acceptance: SPEC.md не прочитан
- `ApproveReuseTest::test_ac1_approve_reuses_autogate_failure` — отказ модели: acceptance: SPEC.md не прочитан
- `ApproveReuseTest::test_ac2_approve_refusal_names_original_result` — отказ модели: acceptance: SPEC.md не прочитан
- `ApproveReuseTest::test_ac3_accept_red_uses_same_failure_and_records_reason` — отказ модели: acceptance: SPEC.md не прочитан

### tests/test_01m8sy8bhp1ze2mdbvdpczab82_merge_gate.py — 3
- `test_ac4_merge_gate_follows_main_line_status[finished_failure-red]` — отказ модели: merge_gate: SPEC.md не прочитан
- `test_ac4_merge_gate_follows_main_line_status[finished_success-green]` — отказ модели: merge_gate: SPEC.md не прочитан
- `test_ac4_merge_gate_follows_main_line_status[unfinished-running]` — отказ модели: merge_gate: SPEC.md не прочитан

### tests/test_01m409ynswacnfknje2x263zsd_project_docs_ref.py — 2
- `ArtelOutcomesKeptTest::test_ac9_artel_unsynced_ref_refused_by_merge_gate_kill_and_doctor` — отказ модели: merge_gate: SPEC.md не прочитан
- `MergeGateReadsProjectTest::test_ac6_project_ref_unsynced_refuses_merge_gate` — отказ модели: merge_gate: SPEC.md не прочитан

### tests/test_01m8q3y2vwrmr3qrsp3rkvebe4_manifest_boundaries.py — 2
- `test_ac4_changed_function_refused_at_every_boundary[\u0443\u0434\u0430\u043b\u0435\u043d\u0430 \u0444\u0443\u043d\u043a\u0446\u0438\u044f-expected1]` — отказ модели: acceptance: долгоживущие не прочитаны
- `test_ac4_changed_function_refused_at_every_boundary[\u0443\u0434\u0430\u043b\u0451\u043d \u0444\u0430\u0439\u043b-expected2]` — отказ модели: acceptance: долгоживущие не прочитаны

### tests/test_01m45fjvgqt1k0p8hdexzx6hs7_profile_refusals.py — 1
- `UnresolvedContextTest::test_ac9_merge_approve_refused_context_unresolved` — отказ модели: merge_gate: SPEC.md не прочитан

### tests/test_01m4beg0003ch0qa1gy0pxat03_canary_suite_skip.py — 1
- `AutogateSkipTest::test_ac3_disabled_flag_runs_suite_on_ordinary_path` — отказ модели: acceptance: SPEC.md не прочитан

### tests/test_01m8mjwnehmjxq8gk74qwf2ndb_unsynced_kill.py — 1
- `test_ac5_merge_gate_still_refuses_unsynced_ref` — отказ модели: merge_gate: SPEC.md не прочитан

### tests/test_branch_freshness_gate.py — 1
- `BranchFreshnessGateTest::test_approve_refuses_when_spec_read_fails_after_missing_plank` — отказ модели: acceptance: SPEC.md не прочитан

### tests/test_suite_lock.py — 1
- `ApproveNotStartedTest::test_accept_red_does_not_pass_a_run_that_never_started` — отказ модели: acceptance: SPEC.md не прочитан

## Отказ модели при зелёном тесте — проверить, не маскирует ли новая проверка прежний путь

Тест ждал отказа approve по своей причине, а получил отказ новой проверки раньше — утверждение держится, но путь, ради которого тест написан, может не исполняться. Каждый — в перечень приспособления тем же способом, иначе тест молча слабеет.

- `tests/test_01m409ynswacnfknje2x263zsd_project_docs_ref.py::MergeGateReadsProjectTest::test_ac6_pult_ref_state_does_not_decide_merge_gate` — merge_gate: SPEC.md не прочитан
- `tests/test_01m409ynswacnfknje2x263zsd_project_docs_ref.py::NoFixationRepoTest::test_ac1_no_path_creates_fixation_repo_of_project` — merge_gate: SPEC.md не прочитан
- `tests/test_01m484rnv3qbdy3b0m16j916zp_external_flow.py::RemoteAndBaseResolutionTest::test_ac7_unreadable_entry_pull_and_merge_do_not_touch_pult_origin` — merge_gate: SPEC.md не прочитан
- `tests/test_01m4begqavvwchfcw6bebb0xvt_ci_acceptance.py::CiAcceptanceTest::test_ac4_bad_ci_or_stale_branch_runs_local_suite` — acceptance: SPEC.md не прочитан
- `tests/test_01m4m67sgneymn9f1c7xvx24xe_merge_closing.py::ArtelMergeTest::test_ac11_unreadable_docs_ref_refuses` — merge_gate: SPEC.md не прочитан
- `tests/test_01m5c6qa6s3ry9ps4h9zj58wq0_canary_window.py::CanaryWindowTest::test_ac12_external_task_and_other_set_do_not_hold_merge` — merge_gate: SPEC.md не прочитан
- `tests/test_01m5xzskk8gzteca2kwafhe029_ci_full_suite.py::test_ac12_ci_mode_never_runs_local_suite[green]` — acceptance: SPEC.md не прочитан
- `tests/test_01m5xzskk8gzteca2kwafhe029_ci_full_suite.py::test_ac12_ci_mode_never_runs_local_suite[red]` — acceptance: SPEC.md не прочитан
- `tests/test_01m5xzskk8gzteca2kwafhe029_ci_full_suite.py::test_ac12_ci_mode_never_runs_local_suite[unknown]` — acceptance: SPEC.md не прочитан
- `tests/test_01m6ezxvfg405y1btfdsgbks8e_pair_support.py::test_ac2_github_target_human_actions_refuse[approve]` — merge_gate: SPEC.md не прочитан
- `tests/test_01m6n7cykdamakenx60cbk7vqx_pair_open.py::test_ac1_github_people_actions_not_refused_without_gh_and_network[approve]` — merge_gate: SPEC.md не прочитан
- `tests/test_merge_after_module.py::test_ac3_merge_gate_of_dependent_does_not_refuse_on_parent` — merge_gate: SPEC.md не прочитан

## Причины отказа модели (все вызовы)

- merge_gate: SPEC.md не прочитан — 42
- acceptance: SPEC.md не прочитан — 42
- merge_gate: планка пуста — 10
- acceptance: долгоживущие не прочитаны — 2
