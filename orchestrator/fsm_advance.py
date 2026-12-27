"""Обработчики `cmd_advance` — один на состояние (SPEC T091, декомпозиция
диспетчеров fsm/runner): каждая функция — прежнее тело своей ветки
if/elif `orchestrator/fsm.py::_cmd_advance`, перенесённое без изменения
поведения. Диспетчер (выбор обработчика по `t["state"]`) остаётся в
`fsm.py` — эти функции не вызываются напрямую иначе, кроме тестов,
идущих через публичный `fsm.cmd_advance`.

Семейства гейтов (SPEC 01M2CYQR0357VAQFZ5VACJD9TD) физически живут в
пакете `orchestrator/advance_gates/` — здесь остаются только обработчики
состояний, эффекты вердиктов (`_review_approved`,
`_review_changes_requested`, `_review_escalate`, `_in_dev_plan_escalate`,
`_apply_plan_budget`) и реэкспорт каждого перенесённого имени (алиас,
`is`-идентичный объект подмодуля `advance_gates`) — внешний код
(`orchestrator/answer.py`, тесты) продолжает обращаться к ним как к
`fsm_advance.<имя>`, не подозревая о переносе.
"""
import contextlib

from scripts import guard

from . import review_checkpoint

from . import (acceptance, artifact_branch, artifact_source, artifacts, budget, ci, config,
              fsm, fsm_autogate, gitcmd, github_adapter, merge_after,
              project_profile, pull, repo_context, store, targets, verify,
              workspace, yamlmini)
from .advance_gates import spec_audit as spec_audit_gate
from .advance_gates._base import GateRefusal, _run_gates
from .advance_gates.acceptance import (_acceptance_lock_refuses,
                                       _acceptance_run_refuses,
                                       _long_lived_manifest_refuses,
                                       in_outcome_bounds)
from .advance_gates.capacity import (CAPACITY_GATE_REASON, _EMPTY_DIFF_TEXT,
                                     _capacity_gate, _capacity_gate_refuses)
from .advance_gates.outcome_integrity import (_outcome_integrity_gate_refuses,
                                              early_base_push, verifying_gate)
from .advance_gates.plan_appendix import (
    PLAN_APPENDIX_GATE_FAILURE_ACTION,
    PLAN_APPENDIX_INAPPLICABLE_REFUSAL_ACTION, _plan_appendix_gate,
    _plan_appendix_gate_refuses)
from .advance_gates.review import (_answer_gate,
                                   _code_sha_at_review_escalation,
                                   _mutation_claim_gate,
                                   _review_escalation_sha_gate,
                                   _review_rework_gate,
                                   _review_rework_gate_refuses,
                                   _reviewer_verdict_baseline)
from .advance_gates import scenario_limit, test_form
from .advance_gates.module_code import module_code_gate
from .advance_gates.test_form import form_gate
from .advance_gates.test_integrity import (TEST_INTEGRITY_REFUSAL_ACTION,
                                           TEST_WEAKENING_MANDATE_MARKER,
                                           _test_integrity_gate,
                                           _test_integrity_gate_refuses)
from .advance_gates.tests_writing import (_freshness_refuses,
                                          _network_address_gate,
                                          _origin_push_gate, _registry_gate,
                                          _tests_writing_acceptance_dir,
                                          _tests_writing_code_copy_gate,
                                          _tests_writing_code_diff,
                                          _tests_writing_dry_collect_gate,
                                          _tests_writing_fail_to_pass_gate,
                                          _tests_writing_foreign_plank_gate,
                                          _tests_writing_long_lived_gate,
                                          _tests_writing_manifest_gate,
                                          _tests_writing_stray_plank_files_gate,
                                          _tests_writing_test_groups_gate)
from .advance_gates.zones import (_ZONES_MANDATE_MARKER,
                                  _answer_commit_is_role_step_autocommit,
                                  _answer_zones_mandate,
                                  _plan_zones_extension_paths,
                                  _protected_path_refusal_detail,
                                  _protected_paths_touched, _split_zone_paths,
                                  _touches_zone, _untracked_worktree_paths,
                                  _zones_gate, _zones_gate_refuses)


def _mark_artifact_escalation(conn, task_id: str, detail: str) -> None:
    """Маркер «ответ Оператора должен дойти до роли» (SPEC
    01M2XFSJ1Z7BS6HR69SAT1D81Y, требования 1-2) — отдельной записью
    журнала СРАЗУ после `state -> escalated` эскалации по содержимому
    артефакта роли, до возврата Оператора: `auto._role_step_since_state_entry`
    делает запись возврата, следующую за маркером, анкером рубежа
    переделки, и пред-advance не перечитывает ту же пометку/тот же батч
    раньше шага роли. `detail` — текст самой эскалации, как у
    `pull.PULL_CONFLICT_ROLE_STEP_MARKER` (`orchestrator/pull.py`).

    Точек вызова шесть: `spec_writing` ×2 (батч `QUESTIONS.md`, оба пути —
    ветка-источник и диск), `tests_writing` (пометка `AC-n: escalate`),
    `_review_escalate` (`REVIEW.md status: escalate`, SPEC
    01M31JWD10728N5YGWVQGWYACW, требование 1), `_in_dev_plan_escalate`
    (`PLAN.md status: escalate`, SPEC 01M3XTF1CEBXT4J7P0EKG5J342,
    требование 1) и `_spec_audit_escalate` (`SPEC-AUDIT.md status:
    escalate`, SPEC 01M4MQAGRWMWR0GFDM9086P3TD, требование 11)."""
    store.journal(conn, task_id, "fsm",
                  fsm.ARTIFACT_ESCALATION_ROLE_STEP_MARKER, detail)


QUESTIONS_SKIPPED_ACTION = "батч вопросов признан отвеченным"


def _answered_batch_skip(conn, task_id: str, text: str | None) -> str | None:
    """Формулировка пропуска «батч вопросов признан отвеченным (ANSWER-n)»,
    если батч `text` уже отвечен и аналитик с тех пор отработал шаг; `None`
    — батч ведёт себя как прежде: эскалация и проверка guard (SPEC
    01M4R4JKC28J80Z82TZA62RF2J, требование 5).

    Хэш сравнивается только с ПОСЛЕДНЕЙ строкой признака. Шаг аналитика
    проверяется здесь, в самом переходе, тем же рубежом, что пред-advance
    `auto` (`auto._role_step_since_state_entry`, требование 8): иначе ручной
    `advance` сразу после approve провёл бы старый SPEC.md мимо ответа."""
    if text is None:
        return None
    answered = fsm._last_questions_answered(conn, task_id)
    if answered is None:
        return None
    sha, number = answered
    if fsm._questions_batch_sha256(text) != sha:
        return None
    from . import auto
    ran, _ = auto._role_step_since_state_entry(conn, task_id, "spec_writing",
                                               "analyst")
    if not ran:
        return None
    phrase = f"{QUESTIONS_SKIPPED_ACTION} (ANSWER-{number})"
    store.journal(conn, task_id, "fsm", QUESTIONS_SKIPPED_ACTION,
                  f"{phrase}: sha256={sha}, QUESTIONS.md остаётся в документах")
    print(f"[{task_id}] {phrase} — эскалации нет, дальше по SPEC.md")
    return phrase


