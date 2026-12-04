"""Перечни 1 и 2 требования 7 SPEC — тесты, приспосабливаемые к новой
проверке `approve` (ANSWER-1 от 04.12, прогон на пине cba6a881).

Идентификатор — узел pytest от корня рабочей копии; параметры с кириллицей
записаны так, как их печатает pytest (`\\uXXXX`).
"""

CLOSING = "tests/test_01m4m67sgneymn9f1c7xvx24xe_merge_closing.py"
AC2_CLOSING = (f"{CLOSING}::ArtelMergeTest::"
               "test_ac2_closing_retro_carries_outcome_cost_and_counters")
AC11_CLOSING = f"{CLOSING}::ArtelMergeTest::test_ac11_unreadable_docs_ref_refuses"

_CI_FULL = "tests/test_01m5xzskk8gzteca2kwafhe029_ci_full_suite.py"
_MAIN_CI = "tests/test_01m3sf7dpfgez7vyeggxgtx49e_main_ci.py"
_MAIN_CI_WAIT = "tests/test_01m6trm2ekzjv2fxp6c5yne9fc_main_ci_wait.py"
_FULL_SUITE = "tests/test_approve_acceptance_full_suite.py"
_OUTCOME = "tests/test_merge_outcome_module.py"
_CI_ACC = "tests/test_01m4begqavvwchfcw6bebb0xvt_ci_acceptance.py"
_MERGE_AFTER = "tests/test_01m44ep0d47f498tee08mngbyt_merge_gate_merge_after.py"
_REUSE = "tests/test_01m48wt5x7zc7332drh85vy19d_suite_reuse.py"
_SY8 = "tests/test_01m8sy8bhp1ze2mdbvdpczab82_merge_gate.py"
_DOCS_REF = "tests/test_01m409ynswacnfknje2x263zsd_project_docs_ref.py"
_MANIFEST = "tests/test_01m8q3y2vwrmr3qrsp3rkvebe4_manifest_boundaries.py"