def _disk_questions_text(path) -> str | None:
    try:
        return path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return None


def spec_writing(conn, task_id: str, t, tdir, target: str, state: str) -> bool:
    # Батч вопросов analyst (SPEC T025, требование 4): файл на месте —
    # эскалация немедленно, не дожидаясь статуса SPEC.md, тем же
    # приёмом, что маркер `escalate` в tests_writing (T023). Второй
    # батч по тому же ТЗ структурно недостижим раньше ответа: пока
    # задача в escalated, run для неё не стартует.
    #
    # Рабочее дерево точно на чужой ветке-источнике `tasks/<id>/` (SPEC
    # T047, требования 1, 3; T094 требование 10 — артефактная ветка
    # пульта для внешнего target, `artifact_source.resolve`) — и статус
    # SPEC.md, и батч QUESTIONS.md читаются С НЕЁ (класс-дефект
    # T030/T046: главная копия пульта на main видит только то, что
    # закоммичено туда же, не в ветку задачи/артефактную ветку). Иначе —
    # прежний путь через диск, не тронутый T047.
    branch, foreign = artifact_source.resolve(conn, task_id)
    spec_text = None
    skipped = None
    if foreign:
        # QUESTIONS.md необязателен (большинство задач его не заводят)
        # — отсутствие на ветке не отказ, тот же приём, что
        # `_tests_writing_ac_state` уже применяет к необязательному
        # каталогу `acceptance_tests/` (T031).
        q_rel = f"tasks/{task_id}/QUESTIONS.md"
        q_paths = artifact_branch.ls_tree(task_id, branch, q_rel)
        if q_paths is None:
            # Сбой git на перечислении — не «артефакт роли не готов»
            # (SPEC 01M446WEVJXARR5CDED8RE9CCR, требование 5.4).
            fsm._branch_unread_refusal(
                conn, task_id, f"git не ответил на перечисление ветки "
                               f"документов {branch} — не удалось проверить "
                               f"наличие QUESTIONS.md")
            return False
        if q_paths:
            q_text = fsm._read_branch_text_or_refuse(conn, task_id, branch,
                                                      "QUESTIONS.md")
            if q_text is None:
                return False
            skipped = _answered_batch_skip(conn, task_id, q_text)
        if q_paths and skipped is None:
            if fsm.guard_refuses(conn, task_id, tdir / "QUESTIONS.md",
                                 text=q_text):
                return True
            answer_baseline = fsm._answer_baseline_or_refuse(conn, task_id, tdir)
            if answer_baseline is None:
                return False
            store.update_task(
                conn, task_id, escalated_from="spec_writing",
                answer_baseline=answer_baseline)
            detail = f"analyst: батч вопросов по ТЗ — ветка {branch}:{q_rel}"
            store.set_state(
                conn, task_id, "escalated", "fsm",
                expected_state=state, detail=detail)
            _mark_artifact_escalation(conn, task_id, detail)
            print(f"[{task_id}] эскалация analyst: см. ветку {branch}, "
                  f"{q_rel}")
            return False
    else:
        questions = tdir / "QUESTIONS.md"
        if questions.exists():
            skipped = _answered_batch_skip(conn, task_id,
                                           _disk_questions_text(questions))
        if questions.exists() and skipped is None:
            if fsm.guard_refuses(conn, task_id, questions):
                return True
            answer_baseline = fsm._answer_baseline_or_refuse(conn, task_id, tdir)
            if answer_baseline is None:
                return False
            store.update_task(
                conn, task_id, escalated_from="spec_writing",
                answer_baseline=answer_baseline)
            detail = f"analyst: батч вопросов по ТЗ — {questions}"
            store.set_state(
                conn, task_id, "escalated", "fsm", expected_state=state,
                detail=detail)
            _mark_artifact_escalation(conn, task_id, detail)
            print(f"[{task_id}] эскалация analyst: см. {questions}")
            return False
    from . import runner
    role = runner.step_role(t)
    if role == "analyst":
        snapshot = fsm._spec_source_snapshot(task_id, branch, foreign)
        spec_text = snapshot.text if snapshot is not None else None
    else:
        spec_text = fsm._spec_source_text(task_id, branch, foreign)
    meta = yamlmini.frontmatter(spec_text or "") or {}
    stage = "analyst_submit" if role == "analyst" else "operator_submit"
    if spec_text is None:
        # До первого документа advance ещё не сдаёт SPEC. Сбой чтения
        # существующего источника или потеря уже зафиксированного текста
        # остаются отказом, а не разрешением перейти либо взять иную копию.
        if (not (tdir / "SPEC.md").exists()
                and not t["fixed_sha"]
                and not artifact_branch.rev_sha(task_id, branch)):
            print(f"[{task_id}] SPEC.md ещё не ready — нечего продвигать")
            return False
        if foreign:
            print(f"[{task_id}] дерево не на ветке задачи {branch} — "
                  "SPEC.md ветки не прочитан")
        fsm._spec_entry_refuses(conn, task_id, t, stage, spec_text,
                                branch, foreign, role)
        return False
    if meta.get("status") == "ready":
        if fsm._dirty_refuses(conn, task_id, target, "SPEC.md"):
            return False
        if fsm._spec_entry_refuses(conn, task_id, t, stage, spec_text,
                                   branch, foreign, role):
            return False
        if fsm.guard_refuses(conn, task_id, tdir / "SPEC.md", text=spec_text):
            return True
        # До смены состояния: потолок задачи должен стоять уже к тому
        # моменту, когда Оператор смотрит на неё на гейте SPEC, — а у задачи
        # с ТЗ раньше: шаг аудитора идёт под потолком SPEC.
        budget.apply_spec_budget(conn, t, meta)
        # SPEC аналитика (задача с ТЗ — роль шага `analyst`) идёт на гейт
        # только через аудит (ADR-0022 п.2, SPEC 01M4MQAGRWMWR0GFDM9086P3TD,
        # требование 2); SPEC Оператора — как прежде, прямо на гейт.
        suffix = f"; {skipped}" if skipped else ""
        if role == "analyst":
            store.set_state(conn, task_id, spec_audit_gate.STATE, "fsm",
                            expected_state=state,
                            detail="SPEC готов — независимый аудит до гейта"
                                   + suffix)
            spec_audit_gate.record_entry(conn, task_id, snapshot=snapshot)
        else:
            store.set_state(conn, task_id, "spec_gate", "fsm",
                            expected_state=state,
                            detail="SPEC готов — ждёт approve" + suffix)
    else:
        print(f"[{task_id}] SPEC.md ещё не ready — нечего продвигать")
    return False


def _spec_audit_refused(conn, task_id: str, refusal: tuple[str, str]) -> None:
    action, detail = refusal
    store.journal(conn, task_id, "fsm", action, detail)
    print(f"[{task_id}] переход отклонён: {detail}")


def spec_audit(conn, task_id: str, t, tdir, target: str, state: str) -> bool:
    # Выход из аудита SPEC (ADR-0022 п.2, SPEC 01M4MQAGRWMWR0GFDM9086P3TD,
    # требования 11-14): только по свежему (последний коммит файла —
    # автокоммит шага аудитора после входа) и привязанному к проверенной
    # версии SPEC вердикту. Порядок — тот же, что у `review`: статус, грязная
    # копия, guard, затем содержательные сверки.
    branch, _foreign = artifact_source.resolve(conn, task_id)
    name = spec_audit_gate.ARTIFACT
    audit_text = fsm._read_branch_text_or_refuse(conn, task_id, branch, name)
    if audit_text is None:
        return False
    refusal = spec_audit_gate.freshness_refusal(conn, task_id, branch)
    if refusal is not None:
        _spec_audit_refused(conn, task_id, refusal)
        return False
    meta = yamlmini.frontmatter(audit_text) or {}
    status = meta.get("status")
    if status not in ("ready", "escalate"):
        print(f"[{task_id}] {name} status={status} — жду вердикта аудитора")
        return False
    if fsm._dirty_refuses(conn, task_id, target, name):
        return False
    if fsm.guard_refuses(conn, task_id, tdir / name, text=audit_text):
        return True
    if status == "escalate":
        return _spec_audit_escalate(conn, task_id, tdir, state)
    refusal = spec_audit_gate.binding_refusal(conn, task_id, branch, audit_text)
    if refusal is not None:
        _spec_audit_refused(conn, task_id, refusal)
        return False
    spec_audit_gate.leave(conn, task_id, state, meta["verdict"], audit_text)
    return False


def _spec_audit_escalate(conn, task_id: str, tdir, state: str) -> bool:
    # Эскалация аудитора — тем же каналом, что у ревьювера
    # (`_review_escalate`): ответ Оператора обязан дойти до роли, возврат —
    # в `spec_audit` по `escalated_from`.
    answer_baseline = fsm._answer_baseline_or_refuse(conn, task_id, tdir)
    if answer_baseline is None:
        return False
    store.update_task(conn, task_id, escalated_from=spec_audit_gate.STATE,
                      answer_baseline=answer_baseline)
    detail = "эскалация от аудитора SPEC"
    store.set_state(conn, task_id, "escalated", "fsm",
                    expected_state=state, detail=detail)
    _mark_artifact_escalation(conn, task_id, detail)
    return False


def _review_approved(conn, task_id: str, t, tdir, target: str, state: str,
                     branch: str, review_text, meta) -> bool:
    # Автогейт acceptance (ADR-0007, SPEC T066) — тем же приёмом, что
    # раньше стоял на входе `verifying -> acceptance` (`verifying()`
    # ниже, до ADR-0015): каталог планки резолвится тем же способом,
    # что и прогон приёмки в `in_dev` выше: рабочая копия задачи в клоне
    # проекта — одна ветка логики для любого проекта, включая артель
    # (ADR-0021 п.1-2; SPEC 01M1RNZ6V7TTTTYAHBMF8JBQQS, SPEC
    # 01M45FJVGQT1K0P8HDEXZX6HS7, требование 6).
    decision = project_profile.for_task_target(target, task_id, conn)
    if decision.refusal:
        # Задача уже в `acceptance`: без контекста или профиля артели
        # автогейт не проводится, решение остаётся Оператору.
        _autogate_skipped(conn, task_id, decision.refusal)
        return False
    with contextlib.ExitStack() as cleanup:
        code_dir, error = workspace.ensure(task_id, t["branch"])
        if error is not None:
            # Без рабочей копии автогейт прогнал бы планку без кода.
            _autogate_skipped(conn, task_id,
                              f"рабочая копия задачи не заведена: {error}")
            return False
        if decision.profile is None:
            project_profile.journal_skip(conn, task_id,
                                         project_profile.CHECK_MANIFEST,
                                         decision)
        acc_tdir = cleanup.enter_context(
            acceptance.plank_in_code_copy(task_id, branch, code_dir))
        fsm_autogate._maybe_autogate_acceptance(conn, task_id, t, acc_tdir,
                                               t["reviewed_iter"])
    return False


def _autogate_skipped(conn, task_id: str, reason: str) -> None:
    store.journal(conn, task_id, "fsm", "автогейт приёмки пропущен", reason)
    print(f"[{task_id}] автогейт приёмки пропущен: {reason}")


def _review_changes_requested(conn, task_id: str, t, state: str) -> bool:
    iters = t["review_iters"] + 1
    if iters >= config.LIMIT_REVIEW_ITERS:
        store.set_state(conn, task_id, "escalated", "fsm",
                        expected_state=state,
                        detail=f"лимит ревью "
                        f"{config.LIMIT_REVIEW_ITERS} исчерпан")
    else:
        store.update_task(conn, task_id, review_iters=iters)
        store.set_state(conn, task_id, "in_dev", "fsm",
                        expected_state=state,
                        detail=f"замечания ревью, итерация {iters}")
        fsm._maybe_ensure_draft_mr(conn, task_id)
    return False


def _review_escalate(conn, task_id: str, t, tdir, state: str) -> bool:
    # Третья точка эскалации по содержимому артефакта роли (SPEC
    # 01M31JWD10728N5YGWVQGWYACW, требование 1) — тот же класс, что
    # пометка `AC-n: escalate` и батч `QUESTIONS.md` выше: разрешить
    # основание некому, кроме роли, и ответ Оператора обязан дойти до неё
    # раньше следующего предварительного advance. Без маркера запись
    # возврата пропускалась как `auto._ESCALATED_RETURN_DETAILS`, анкером
    # оставался более ранний вход в `in_dev`, и после `answer` + `approve`
    # задача уходила `in_dev -> verifying` по готовым артефактам, ни разу
    # не позвав developer (инциденты 20.09 и 21.09; SPEC
    # 01M2XFSJ1Z7BS6HR69SAT1D81Y счёл случай review невоспроизводимым).
    # Маркер ставит ИМЕННО эта функция, не `review()` выше и не общий узел
    # перехода в `escalated`: эскалация по бюджету из того же состояния
    # собственного основания переделки не несёт и лишнего шага роли
    # требовать не должна (требование 4).
    answer_baseline = fsm._answer_baseline_or_refuse(conn, task_id, tdir)
    if answer_baseline is None:
        return False
    store.update_task(conn, task_id, answer_baseline=answer_baseline)
    detail = "эскалация от ревьювера"
    store.set_state(conn, task_id, "escalated", "fsm",
                    expected_state=state, detail=detail)
    _mark_artifact_escalation(conn, task_id, detail)
    return False