LIST1 = (
    *(f"{_CI_FULL}::test_ac11_both_needs_both_sources_green[{v}]"
      for v in ("green-unknown-unknown", "red-unknown-unknown")),
    *(f"{_CI_FULL}::test_ac7_red_ci_job_is_honest_red_accepted_by_flag[{v}]"
      for v in ("failed-error", "failed-failed", "success-error",
                "success-failed")),
    *(f"{_CI_FULL}::test_ac8_unknown_ci_job_refused_by_flag_and_autogate[{v}]"
      for v in ("allow_failure", "canceled_clean", "canceled_failed",
                "failed_clean", "failed_no_report", "manual", "no_job",
                "report_empty", "report_none", "running", "skipped")),
    f"{_MAIN_CI}::MergeGuardAfterSnapshotTest::test_ac1_clean_snapshot_merges_as_before",
    f"{_MAIN_CI}::MergeGuardAfterSnapshotTest::"
    "test_ac1_guard_violation_after_snapshot_refuses_before_push",
    f"{_MAIN_CI}::MergeGuardAfterSnapshotTest::test_ac1_guard_warnings_do_not_stop_merge",
    f"{_MAIN_CI}::MergeWaitsForMainCiTest::test_ac4_green_after_running_is_reported_green",
    f"{_MAIN_CI}::MergeWaitsForMainCiTest::test_ac4_red_is_reported_with_failed_checks",
    f"{_MAIN_CI}::MergeWaitsForMainCiTest::"
    "test_ac4_unfinished_ci_is_reported_after_15_to_20_minutes",
    f"{_MAIN_CI}::NextMergeRefusedOnRedMainTest::"
    "test_ac5_fixes_main_lifts_the_check_only_for_named_task",
    f"{_MAIN_CI}::NextMergeRefusedOnRedMainTest::test_ac5_red_main_refuses_next_merge",
    f"{_MAIN_CI}::RedMergeThenDocCommitTest::"
    "test_ac6_red_merge_then_doc_commit_keeps_main_red",
    *(f"{_MAIN_CI_WAIT}::{name}" for name in (
        "test_ac1_after_merge_reads_new_head_once_without_pause",
        "test_ac2_next_merge_waits_running_main_until_green",
        "test_ac3_running_then_red_main_refuses_merge",
        "test_ac4_running_main_past_limit_refuses_counted_from_wait_start",
        "test_ac5_fixes_main_skips_waiting_and_records_reason",
        "test_ac6_unknown_main_passes_without_wait",
        "test_ac7_wait_moves_from_after_merge_to_next_merge",
        "test_ac8_gh_failure_during_wait_passes_at_once",
        "test_ac9_docs_ref_synced_when_main_wait_polls")),
    f"{_FULL_SUITE}::ApproveAcceptRedFlagTest::"
    "test_flag_is_not_needed_and_not_recorded_on_a_green_suite",
    f"{_FULL_SUITE}::ApproveAcceptRedFlagTest::"
    "test_flag_with_reason_passes_and_journals_the_reason",
    f"{_FULL_SUITE}::ApproveRedFullSuiteTest::test_green_suite_passes_to_merge_gate",
    f"{_FULL_SUITE}::ApproveRedFullSuiteTest::"
    "test_red_suite_refuses_and_keeps_the_task_in_acceptance",
    f"{_FULL_SUITE}::ApproveRedFullSuiteTest::test_refusal_names_the_flag_as_the_way_out",
    f"{_FULL_SUITE}::ApproveWithoutWorktreeTest::"
    "test_missing_worktree_skips_the_run_with_a_named_record",
    *(f"{_OUTCOME}::{name}" for name in (
        "test_ac14_test_profile_and_multi_component_keep_prior_results",
        "test_ac2_finding_without_mandate_escalates_merge",
        "test_ac3_prepare_failures_keep_merge_gate_without_push",
        "test_ac7_base_is_merge_base_with_fetched_main_not_diff_base",
        "test_ac7_canary_from_db_and_in_dev_base_is_diff_base",
        "test_ac7_doc_only_lag_runs_gate_with_merge_base")),
    *(f"{_CI_ACC}::CiAcceptanceTest::{name}" for name in (
        "test_ac1_matching_green_ci_skips_local_suite",
        "test_ac2_accepted_ci_is_recorded_on_transition_and_card",
        "test_ac3_different_tree_runs_local_suite_with_one_line_reason",
        "test_ac5_ci_no_answer_runs_local_suite_with_reason",
        "test_ac6_fresh_suite_always_runs_locally")),
    f"{_MERGE_AFTER}::MergeGateDoneDependenciesTest::"
    "test_ac8_done_dependencies_merge_through_busy_window",
    f"{_MERGE_AFTER}::MergeGateDoneDependenciesTest::test_ac8_without_field_merges_as_before",
    f"{_MERGE_AFTER}::MergeGateKilledDependencyTest::"
    "test_ac7_killed_dependency_names_mandate_channel",
    f"{_MERGE_AFTER}::MergeGateUnfinishedDependencyTest::"
    "test_ac6_unfinished_dependency_refuses_before_merge_window",
    *(f"{_REUSE}::ApproveReuseTest::{name}" for name in (
        "test_ac11_fresh_flag_replaces_saved_result",
        "test_ac1_approve_reuses_autogate_failure",
        "test_ac2_approve_refusal_names_original_result",
        "test_ac3_accept_red_uses_same_failure_and_records_reason")),
    *(f"{_SY8}::test_ac4_merge_gate_follows_main_line_status[{v}]"
      for v in ("finished_failure-red", "finished_success-green",
                "unfinished-running")),
    f"{_DOCS_REF}::ArtelOutcomesKeptTest::"
    "test_ac9_artel_unsynced_ref_refused_by_merge_gate_kill_and_doctor",
    f"{_DOCS_REF}::MergeGateReadsProjectTest::test_ac6_project_ref_unsynced_refuses_merge_gate",
    f"{_MANIFEST}::test_ac4_changed_function_refused_at_every_boundary"
    "[\\u0443\\u0434\\u0430\\u043b\\u0435\\u043d\\u0430 "
    "\\u0444\\u0443\\u043d\\u043a\\u0446\\u0438\\u044f-expected1]",
    f"{_MANIFEST}::test_ac4_changed_function_refused_at_every_boundary"
    "[\\u0443\\u0434\\u0430\\u043b\\u0451\\u043d "
    "\\u0444\\u0430\\u0439\\u043b-expected2]",
    "tests/test_01m45fjvgqt1k0p8hdexzx6hs7_profile_refusals.py::"
    "UnresolvedContextTest::test_ac9_merge_approve_refused_context_unresolved",
    "tests/test_01m4beg0003ch0qa1gy0pxat03_canary_suite_skip.py::"
    "AutogateSkipTest::test_ac3_disabled_flag_runs_suite_on_ordinary_path",
    "tests/test_01m8mjwnehmjxq8gk74qwf2ndb_unsynced_kill.py::"
    "test_ac5_merge_gate_still_refuses_unsynced_ref",
    "tests/test_branch_freshness_gate.py::BranchFreshnessGateTest::"
    "test_approve_refuses_when_spec_read_fails_after_missing_plank",
    "tests/test_suite_lock.py::ApproveNotStartedTest::"
    "test_accept_red_does_not_pass_a_run_that_never_started",
)

LIST2 = (
    f"{_DOCS_REF}::MergeGateReadsProjectTest::test_ac6_pult_ref_state_does_not_decide_merge_gate",
    f"{_DOCS_REF}::NoFixationRepoTest::test_ac1_no_path_creates_fixation_repo_of_project",
    "tests/test_01m484rnv3qbdy3b0m16j916zp_external_flow.py::RemoteAndBaseResolutionTest::"
    "test_ac7_unreadable_entry_pull_and_merge_do_not_touch_pult_origin",
    f"{_CI_ACC}::CiAcceptanceTest::test_ac4_bad_ci_or_stale_branch_runs_local_suite",
    AC11_CLOSING,
    "tests/test_01m5c6qa6s3ry9ps4h9zj58wq0_canary_window.py::CanaryWindowTest::"
    "test_ac12_external_task_and_other_set_do_not_hold_merge",
    *(f"{_CI_FULL}::test_ac12_ci_mode_never_runs_local_suite[{v}]"
      for v in ("green", "red", "unknown")),
    "tests/test_01m6ezxvfg405y1btfdsgbks8e_pair_support.py::"
    "test_ac2_github_target_human_actions_refuse[approve]",
    "tests/test_01m6n7cykdamakenx60cbk7vqx_pair_open.py::"
    "test_ac1_github_people_actions_not_refused_without_gh_and_network[approve]",
    "tests/test_merge_after_module.py::test_ac3_merge_gate_of_dependent_does_not_refuse_on_parent",
)

ALL = LIST1 + LIST2


def split(node: str) -> tuple[str, str | None, str]:
    """(путь файла, класс или `None`, имя функции без параметров) узла."""
    parts = node.split("::")
    name = parts[-1].split("[", 1)[0]
    return parts[0], (parts[1] if len(parts) == 3 else None), name