def review(conn, task_id: str, t, tdir, target: str, state: str) -> bool:
    # Рабочее дерево точно на чужой ветке-источнике `tasks/<id>/` (SPEC
    # T047, требование 2; T094 требование 10) — вердикт REVIEW.md
    # (status, iteration) читается С НЕЁ, тем же приёмом, что SPEC.md
    # выше (класс-дефект T030/T045: главная копия пульта на main не
    # видит вердикт, закоммиченный только в ветку/артефактную ветку).
    # Иначе — прежний путь через диск, не тронутый T047.
    branch, foreign = artifact_source.resolve(conn, task_id)
    review_text = None
    if foreign:
        review_text = fsm._read_branch_text_or_refuse(conn, task_id, branch,
                                                        "REVIEW.md")
        if review_text is None:
            return False
        meta = yamlmini.frontmatter(review_text) or {}
    else:
        meta = artifacts.frontmatter(tdir / "REVIEW.md")
    status = meta.get("status")
    if status not in config.REVIEW_VERDICTS:
        print(f"[{task_id}] REVIEW.md status={status} — жду вердикта")
        return False
    if fsm._dirty_refuses(conn, task_id, target, "REVIEW.md"):
        return False
    if fsm.guard_refuses(conn, task_id, tdir / "REVIEW.md", text=review_text):
        return True
    if _freshness_refuses(conn, task_id, t, meta, status):
        return False

    if status == "approved":
        if _run_gates(conn, task_id,
                      [lambda: _review_escalation_sha_gate(conn, task_id, t)]):
            return False
        # Сверка перечня (SPEC 01M3N3Z1ZHTGMSQZ4SNRYNJ2SJ, требование 7) —
        # до учёта вердикта (`reviewed_iter`): отказ не сжигает вердикт, и
        # повторный `advance` после починки видит его свежим. Возврат в
        # `in_dev` (`changes_requested`) не сверяется (Р4).
        if _long_lived_manifest_refuses(conn, task_id):
            return False

    if status == "approved" and guard.requires_registry(meta):
        if _run_gates(conn, task_id,
                      [lambda: _registry_gate(conn, task_id, tdir, review_text, meta)]):
            return False
    baseline = None
    if status == "escalate":
        baseline = fsm._answer_baseline_or_refuse(conn, task_id, tdir)
        if baseline is None:
            return False
    iteration = artifacts.fresh_verdict_iteration(meta, t["reviewed_iter"])
    versions = review_checkpoint.evidence(conn, task_id)
    with store.review_transaction(conn) as tx:
        fresh = store.record_accepted_review(tx, task_id, iteration, status, versions,
                                             str(meta.get("question", "")))
        if status == "approved":
            store.set_state(tx, task_id, "acceptance", "fsm", expected_state=state,
                            detail="ревью пройдено — вход в приёмку")
        else:
            fields = {}
            reasons = [status]
            if status == "changes_requested":
                iters = t["review_iters"] + 1
                if iters < config.LIMIT_REVIEW_ITERS:
                    fields["review_iters"] = iters
                else:
                    reasons.append("лимит ревью исчерпан")
            else:
                fields["answer_baseline"] = baseline
            held = review_checkpoint.hold(tx, task_id, "return", reasons, fields=fields)
            if held:
                if fresh:
                    from . import models
                    models.record_review_verdict(tx, task_id, "return")
                if status == "escalate":
                    _mark_artifact_escalation(tx, task_id, "эскалация от ревьювера")
                print(held)
            elif status == "changes_requested":
                _review_changes_requested(tx, task_id, t, state)
            else:
                _review_escalate(tx, task_id, t, tdir, state)
        store.link_review_transition(tx, task_id, iteration, status)
    if status == "approved":
        return _review_approved(conn, task_id, t, tdir, target, state,
                                branch, review_text, meta)
    return False



def verifying(conn, task_id: str, t, tdir, target: str, state: str) -> bool:
    # Ожидание зелёного CI головного коммита ветки задачи (SPEC T079,
    # требования 5-7 + SPEC T086, требования 2-4; ADR-0015, требования
    # 1-2 — переход теперь ведёт в `review`, не в `acceptance`: CI
    # подтянутой головы проверяется ДО ревьювера, не после). Четыре
    # исхода различает `ci.verifying_status` (роадмап P3, T040): зелёный,
    # «проверок нет вовсе», «проверки идут» (в т.ч. по gh run list),
    # CI красный — трактовка не меняется относительно T079/ADR-0009:
    # только зелёный двигает задачу, остальные три ждут, различаясь
    # только диагностикой в журнале. Владелец опроса и его частота —
    # теперь `auto` (orchestrator/auto.py, требование 1); этот вызов
    # остаётся тем же ОДНИМ опросом что и раньше при ручном advance
    # (требование 5, AC-8). Ни один исход не создаёт коммитов и не
    # «будит» CI (требование 7, AC-10) — кроме исхода 422: голову, которой
    # нет в origin, опрос отправляет туда сам (SPEC
    # 01M44ENQCRK02T2MWZB9HC3XHH, требование 6).
    branch = t["branch"]
    # Профиль проверок проекта (SPEC 01M6F3DKM3KB2JYMD0J50YRBPE, требование
    # 2): задача, уже ждущая отметки Оператора по текущей голове, CI не
    # опрашивает и потолку не подлежит — ждёт человек, не CI. Запись
    # проекта не прочитана — `review` не наступает: объявленная проверка
    # молча не пропускается.
    profile_error = ""
    try:
        names = verify.checks(target)
    except targets.TargetsError as exc:
        names, profile_error = [], f"профиль проверок verify не прочитан: {exc}"
    sha = verify.head(task_id, branch) if names else ""
    if names and sha and verify.hold(conn, task_id, state, names, sha):
        return False
    outcome, note = ci.verifying_status(branch,
                                        repo=workspace.task_repo(task_id))
    store.journal(conn, task_id, "orchestrator",
                  fsm.VERIFYING_STATUS_ACTION, note)
    if outcome == ci.VERIFYING_GREEN:
        print(f"[{task_id}] {note}")
        # Сверка перечня (SPEC 01M3N3Z1ZHTGMSQZ4SNRYNJ2SJ, требование 7) —
        # только перед самим переходом: ожидание CI и его потолок идут
        # прежним путём.
        if _long_lived_manifest_refuses(conn, task_id):
            return False
        # Гейт по исходам компонента `ci`/`both` по отчёту CI этой головы
        # (SPEC 01M6BMG29KZV1RX21HFAXZG3CM, требования 2-6, 12): `review`
        # только через его проход; ожидание отчёта головы идёт тем же
        # потолком, что ожидание CI.
        verdict = verifying_gate(conn, task_id, t, state)
        if verdict.moved:
            return False
        if verdict.wait:
            note = f"гейт неослабления по исходам ждёт: {verdict.wait}"
        elif profile_error:
            note = profile_error
        elif names:
            if sha:
                verify.enter_wait(conn, task_id, state, names, sha)
                return False
            note = "голова ветки не прочитана — ожидание проверки не начато"
        else:
            store.set_state(conn, task_id, "review", "fsm",
                            expected_state=state, detail=note)
            return False
    if ci.verifying_head_not_in_origin(note) and not t["is_canary"]:
        # GitHub не видит голову (HTTP 422) — без отправки CI по ней не
        # придёт, и задача ждала бы потолка (SPEC 01M44ENQCRK02T2MWZB9HC3XHH,
        # требование 6, вариант (а)). Узел сам пишет запись об успехе или
        # отказе; состояние и отсчёт потолка не меняются — на отказе
        # следующий опрос повторит попытку. Канарейку origin не трогает,
        # как рубеж `in_dev` (`_origin_push_gate`).
        github_adapter.ensure_head_in_origin(conn, task_id, branch)
    # Счётчик попыток остаётся информационной записью (требование 3,
    # AC-7) — эскалацию решает только прошедшее время с момента входа
    # в состояние, не число вызовов advance.
    store.update_task(
        conn, task_id, verifying_attempts=(t["verifying_attempts"] or 0) + 1)
    elapsed = fsm._verifying_elapsed_seconds(t["updated_at"])
    if elapsed >= config.VERIFYING_CEILING_SEC:
        store.set_state(conn, task_id, "escalated", "fsm",
                        expected_state=state,
                        detail=f"потолок ожидания CI в verifying "
                        f"исчерпан ({config.VERIFYING_CEILING_SEC}с) — "
                        f"последний статус: {note}")
        print(f"[{task_id}] потолок ожидания CI исчерпан — эскалация")
    else:
        print(f"[{task_id}] {note} — жду "
             f"({int(elapsed)}с/{config.VERIFYING_CEILING_SEC}с)")
    return False


def _project_profile_gate(task_id: str,
                          decision: project_profile.Decision
                          ) -> GateRefusal | None:
    """Отказ перехода по профилю тестов проекта (SPEC
    01M45FJVGQT1K0P8HDEXZX6HS7, требования 4-5): контекст проекта не
    разрешён либо у артели профиль не задан или не прочитан."""
    if not decision.refusal:
        return None
    return GateRefusal(project_profile.REFUSAL_ACTION, decision.refusal,
                       project_profile.refusal_hint(task_id))


def tests_writing(conn, task_id: str, t, tdir, target: str, state: str) -> bool:
    # test_author закончил: каждый AC-n — тест либо пометка
    # manual/skip/escalate (SPEC T023, требование 4). Ветка-источник
    # `tasks/<id>/` (SPEC T094, требование 10) — артефактная ветка
    # пульта для внешнего target, не кодовая ветка целевого (та в
    # `config.ROOT` не существует вовсе).
    #
    # Профиль тестов проекта (SPEC 01M45FJVGQT1K0P8HDEXZX6HS7, требования
    # 3-5) — первым: без разрешённого контекста не читается и ссылка
    # документов, а отказ обязан назвать контекст, не её.
    decision = project_profile.for_task_target(target, task_id, conn)
    if _run_gates(conn, task_id,
                  [lambda: _project_profile_gate(task_id, decision)]):
        return False
    profile = decision.profile
    branch, foreign = artifact_source.resolve(conn, task_id)
    # Долгоживущие файлы кодовой ветки (SPEC 01M3N3Z1ZHTGMSQZ4SNRYNJ2SJ,
    # требования 2-6) — у проекта с профилем тестов, по его каталогу и
    # шаблону имени; задача со `skip_tests` в `tests_writing` не входит.
    # Кодовой ветки ещё нет в git — долгоживущих файлов в ней быть не может,
    # сверять и фиксировать нечего: тот же вырожденный случай «ветка ещё не
    # создана», что у ветко-корректных чтений (инвариант 28).
    code_diff = long_lived = None
    if profile is not None and gitcmd.branch_exists(
            t["branch"], repo=workspace.repo(target)):
        code_diff, long_lived, refusal = _tests_writing_code_diff(
            task_id, t["branch"], profile)
        if _run_gates(conn, task_id, [lambda: refusal]):
            return False
    # Профиль из шаблона `long_lived` — источники парами (путь, текст):
    # `it('AC-<n>: …')` файла с меткой разбирается по правилу планки (SPEC
    # 01M5AA5TS90RDJ2AFXB882WTPD, требование 7); иначе — тексты, прежний
    # разбор Python.
    long_lived_sources = (
        sorted((long_lived or {}).items())
        if profile is not None and profile.long_lived_template
        else list((long_lived or {}).values()))
    result = fsm._tests_writing_ac_state(
        conn, task_id, branch, tdir, long_lived_sources=long_lived_sources)
    if result is None:
        return False
    tested, markers, errors = result
    escalations = {n: reason for n, (kind, reason) in markers.items()
                  if kind == "escalate"}
    if escalations:
        detail = "; ".join(f"AC-{n}: {reason}"
                           for n, reason in sorted(escalations.items()))
        answer_baseline = fsm._answer_baseline_or_refuse(conn, task_id, tdir)
        if answer_baseline is None:
            return False
        store.update_task(
            conn, task_id, escalated_from="tests_writing",
            answer_baseline=answer_baseline)
        escalation_detail = (f"test_author: критерий неисполним тестом — "
                             f"{detail}")
        store.set_state(conn, task_id, "escalated", "fsm",
                        expected_state=state, detail=escalation_detail)
        _mark_artifact_escalation(conn, task_id, escalation_detail)
        print(f"[{task_id}] эскалация test_author: {detail}")
        return False
    if errors:
        store.journal(conn, task_id, "fsm",
                      "переход отклонён: трассируемость AC",
                      "; ".join(errors))
        print(f"[{task_id}] переход отклонён: не все критерии "
              f"покрыты тестом или пометкой")
        for e in errors:
            print(f"  - {e}")
        print(f"  дальше: допиши {tdir / 'acceptance_tests'} и повтори "
              f"artel.py advance {task_id}")
        return False
    if _run_gates(conn, task_id,
                  [lambda: _tests_writing_stray_plank_files_gate(conn, task_id),
                   lambda: _tests_writing_code_copy_gate(
                       task_id, target, t["branch"])]):
        return False
    if profile is None:
        # Проект без профиля работает только с разовыми тестами: проверки,
        # зависящие от языка, не выполняются — и не молча (требование 3).
        for check in (project_profile.CHECK_LONG_LIVED,
                      project_profile.CHECK_GROUPS):
            project_profile.journal_skip(conn, task_id, check, decision)
    acc_tdir, run_cwd = _tests_writing_acceptance_dir(
        task_id, tdir, target, branch, t["branch"])
    long_lived_paths = sorted(long_lived or {})
    # Сетевые адреса (инвариант 35) — правило дерева `tests/` пульта: у
    # чужого проекта не проверяются, как и на рубеже `in_dev`
    # (`_network_address_gate`).
    network_addresses = repo_context.is_artel(target)
    gates = [lambda: _tests_writing_foreign_plank_gate(
                 task_id, acc_tdir, target, profile),
             lambda: _tests_writing_test_groups_gate(
                 acc_tdir, task_id, profile,
                 network_addresses=network_addresses)]
    if code_diff is not None:
        gates.append(lambda: _tests_writing_long_lived_gate(
            task_id, t["branch"], code_diff, long_lived, profile,
            network_addresses=network_addresses,
            random_input=test_form.applies(conn, task_id, t)))
        # Предел сценариев (SPEC 01M937CTE780M4NFB842NJQCYV, требование 6) —
        # только при прочитанной кодовой ветке: вне этой ветви гейт видел бы
        # ветку, которую гейт рабочей копии завёл от базы без отличий.
        gates.append(lambda: scenario_limit.scenario_gate(conn, task_id, t))
    # `pytest-own` и профиль с отчётом — профилем целиком (SPEC
    # 01M52EEHSRD93WMPHWB5VJYRKD, 01M590GJAF0EDV4NBC4C99MFVH).
    command = (acceptance.place_channel(profile)
               if profile is not None else None)
    gates.append(lambda: _tests_writing_dry_collect_gate(
        acc_tdir, run_cwd, task_id, extra=long_lived_paths, command=command))
    # Честный `FAIL_TO_PASS` (SPEC 01M5AQH8M2DKBV30NBY86J34A7, требование 2)
    # — только у компонента записи `components:` с `report`: вне границы
    # гейта нет, выход прежний.
    if in_outcome_bounds(profile):
        covered = {f"AC-{n}" for n in tested}
        gates.append(lambda: _tests_writing_fail_to_pass_gate(
            conn, task_id, acc_tdir, run_cwd, covered, [profile],
            long_lived_paths=long_lived_paths))
    if code_diff is not None:
        gates.append(lambda: _tests_writing_manifest_gate(
            conn, task_id, t["branch"], long_lived_paths))
    # Планка в рабочей копии кода — только на время сухого сбора
    # (ADR-0021, этап 1): убирается при любом исходе гейтов.
    try:
        refused = _run_gates(conn, task_id, gates)
    finally:
        acceptance.drop_from_code_copy(task_id, run_cwd)
    if refused:
        return False
    store.set_state(conn, task_id, "in_dev", "fsm", expected_state=state,
                    detail="приёмочные тесты готовы — трассируемость AC "
                    "пройдена")
    # Лок (требование 5): планка acceptance_tests/ для in_dev -> review.
    #
    # Foreign (A7, требование 2 — единая логика для ЛЮБОГО target,
    # включая артель, теперь всегда True): sha ссылки документов в
    # репозитории задачи (`artifact_branch.task_repo`, `branch` уже
    # resolved выше). Не-foreign (сегодня недостижимо после генерализации
    # self — оставлено на случай песочницы без git, где
    # `on_foreign_branch` всегда False) — прежнее поведение, `fixed_sha`.
    locked_sha = (artifact_branch.rev_sha(task_id, branch) if foreign
                 else store.get_task(conn, task_id)["fixed_sha"])
    store.update_task(conn, task_id, tests_locked_sha=locked_sha)
    fsm._maybe_ensure_draft_mr(conn, task_id)
    # Ранний запуск задания CI базы `ci_base: branch` (SPEC
    # 01M6TT4FKD1JWSJFVJ7328K03Y, требование 4) — только на этом входе в
    # `in_dev`; одна попытка без ожидания, сбой перехода не трогает.
    early_base_push(conn, task_id, store.get_task(conn, task_id))
    return False


def _in_dev_plan_escalate(conn, task_id: str, tdir, plan_text: str,
                          state: str) -> bool:
    """PLAN.md status: escalate (01M1R8B3ZKXQT0Z0G6QQQDV906, требование 6) —
    тот же канал, что несёт REVIEW.md (`_review_escalate`); до этой задачи
    `in_dev` понимал только `ready`/`approved`, любой другой статус (в т.ч.
    escalate) падал в «PLAN.md не ready — разработчик ещё работает», и
    `auto` продолжал звать `developer` заново вместо остановки на
    эскалации (регрессия №11, симптом 2).

    Признак `_mark_artifact_escalation` — по той же причине, что у
    `_review_escalate` (SPEC 01M3XTF1CEBXT4J7P0EKG5J342, требование 1):
    без него после `answer` + `approve` пред-advance перечитывал прежний
    PLAN.md и эскалировал снова, не позвав developer с ANSWER. Ставит его
    ИМЕННО эта функция: эскалации `in_dev` по бюджету, целостности или
    провалу агента основания переделки для роли не несут."""
    answer_baseline = fsm._answer_baseline_or_refuse(conn, task_id, tdir)
    if answer_baseline is None:
        return False
    store.update_task(conn, task_id, answer_baseline=answer_baseline)
    escalation = guard.section_body(plan_text, guard.ESCALATION_SECTION).strip()
    detail = (f"эскалация от разработчика: {escalation}" if escalation
              else "эскалация от разработчика")
    store.set_state(conn, task_id, "escalated", "fsm",
                    expected_state=state, detail=detail)
    _mark_artifact_escalation(conn, task_id, detail)
    print(f"[{task_id}] эскалация разработчика: {detail}")
    return False


def _apply_plan_budget(conn, task_id: str, t, meta: dict) -> None:
    """Однократная переоценка потолка задачи по PLAN.md (ADR-0014 п.3,
    требования 1-5) — один шанс за всю жизнь задачи, не за итерацию.

    `review_iters`/`accept_rejects` оба ещё нулевые — только тогда PLAN.md,
    дошедший сюда, гарантированно первая сдача со `status: ready`: возврат
    в `in_dev` из ревью (`changes_requested`) растит `review_iters`
    (`_review_changes_requested` выше), возврат из приёмки (`reject`) —
    `accept_rejects` (`fsm._cmd_reject`) — оба возврата закрывают канал
    навсегда (требование 4), ни один из счётчиков переходами не сбрасывается
    (инвариант 4, docs/invariants.md).

    Вызывается прямо перед переходом в `verifying`, тем же местом в
    последовательности, каким `budget.apply_spec_budget` стоит перед
    `spec_gate` (`spec_writing` выше) — потолок обязан устояться до того,
    как задача продолжит тратить деньги на этом шаге.

    Разбор значения и потолок ролей — тот же `budget.spec_budget`, что и у
    SPEC (поле то же самое, правило то же самое, ADR-0014 требование 6):
    значение выше `ROLE_BUDGET_CAP` сюда в норме не доходит вовсе — раньше
    отказывает guard (требование 6, эта функция для такого случая
    отдельной обработки не добавляет; парсер отказывает и здесь — вторая,
    независимая линия защиты, тем же приёмом, что и `apply_spec_budget`).
    """
    if t["review_iters"] or t["accept_rejects"]:
        return
    old = t["budget_usd"] or 0.0
    value, refused = budget.spec_budget(meta)

    if refused:
        detail = f"{refused}, остаётся потолок ${old:.2f}"
        store.journal(conn, task_id, "fsm", "бюджет из PLAN отклонён", detail)
        print(f"[{task_id}] ВНИМАНИЕ: бюджет из PLAN отклонён: {detail}")
        return
    if value is None:
        return  # требование 2: поля нет — потолок не меняется, молча

    if t["budget_source"] == config.BUDGET_SOURCE_OPERATOR:
        detail = f"${value:.2f} — потолок задан Оператором, остаётся ${old:.2f}"
        store.journal(conn, task_id, "fsm", "бюджет из PLAN не применён", detail)
        print(f"[{task_id}] бюджет из PLAN не применён: {detail}")
        return
    if value <= old:
        detail = f"не применён: ниже потолка (${value:.2f} <= ${old:.2f})"
        store.journal(conn, task_id, "fsm", "бюджет из PLAN не применён", detail)
        print(f"[{task_id}] бюджет из PLAN не применён: {detail}")
        return

    store.update_task(conn, task_id, budget_usd=value,
                      budget_source=config.BUDGET_SOURCE_PLAN,
                      updated_at=store.now())
    detail = (f"${value:.2f} (прежний потолок ${old:.2f}, "
             f"источник {config.BUDGET_SOURCE_PLAN})")
    store.journal(conn, task_id, "fsm", "бюджет из PLAN", detail)
    print(f"[{task_id}] бюджет из PLAN: {detail}")


def _delivery_fields(t) -> dict:
    """Запись проекта задачи — поля доставки читаются из неё через `.get`;
    запись не прочитана — пусто, переход прежний (требование 14)."""
    try:
        entry = targets.target(t["target"] or config.DEFAULT_TARGET)
    except targets.TargetsError:
        return {}
    return entry if isinstance(entry, dict) else {}


def _prepare_branch(conn, task_id: str, t, state: str, entry: dict,
                    rebase: bool):
    """`pull.prepare_branch` с головой main на origin проекта задачи."""
    ctx = repo_context.resolve(t["target"] or config.DEFAULT_TARGET)
    repo_path = repo_context.path_or_none(ctx)
    base = fsm._origin_main_sha(t["target"] or config.DEFAULT_TARGET,
                                repo=repo_path)
    return pull.prepare_branch(conn, task_id, t, state, entry=entry,
                               base=base, rebase=rebase, repo_path=repo_path)


def in_dev(conn, task_id: str, t, tdir, target: str, state: str) -> bool:
    # Разработчик закончил: PLAN ready и ветка запушена -> в verifying
    # (ADR-0015, требования 1-2: CI подтянутой головы проверяется ДО
    # ревьювера, не после — все семь рубежей этого перехода стоят здесь
    # целиком, ревью их повторно не звонит). PLAN.md читается С ВЕТКИ
    # задачи (SPEC T031/T094 требование 10), тем же приёмом
    # `_read_branch_text_or_refuse` (T047), что и SPEC.md/REVIEW.md.
    branch, foreign = artifact_source.resolve(conn, task_id)
    if foreign:
        plan_text = fsm._read_branch_text_or_refuse(conn, task_id, branch,
                                                     "PLAN.md")
        if plan_text is None:
            return False
    else:
        plan_text = (tdir / "PLAN.md").read_text(encoding="utf-8")
    plan_meta = yamlmini.frontmatter(plan_text) or {}
    status = plan_meta.get("status")
    if status not in ("ready", "approved", "escalate"):
        print(f"[{task_id}] PLAN.md не ready — разработчик ещё работает")
        return False
    if fsm._dirty_refuses(conn, task_id, target, "PLAN.md"):
        return False
    if fsm.guard_refuses(conn, task_id, tdir / "PLAN.md", text=plan_text):
        return True
    if status == "escalate":
        return _in_dev_plan_escalate(conn, task_id, tdir, plan_text, state)
    # ANSWER Оператора, ещё не дошедший до developer (SPEC
    # 01M4KAYMW2YRFB7G0442WFVSHA, требования 1-3), — до подтяжки main и
    # остальных гейтов: переход держит шаг роли, не состояние ветки.
    if _run_gates(conn, task_id, [lambda: _answer_gate(conn, task_id)]):
        return False
    if _acceptance_lock_refuses(conn, task_id, t, branch, foreign):
        return False
    # Сверка свежести ветки до гейта (SPEC T051, требования 1, 4). При
    # `freshness: rebase` узел только чекпоинтит WIP — перебазирует ветку
    # `pull.prepare_branch` после рубежей (SPEC 01M5WDB7JY0VJGHVKCABA2QC5T,
    # требования 8, 10).
    delivery = _delivery_fields(t)
    rebase = delivery.get("freshness") == "rebase"
    pulled = (fsm._pull_main_or_escalate(conn, task_id, t, state,
                                         merge_main=False) if rebase
              else fsm._pull_main_or_escalate(conn, task_id, t, state))
    if pulled in ("escalated", "refused"):
        return False
    # Сверка перечня долгоживущих файлов (SPEC 01M3N3Z1ZHTGMSQZ4SNRYNJ2SJ,
    # требование 7) — после подтяжки: сверяется голова, которая уйдёт в CI.
    if _long_lived_manifest_refuses(conn, task_id):
        return False
    # Код вне тестовых функций общего файла задачи (SPEC
    # 01M8RMM0E4VHEF5CDCE1NREY70, требование 5) — за сверкой перечня: та уже
    # отклонила правку самих функций задачи; голова — та, что уйдёт в CI.
    if _run_gates(conn, task_id, [lambda: module_code_gate(conn, task_id, t)]):
        return False
    # Порядок и обёртки — прежние, зафиксированные R2 (01M1TKNXX5YN5KT4WHG4T
    # 44JWV, AC-5/AC-6): каждый гейт вызывается через свою «сохранённую
    # публичную обёртку» (`_xxx_gate_refuses`) отдельным вызовом, не одним
    # списком через `_run_gates` — обёртки остаются наблюдаемой единицей
    # снаружи (тесты `tests/test_zones_gate.py`/`test_capacity_gate.py`/
    # `test_fsm_review_rework_gate.py` зовут их напрямую), а поведение
    # (журнал/печать/остановка на первом отказе) не меняется — каждая
    # обёртка сама оборачивает свой единственный гейт `_run_gates`.
    if _capacity_gate_refuses(conn, task_id, t, state):
        return False
    if _zones_gate_refuses(conn, task_id, t, branch, plan_text):
        return False
    # Применимость приложений PLAN к защищённым путям (SPEC
    # 01M2YSHDKWFJN3XSJ618Z74FNF, требование 2) — сразу за гейтом зон: тот
    # отказывает правке защищённого пути В ДИФФЕ и адресует роль к
    # приложению, этот проверяет само приложение. PLAN без приложений
    # гейт не трогает (AC-7).
    if _plan_appendix_gate_refuses(conn, task_id, t, plan_text):
        return False
    # Кодовая ветка, не ветка документов: заявка мутации — о тестах `tests/`
    # кода задачи. Ссылка документов (ADR-0021 п.3) начинается коммитом без
    # родителя и общей с main базы сравнения не имеет вовсе.
    if _run_gates(conn, task_id,
                  [lambda: _mutation_claim_gate(conn, task_id, t, t["branch"])]):
        return False
    # Гейт неослабления тестов (SPEC 01M3FQ2V77QNK95Z599DM124QN, требование
    # 6) — сразу за гейтом заявки мутации: оба читают одну базу сравнения
    # и один набор файлов `tests/` через git, а постановка ПЕРЕД заявкой
    # мутации переставила бы старшинство отказов на диффе, задевающем оба
    # (`tests/test_fsm_advance_gate_smoke.py` сверяет журнал и stdout
    # существующих сценариев байт-в-байт).
    if _test_integrity_gate_refuses(conn, task_id, t, branch):
        return False
    # Гейт формы тестов (SPEC 01M8Q27WA37FW8M8V5B8PPRDKK, требование 6) — за
    # гейтом неослабления по тексту, перед гейтом по исходам: дешёвый отказ
    # по тексту идёт раньше двух полных прогонов набора.
    if _run_gates(conn, task_id, [lambda: form_gate(conn, task_id, t)]):
        return False
    # Предел сценариев (SPEC 01M937CTE780M4NFB842NJQCYV, требование 6) — за
    # гейтом формы, до полных прогонов гейта по исходам: отказ по тексту.
    if _run_gates(conn, task_id,
                  [lambda: scenario_limit.scenario_gate(conn, task_id, t)]):
        return False
    # Гейт неослабления по исходам (SPEC 01M5CJVB5B5V55PQQVR2QRHWZN,
    # требование 1) — за гейтом по тексту: дешёвый отказ по тексту идёт
    # раньше двух полных прогонов набора.
    if _outcome_integrity_gate_refuses(conn, task_id, t, branch):
        return False
    if _review_rework_gate_refuses(conn, task_id, t, branch):
        return False
    # Сетевые адреса в `tests/` ветки (SPEC 01M4JN2EDQP8Q3WVYK0TS95ZVC,
    # требование 3) — до push на origin: инвариант 35 иначе краснеет только
    # в CI ветки. За прежними гейтами: старшинство их отказов не меняется.
    if _run_gates(conn, task_id, [lambda: _network_address_gate(conn, task_id, t)]):
        return False
    # Сжатие и перебазирование — после всех рубежей, перед отправкой (SPEC
    # 01M5WDB7JY0VJGHVKCABA2QC5T, требование 7): рубежи видели коммиты роли.
    prepared = None
    if delivery.get("squash_before_mr") is True and not t["is_canary"]:
        prepared = _prepare_branch(conn, task_id, t, state, delivery,
                                   rebase and pulled == "pulled")
        if not isinstance(prepared, pull.Prepared):
            return False
    # Сверка головы на origin (ADR-0015, требование 2) — не для канареечной
    # задачи (SPEC 01M1NEEWH5K1XPFRDGRMPYSBXJ, требование 11/AC-11): её
    # `verifying` не ждёт CI и не читает origin (`canary._kill_at_verifying`
    # убивает задачу сразу по входу) — push на origin-заглушку
    # (`canary.ORIGIN_STUB_URL`) гарантированно проваливается по
    # построению, не по сбою, тем же исключением, что раньше стояло на
    # входе `review()`.
    if not t["is_canary"]:
        if _run_gates(conn, task_id, [lambda: _origin_push_gate(conn, task_id, t)]):
            # Отказ и эскалация отправки возвращают локальную ветку к
            # коммитам роли (требование 16).
            if prepared is not None:
                pull.restore_branch(conn, task_id, t, prepared)
            return False
    if _acceptance_run_refuses(conn, task_id, t, tdir, target, branch):
        return False
    # До смены состояния — тем же приёмом, что `apply_spec_budget` перед
    # `spec_gate` выше: потолок обязан устояться до того, как задача
    # продолжит тратить деньги (ADR-0014 п.3).
    _apply_plan_budget(conn, task_id, t, plan_meta)
    # Канал PLAN зависимостей мержа (SPEC 01M44EP0D47F498TEE08MNGBYT,
    # требование 3) — тем же местом и тем же правилом, что бюджет из PLAN:
    # отказ значения пишется в журнал и переход не останавливает.
    merge_after.apply_plan(conn, task_id, t, plan_meta, plan_text)
    store.update_task(conn, task_id, verifying_attempts=0)
    store.set_state(conn, task_id, "verifying", "fsm",
                    expected_state=state, detail="MR готов — жду зелёного CI ветки")
    return False
