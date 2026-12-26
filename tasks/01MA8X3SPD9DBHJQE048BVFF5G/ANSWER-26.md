---
task: 01MA8X3SPD9DBHJQE048BVFF5G
type: answer
author_role: operator
status: ready
schema_version: 2
---

# ANSWER-26: ответ Оператора

## Ответы

Оператор 26.12 разрешил следующий шаг разработчика по одному сводному пакету до первого ревью. Основание — код 554eb84fb49689e2399aa27cb1bde39f2dacd94b, PLAN и документы 01a667ca33faf3b618a4254822894e324a00fdb9. Рамка задачи установлена пультом $125, израсходовано $96,01. Новых требований, прав менять SPEC, тесты или снимать ограничения нет. Завершить взаимосвязанные исправления за этот шаг, не запускать другие роли. Сохранить результаты ANSWER-23–25, включая оба вопроса, паузу пары, все проверки, учёт, происхождение разрешения и неизменное приложение PLAN. Независимую матрицу перед ревью повторит сессия Оператора. Установленный ранее лок f39dd45c665a10613d7dfdeee2d74b5cb0423962 остаётся действующим.

Расширение зон разрешено: orchestrator/advance_gates/outcome_integrity.py, orchestrator/fsm_merge_gate.py, orchestrator/verify.py, orchestrator/pull.py, orchestrator/budget.py, orchestrator/spend.py, orchestrator/canary.py

По правам этапа разрешены только необходимые места обработки пересмотра в перечисленных модулях. Оставь ненужные файлы нетронутыми. В действующем единственном разделе PLAN «## Расширение зон» сохрани все три старых пути и добавь в ту же строку «Пути: » через запятые фактически необходимые новые пути из мандата, с обоснованием ниже. Второго раздела не добавлять. Сессия завершит оформление согласованного расширения на основании итогового PLAN через пульт. Команды зон, approve, git push, смена пина, полный набор и редактирование тестов не поручаются.

### Единый пакет доработки

1. AC-5/10. В store.set_state 1452 и _checkpoint_return 2669 пересмотр зависит от флага отдельных вызывающих. Свести решение о содержательном возврате к одному правилу. Не считать каждый вход в in_dev новой правкой. После порога конфликт слияния, неприменимое приложение, сломанная проверка результата на verifying, конфликт pull из acceptance, verify-fail до предела и на пределе требуют сохраняемого пересмотра до следующего платного шага. В одной транзакции записать причину, состояние, актуальную основу и один новый ID, закрыть прежнее разрешение при новом возврате. Сохранить независимые счётчики, расходы, маркер вопроса роли, штатные блокировки, ограничения приёмки и целостности. Технический отказ merge без конфликтующих файлов сохраняет merge_gate. Не ломать первую выдачу, незавершённый технический шаг, обычное успешное продвижение и уже пройденные reject. Аудировать также косвенные возвраты через эскалацию и approve, канарейку, защищённый конфликт, сдвиг базы внешнего MR, повтор после устранения технической ошибки.

2. AC-11. При совпадении исчерпания бюджета с открытым пересмотром снятие финансового препятствия не разрешает доработку. Случай $50 из $50 и явное повышение до $51 должен сохранить состояние escalated, тот же ID и исходное основание до явного решения. Не выдавать право через побочный переход или синтетический ответ. Сохранить прежнюю семантику бюджета там, где пересмотра нет. Только пульт Оператора меняет бюджет.

3. AC-12. Старая БД с reviewed_iter=7 и неполной историей блокирует run в in_dev или review без достижимого --review-once. Старый третий подтверждённый возврат тоже остаётся без выхода. Сохранить бесплатную обработку уже готового документа и проверки CI. Когда действительно нужна новая выдача, обеспечить идемпотентное открытие пересмотра под lease до неё и достижимое решение без ручной правки БД. Сохранить разницу между счётом и верхней границей, не изменять завершённые задачи. Документ PLAN с чужой ролью в REVIEW нельзя считать доказательством, даже если совпали ID, номер и статус. Проверять опору одобрения SPEC по журналу, включая прямой маршрут без этапа тестов. Повторный вход в tests_writing не замещает согласованную опору. Не подменять отсутствующее доказательство текущей головой.

4. AC-9. PermissionError при создании процесса до запуска ошибочно оставляет started=true, хотя повтор состоялся один раз. Сохранить предыдущее разрешение при доказанном отказе до запуска, включая EACCES. Для неопределённого исхода не допускать двойной выдачи, учесть оплаченные технические попытки, не терять штатные фиксации.

5. AC-11/13. Цена задачи, цена попытки и их пределы независимы. Привести status, show и watch к достоверному представлению фактических данных. Отличить известный ноль, неизвестную цену UNKNOWN/LOST/UNCHARGED, оценку ESTIMATED и перерасход попытки. Не терять неопределённость при закрытии попытки и новом возврате. При $12,25 из $50 с резервом оценки $5 не показывать $37,75 как доступные. При $1,25 из разрешённого $1 показать фактический перерасход $0,25 либо явно фактический расход и предел попытки. Блокировка следующей оплаты обязательна. В watch показывать снимок на момент события с ID, версией, счётом, последним номером, причиной, расходом, остатком и следующим действием, одно уведомление на событие. Новое открытие не меняет предыдущее сообщение.

### Воспроизведение

Далее четыре исходника независимых диагностических опытов. Они являются данными для воспроизведения, не входят в лок и не публикуются отдельными файлами. Исходно 19 расхождений, один положительный контроль технического сбоя. При самостоятельной проверке использовать только изолированную временную копию, рядом оригинальный test_review_checkpoint_routes.py и markers.py закреплённой планки. Не изменять исходные тесты и не подгонять реализацию под текст проб. Сверять поведение со SPEC и прошлыми ответами. Пробные суммы и повышение бюджета только в тестовых временных БД с имитаторами. Проверить адресно, без параллельных тяжёлых прогонов. Дать фактический перечень результатов и границ проверки. При расхождении опыта с договором дать конкретное свидетельство до изменения договора.

### test_gaps.py

~~~python
"""Отдельная диагностика #573. Нужен соседний test_review_checkpoint_routes.py."""
import json
import re
from contextlib import closing
from types import SimpleNamespace
from unittest.mock import patch

import pytest
import test_review_checkpoint_routes as routes
from test_review_checkpoint_routes import cycle, no_paid_step
from orchestrator import catalog, config, fsm, fsm_merge_gate as merge, runner, store
from orchestrator.advance_gates import outcome_integrity as integrity


def snapshot(env, label, **extra):
    facts = routes.facts_for(env)
    cp, attempt = facts["checkpoint"] or {}, facts["attempt"] or {}
    print(json.dumps(dict(case=label, state=facts["state"],
                          count=facts["history"]["count"],
                          last=facts["history"]["last_iteration"],
                          incomplete=facts["history"]["incomplete"],
                          checkpoint=cp.get("id"), reason=cp.get("reason"),
                          attempt=attempt.get("checkpoint_id"), stage=attempt.get("stage"),
                          spent=facts["spent_usd"], attempt_cost=attempt.get("spent_usd"),
                          **extra), ensure_ascii=False))
    return facts


def test_ac12_already_returned(cycle, no_paid_step):
    """Старая задача уже ждёт разработки. Нового вердикта или reject нет."""
    cycle.set_state("in_dev", reviewed_iter=7)
    cycle.write_plan("draft")
    with routes.earlier_database(cycle, 7):
        with closing(store.db()) as conn:
            store.migrate(conn)
        before = snapshot(cycle, "legacy-migrated")
        h = before["history"]
        assert h["count"] == 0 and h["last_iteration"] == 7 and h["incomplete"]
        run = routes.outcome(runner.cmd_run, cycle.TASK, "legacy-A")
        advance = routes.outcome(fsm.cmd_advance, cycle.TASK, "legacy-B")
        after = snapshot(cycle, "legacy-held", run=run, advance=advance)
        assert after["history"] == h and after["spent_usd"] == before["spent_usd"]
        assert after["state"] == "escalated" and after["checkpoint"], (
            "Порог возможен, но нет основания для --review-once без нового вердикта", after)
        key = after["checkpoint"]["id"]
        assert key and after["attempt"] is None
        text = routes.operator_text(after).replace("incomplete=false", "incomplete=true")
        text = (text.split("### Динамика")[0] + "### Динамика\n"
                "Нет подтверждённых вердиктов. Последний номер 7, история и цены шагов "
                "неизвестны. Задача уже в разработке.\n### Диагноз" + text.split("### Диагноз")[1])
        result = routes.approve_once(cycle, key, routes.submit(cycle, text))
        done = snapshot(cycle, "legacy-resolved", result=result)
        assert done["state"] == "in_dev" and done["attempt"]["checkpoint_id"] == key
        assert done["history"] == h and done["attempt"]["started"] is False


@pytest.mark.parametrize("source", ["merge-conflict", "appendix"])
def test_ac5_automatic_merge_return(cycle, no_paid_step, tmp_path, source):
    """Реальный обработчик возврата. Имитируются вход Git и уборка scratch."""
    routes.accepted(cycle)
    assert cycle.state() == "acceptance"
    cycle.capture(fsm.cmd_approve, cycle.TASK)
    before = routes.facts_for(cycle)
    assert before["state"] == "merge_gate" and before["history"]["count"] == 3
    assert not before["checkpoint"] and not before["attempt"]
    ctx = merge.repo_context.resolve(config.DEFAULT_TARGET)
    path = "src/conflict.py" if source == "merge-conflict" else "tests/test_invariants.py"
    with closing(store.db()) as conn, patch.object(merge, "_drop_scratch_worktree") as drop:
        if source == "merge-conflict":
            original = merge.gitcmd.in_repo
            seen = []

            def simulated_git(repo, *args, **kw):
                if repo != tmp_path:
                    return original(repo, *args, **kw)
                seen.append(args)
                assert args in [("diff", "--name-only", "--diff-filter=U"), ("merge", "--abort")]
                return SimpleNamespace(returncode=0, stdout=path if args[0] == "diff" else "", stderr="")

            with patch.object(merge.gitcmd, "in_repo", simulated_git):
                merge._handle_merge_conflict(conn, cycle.TASK, "merge_gate", cycle.task_row()["branch"],
                                             SimpleNamespace(stderr="conflict"), tmp_path, ctx)
            assert seen == [("diff", "--name-only", "--diff-filter=U"), ("merge", "--abort")]
        else:
            merge._return_inapplicable_appendix(conn, cycle.TASK, "merge_gate",
                                                SimpleNamespace(paths=[path]), "hunk failed", tmp_path, ctx)
        drop.assert_called_once_with(ctx, tmp_path)
    after = snapshot(cycle, source)
    assert after["history"] == before["history"] and after["spent_usd"] == before["spent_usd"]
    assert after["state"] == "escalated" and after["checkpoint"], (
        "Возврат из merge_gate не создал пересмотр до следующей команды", after)
    assert after["checkpoint"]["id"] and path in after["checkpoint"]["reason"]


def test_ac5_verifying_return_after_permit(cycle):
    """Новая доработка после возврата из verifying требует собственного ID."""
    first = routes.open_gate(cycle)
    routes.authorize_one(cycle, first)
    with patch.object(runner, "spawn_agent", side_effect=[routes.fake_step(0.5)]) as issued:
        routes.outcome(runner.cmd_run, cycle.TASK, "verify-A")
        assert issued.call_count == 1
    cycle.capture(fsm.cmd_advance, cycle.TASK)
    before = snapshot(cycle, "before-verifying")
    assert before["state"] == "verifying" and before["attempt"]["stage"] == "reviewer"
    refusal = SimpleNamespace(action=integrity.BROKEN_REFUSAL_ACTION,
                              detail="сломано правкой: tests/test_a.py::test_case", hint="")
    with patch.object(integrity, "_verifying_refusal", return_value=refusal) as injected:
        result = routes.outcome(fsm.cmd_advance, cycle.TASK)
        assert injected.call_count == 1, result
    after = snapshot(cycle, "broken-verifying", result=result)
    assert after["spent_usd"] == before["spent_usd"] and after["history"] == before["history"]
    assert after["state"] == "escalated" and after["checkpoint"] and not after["attempt"], after
    assert after["checkpoint"]["id"] != first["checkpoint"]["id"]


def test_ac13_actual_unknown(cycle):
    """Настоящий учёт UNKNOWN без подстановки NULL в tasks.spent_usd."""
    opened = routes.open_gate(cycle)
    routes.authorize_one(cycle, opened)
    with patch.object(runner, "spawn_agent", side_effect=[routes.fixtures.FakeProc(["готово\n"], 0)]) as issued:
        result = routes.outcome(runner.cmd_run, cycle.TASK, "unknown-A")
        assert issued.call_count == 1, result
    with closing(store.db()) as conn:
        assert any(s["action"] == "agent cost UNKNOWN" for s in store.task_steps(conn, cycle.TASK))
    after = snapshot(cycle, "actual-unknown")
    assert after["attempt"]["spent_usd"] is None
    cards = {"status": cycle.capture(catalog.cmd_status),
             "show": cycle.capture(catalog.cmd_show, cycle.TASK)}
    print(json.dumps(cards, ensure_ascii=False))
    missing = [name for name, card in cards.items() if not re.search(
        r"(расход\w*|потрач\w*|стоимост\w*|цена|spent|остаток)[^\n]{0,70}"
        r"(неизвест\w*|нет данных|не определ\w*|н/д|не указан\w*|нет сведений|\?)"
        r"|неизвест\w* (стоимост\w*|цена|расход\w*)", card.lower())]
    assert not missing, ("Цена попытки неизвестна, карточка не сообщает об этом", missing)
~~~

### test_returns.py

~~~python
"""Дополнительные опыты #573. Только временный стенд из соседнего файла планки."""
import json
from contextlib import closing, contextmanager
from types import SimpleNamespace
from unittest.mock import patch

import pytest

import test_review_checkpoint_routes as routes
from test_review_checkpoint_routes import cycle, no_paid_step
from orchestrator import budget, config, fsm, fsm_merge_gate, gitcmd, pull, runner, store, verify


def _saved(env, label, **extra):
    data = routes.facts_for(env)
    row = env.task_row()
    cp, attempt = data["checkpoint"] or {}, data["attempt"] or {}
    print(json.dumps(dict(case=label, state=data["state"], count=data["history"]["count"],
                          checkpoint=cp.get("id"), reason=cp.get("reason"),
                          attempt=attempt.get("checkpoint_id"), stage=attempt.get("stage"),
                          verify_fails=row["verify_fails"], spent=data["spent_usd"],
                          budget=data["budget_usd"], **extra), ensure_ascii=False))
    return data


def _journal(env):
    with closing(store.db()) as conn:
        return [dict(r) for r in store.task_steps(conn, env.TASK)]


def _assert_return(before, after, reason):
    assert after["history"] == before["history"]
    assert after["spent_usd"] == before["spent_usd"]
    for key in ("accept_rejects", "review_iters"):
        assert after[key] == before[key]
    assert after["state"] == "escalated" and after["checkpoint"], after
    assert after["attempt"] is None and after["checkpoint"]["id"]
    assert after["checkpoint"]["id"] != (before["attempt"] or {}).get("checkpoint_id")
    assert reason in after["checkpoint"]["reason"], after


@contextmanager
def _merge_inputs(tmp_path, conflict):
    """Подмена только ответов Git о списке файлов и отмене конфликта."""
    original, seen = gitcmd.in_repo, []
    listing = ("diff", "--name-only", "--diff-filter=U")
    abort = ("merge", "--abort")

    def respond(repo, *args, **kwargs):
        if repo != tmp_path:
            return original(repo, *args, **kwargs)
        seen.append(args)
        assert args == listing or (conflict and args == abort), args
        return SimpleNamespace(stdout=conflict if args == listing else "", stderr="", returncode=0)

    with patch.object(gitcmd, "in_repo", respond):
        yield
    assert seen == ([listing, abort] if conflict else [listing]), seen


def test_acceptance_pull_conflict_needs_review_and_role_answer(cycle, no_paid_step, tmp_path):
    """Возврат к разработчику из acceptance совмещает два независимых требования."""
    routes.accepted(cycle)
    before = routes.facts_for(cycle)
    assert before["state"] == "acceptance" and before["history"]["count"] == 3
    path = "src/checkout.py"
    error = SimpleNamespace(returncode=1, stdout="CONFLICT (content)", stderr="")
    with closing(store.db()) as conn, _merge_inputs(tmp_path, path):
        pull._handle_merge_failure(conn, cycle.TASK, "acceptance", cycle.task_row()["branch"],
                                   "main", error, tmp_path)
    after = _saved(cycle, "acceptance-pull")
    marks = [s for s in _journal(cycle) if s["action"] == pull.PULL_CONFLICT_ROLE_STEP_MARKER]
    assert len(marks) == 1 and path in marks[0]["detail"], marks
    _assert_return(before, after, path)


def test_merge_infrastructure_failure_does_not_consume_review(cycle, no_paid_step, tmp_path):
    """Ошибка merge без конфликтующих файлов оставляет гейт для технического повтора."""
    routes.accepted(cycle)
    cycle.capture(fsm.cmd_approve, cycle.TASK)
    before = routes.facts_for(cycle)
    assert before["state"] == "merge_gate" and before["history"]["count"] == 3
    ctx = fsm_merge_gate.repo_context.resolve(config.DEFAULT_TARGET)
    failed = SimpleNamespace(returncode=1, stdout="", stderr="temporary index failure")
    with closing(store.db()) as conn, _merge_inputs(tmp_path, ""), patch.object(
            fsm_merge_gate, "_drop_scratch_worktree") as cleanup:
        with pytest.raises(SystemExit, match="temporary index failure"):
            fsm_merge_gate._handle_merge_conflict(conn, cycle.TASK, "merge_gate",
                                                  cycle.task_row()["branch"], failed, tmp_path, ctx)
        cleanup.assert_called_once_with(ctx, tmp_path)
    after = _saved(cycle, "technical-merge-failure")
    assert after == before
    assert not any(s["action"] == "пересмотр открыт" for s in _journal(cycle))


@pytest.mark.parametrize("prior", [0, config.LIMIT_REVIEW_ITERS - 1], ids=["first", "limit"])
def test_human_verify_fail_preserves_independent_limit(cycle, prior):
    """Профиль human моделируется без внешнего проекта. Команда и FSM настоящие."""
    cycle.set_state("review", verify_fails=prior)
    opened = routes.open_gate(cycle)
    routes.authorize_one(cycle, opened)
    with patch.object(runner, "spawn_agent", side_effect=[routes.fake_step(0.5)]) as issued:
        reply = routes.outcome(runner.cmd_run, cycle.TASK, "test-developer")
        assert issued.call_count == 1, reply
    cycle.capture(fsm.cmd_advance, cycle.TASK)
    assert cycle.state() == "verifying"
    name, reason = "operatorcheck", "не сохранён результат проверки"
    with patch.object(verify, "checks", return_value=[name]), patch.object(
            runner, "spawn_agent", side_effect=AssertionError("повторная выдача")) as extra:
        response = routes.outcome(fsm.cmd_advance, cycle.TASK)
        with closing(store.db()) as conn:
            waiting = verify.current_wait(conn, cycle.TASK)
            assert waiting and waiting.name == name, response
        before = routes.facts_for(cycle)
        assert before["attempt"]["stage"] == "reviewer" and before["spent_usd"] == 0.5
        result = routes.outcome(verify.cmd_verify_fail, cycle.TASK, name, reason)
        extra.assert_not_called()
    after = _saved(cycle, f"verify-fail-{prior + 1}", result=result)
    assert cycle.task_row()["verify_fails"] == prior + 1
    failures = [s for s in _journal(cycle) if s["action"] == verify.FAIL_ACTION]
    assert len(failures) == 1 and reason in failures[0]["detail"]
    if prior + 1 == config.LIMIT_REVIEW_ITERS:
        assert any(s["action"] == "state -> escalated" and "лимит возвратов verify-fail" in s["detail"]
                   for s in _journal(cycle)), result
    _assert_return(before, after, reason)


def test_budget_raise_with_exhausted_budget_keeps_review_resolvable(cycle, no_paid_step):
    """Порог и реальное исчерпание действуют одновременно. Не путать с ростом при $0."""
    routes.accepted(cycle)
    assert cycle.state() == "acceptance"
    with closing(store.db()) as conn:
        store.charge(conn, cycle.TASK, 50)
        assert budget.budget_block(store.get_task(conn, cycle.TASK))
    cycle.capture(fsm.cmd_reject, cycle.TASK, "нужна правка после сверки")
    before = _saved(cycle, "budget-before")
    assert before["state"] == "escalated" and before["checkpoint"]
    assert before["spent_usd"] == before["budget_usd"] == 50
    result = routes.outcome(budget.cmd_budget, cycle.TASK, "51")
    after = _saved(cycle, "budget-after", result=result)
    assert after["budget_usd"] == 51 and after["spent_usd"] == 50
    assert after["history"] == before["history"] and after["attempt"] is None
    assert after["checkpoint"] == before["checkpoint"] and after["state"] == "escalated", after
    _, reply = routes.authorize_one(cycle, after, amount=1)
    authorized = _saved(cycle, "budget-explicit-permission", result=reply)
    assert authorized["state"] == "in_dev" and authorized["checkpoint"] is None
    assert authorized["attempt"]["checkpoint_id"] == before["checkpoint"]["id"]
    assert not authorized["attempt"]["started"] and authorized["spent_usd"] == 50
~~~

### test_prices.py

~~~python
"""Разовая диагностика AC-11/13. Нужен соседний test_review_checkpoint_routes.py."""
import contextlib
import io
import re
import sys
from types import SimpleNamespace
from unittest.mock import patch

import pytest

import test_review_checkpoint_routes as routes
from test_review_checkpoint_routes import cycle
from orchestrator import budget, catalog, config, fsm, runner, session, spend, store, watch
from tests.sandbox import FakeProc, patch_sleep


def _permitted(env, limit=5):
    # Отличим цену шага от суммы задачи и от суммы разрешения.
    env.set_state("review", spent_usd=12.25)
    opened = routes.open_gate(env)
    assert opened["state"] == "escalated" and opened["history"]["count"] == 3
    assert (opened["spent_usd"], opened["budget_usd"]) == (12.25, 50)
    _, output = routes.authorize_one(env, opened, amount=limit)
    after = routes.facts_for(env)
    assert after["state"] == "in_dev" and not after["checkpoint"], output
    permit = after["attempt"]
    assert permit["checkpoint_id"] == opened["checkpoint"]["id"]
    assert permit["stage"] == "developer" and not permit["started"]
    assert permit["spent_usd"] == 0 and permit["limit_usd"] == limit
    return opened


def _steps(env):
    with contextlib.closing(store.db()) as conn:
        return [dict(s) for s in store.task_steps(conn, env.TASK)]


def _cards(env):
    before = routes.facts_for(env)
    cards = {"status": env.capture(catalog.cmd_status),
             "show": env.capture(catalog.cmd_show, env.TASK)}
    assert routes.facts_for(env) == before
    assert all(env.TASK in card for card in cards.values())
    print("CARDS", cards)
    return cards


def _unknown(text):
    label = r"(?:расход\w*|потрач\w*|стоимост\w*|цен[аы]|spent|остат\w*)"
    missing = r"(?:неизвест\w*|нет данных|не определ\w*|н/д|не указан\w*|не учтен\w*|не учтён\w*|\?)"
    return bool(re.search(rf"{label}[^\n]{{0,60}}{missing}|{missing}[^\n]{{0,30}}{label}", text, re.I))


def _money(text, value):
    # Принимаем $1, $1.00 и $1,0000, исключаем совпадения внутри $11.00.
    literal = re.escape(f"{value:.2f}".rstrip("0").rstrip("."))
    suffix = r"(?:\.0+)?" if float(value).is_integer() else "0*"
    return bool(re.search(rf"(?<![\d.]){literal}{suffix}(?!\d|\.\d)", text.replace(",", ".")))


def _after_development(env):
    assert routes.facts_for(env)["attempt"]["stage"] == "reviewer"
    for target in ("verifying", "review"):
        output = routes.outcome(fsm.cmd_advance, env.TASK)
        assert env.state() == target, output


def _watch_start(env):
    with contextlib.closing(store.db()) as conn:
        return store.register_observation(conn, "artel", "codex", "fixture",
                                          session.resolve_session_id(None), [env.TASK])


def _watch_read(env, observation):
    """Реальный курсор, второй пустой опрос, локальные уведомления в stdout."""
    before = routes.facts_for(env)
    platform = SimpleNamespace(**dict(vars(sys), platform="linux"))
    stream = io.StringIO()
    widths = []

    def tick(_):
        widths.append(len(stream.getvalue().splitlines()))
        if len(widths) == 2:
            with contextlib.closing(store.db()) as conn:
                store.stop_observation(conn, observation)
        assert len(widths) <= 2, stream.getvalue()

    with patch.object(watch, "sys", platform), patch_sleep(watch, tick), \
            contextlib.redirect_stdout(stream):
        watch.cmd_watch(["--observation", observation, "--events", "gates", "--notify"])
    assert len(widths) == 2 and routes.facts_for(env) == before
    output = stream.getvalue()
    print("WATCH", output)
    return [line for line in output.splitlines()
            if line.startswith("уведомление:") and env.TASK in line]


@pytest.mark.parametrize("account", ["LOST", "ESTIMATED"])
def test_ac11_interrupted_stream_preserves_price_and_blocks_retry(cycle, account):
    """Обрыв без usage теряет цену. Обрыв с usage без тарифа расходует верхнюю оценку."""
    estimate = config.STEP_COST_ESTIMATE_USD
    first = _permitted(cycle, limit=estimate)
    cycle.write_plan("draft")

    def broken_stream():
        if account == "ESTIMATED":
            yield '{"type":"assistant","message":{"usage":{"input_tokens":17},"content":[]}}\n'
        else:
            yield "начат шаг без usage\n"
        raise OSError("обрыв потока до результата")

    with patch.object(spend, "role_tariff", return_value=None), \
            patch.object(runner, "spawn_agent", side_effect=[FakeProc(broken_stream(), 0)]) as issued:
        output = routes.outcome(runner.cmd_run, cycle.TASK, "interrupted-A")
        assert issued.call_count == 1, output
        steps = _steps(cycle)
        assert any(s["actor"] == "developer" and s["action"] == "agent log INCOMPLETE"
                   for s in steps), output
        assert sum(s["action"] == "agent cost " + account for s in steps) == 1, steps[-8:]
        current = routes.facts_for(cycle)
        permit = current["attempt"]
        assert current["state"] == "in_dev" and permit["stage"] == "developer"
        assert permit["checkpoint_id"] == first["checkpoint"]["id"]
        assert current["spent_usd"] == 12.25 and current["budget_usd"] == 50
        assert permit["spent_usd"] == (None if account == "LOST" else estimate)
        row = cycle.task_row()
        assert row["spent_estimate_usd"] == (0 if account == "LOST" else estimate)
        refused = routes.outcome(runner.cmd_run, cycle.TASK, "interrupted-B")
        assert issued.call_count == 1 and routes.facts_for(cycle) == current, refused
    print("ACCOUNT", account, permit, refused)
    cards = _cards(cycle)
    if account == "LOST":
        assert _unknown(refused), refused
        missing = [key for key, body in cards.items() if not _unknown(body)]
        assert not missing, ("LOST не виден", missing, cards)
    else:
        assert re.search(r"сумм\w* попытки|лимит\w* попытки", refused, re.I), refused
        remaining = row["budget_usd"] - budget.task_spent(row)
        assert remaining == 50 - 12.25 - estimate
        missing = [key for key, body in cards.items()
                   if not (_money(body, remaining) and re.search(r"оцен|верхн", body, re.I))]
        assert not missing, ("Карточка не отличает верхнюю оценку от точной цены "
                             "или показывает остаток без оценки", remaining, missing, cards)


def test_ac13_unpriced_reviewer_after_true_zero_and_return(cycle):
    """Честный ноль допускает ревью, неизвестная цена ревью не стирается новым возвратом."""
    first = _permitted(cycle)
    missing_cost = FakeProc(['{"type":"result","result":"готово"}\n'], 0)
    with patch.object(runner, "spawn_agent", side_effect=[routes.fake_step(0), missing_cost]) as issued:
        output = routes.outcome(runner.cmd_run, cycle.TASK, "zero-dev")
        assert issued.call_count == 1, output
        assert routes.facts_for(cycle)["attempt"]["spent_usd"] == 0
        assert not any(_unknown(body) for body in _cards(cycle).values())
        _after_development(cycle)
        cycle.write_review("approved", 4)
        output = routes.outcome(runner.cmd_run, cycle.TASK, "no-price-review")
        assert issued.call_count == 2, output
    assert sum(s["actor"] == "reviewer" and s["action"] == "agent cost UNCHARGED"
               for s in _steps(cycle)) == 1
    completed = routes.facts_for(cycle)
    assert completed["attempt"]["stage"] == "finished" and completed["attempt"]["spent_usd"] is None
    before = _cards(cycle)
    cycle.capture(fsm.cmd_advance, cycle.TASK)
    assert cycle.state() == "acceptance"
    obs = _watch_start(cycle)
    routes.reject_at(cycle, "acceptance")
    after = routes.facts_for(cycle)
    assert after["state"] == "escalated" and after["history"]["count"] == 4
    current = after["checkpoint"]["id"]
    assert current != first["checkpoint"]["id"] and after["spent_usd"] == 12.25
    cards = _cards(cycle)
    notices = [line for line in _watch_read(cycle, obs) if current in line]
    assert len(notices) == 1, notices
    missing = [(phase, key) for phase, group in (("finished", before), ("return", cards),
                                                ("watch", {"opened": notices[0]}))
               for key, text in group.items() if not _unknown(text)]
    assert not missing, ("После принятого ревью теряется сигнал UNCHARGED", missing, cards, notices)


def test_ac11_overrun_shown_separately_from_task_balance(cycle):
    """Цена $1.25 превышает разрешённый доллар при остатке задачи $36.50."""
    _permitted(cycle, limit=1)
    with patch.object(runner, "spawn_agent", side_effect=[routes.fake_step(1.25)]) as issued:
        paid = routes.outcome(runner.cmd_run, cycle.TASK, "overrun-dev")
        assert issued.call_count == 1, paid
        _after_development(cycle)
        before = routes.facts_for(cycle)
        assert before["attempt"]["spent_usd"] == 1.25
        assert (before["spent_usd"], before["budget_usd"]) == (13.50, 50)
        refused = routes.outcome(runner.cmd_run, cycle.TASK, "overrun-review")
        assert issued.call_count == 1 and routes.facts_for(cycle) == before, refused
        assert "попытк" in refused.lower() and "исчерпан" in refused.lower(), refused
    cards = _cards(cycle)
    print("OVERRUN", paid, refused)
    assert all(_money(text, 36.50) for text in cards.values())
    reports = [paid, refused, *cards.values()]
    shown = any((re.search(r"перерасход|превыш", text, re.I) and _money(text, 0.25)) or
                ("попытк" in text.lower() and _money(text, 1.25)
                 and re.search(r"(?:лимит|из|/|до|сумм\w* попытки)\s*[:=]?\s*\$?1(?:[.,]0+)?\b(?![.,]\d)",
                               text, re.I)) for text in reports)
    assert shown, ("Не показан фактический перерасход попытки $0.25 или расход $1.25 из $1", reports)


def test_ac13_watch_second_checkpoint_has_its_own_basis_and_balance(cycle):
    """Два возврата и одно разрешение между ними. Отказы и повторное чтение не дублируют события."""
    cycle.set_state("review", spent_usd=12.25)
    routes.accepted(cycle)
    obs = _watch_start(cycle)
    routes.reject_at(cycle, "verifying")
    first = routes.facts_for(cycle)
    old = first["checkpoint"]
    assert first["history"]["count"] == 3 and first["state"] == "escalated"
    routes.outcome(fsm.cmd_approve, cycle.TASK, cycle.versions["docs"])
    assert routes.facts_for(cycle) == first
    _, output = routes.authorize_one(cycle, first)
    assert cycle.state() == "in_dev", output
    with patch.object(runner, "spawn_agent",
                      side_effect=[routes.fake_step(0.5), routes.fake_step(0.75)]) as issued:
        routes.outcome(runner.cmd_run, cycle.TASK, "watch-dev")
        _after_development(cycle)
        cycle.write_review("approved", 7)
        output = routes.outcome(runner.cmd_run, cycle.TASK, "watch-review")
        assert issued.call_count == 2, output
    cycle.capture(fsm.cmd_advance, cycle.TASK)
    assert cycle.state() == "acceptance"
    routes.reject_at(cycle, "acceptance")
    second = routes.facts_for(cycle)
    new = second["checkpoint"]
    assert new["id"] != old["id"] and second["state"] == "escalated"
    assert (second["history"]["count"], second["history"]["last_iteration"]) == (4, 7)
    assert second["spent_usd"] == 13.50 and second["budget_usd"] == 50
    routes.outcome(runner.cmd_run, cycle.TASK, "watch-held")
    assert routes.facts_for(cycle) == second
    relevant = [s for s in _steps(cycle) if s["action"] in {"пересмотр открыт", "пересмотр решён"}]
    assert [s["action"] for s in relevant] == ["пересмотр открыт", "пересмотр решён", "пересмотр открыт"]
    notices = [line for line in _watch_read(cycle, obs) if old["id"] in line or new["id"] in line]
    assert len(notices) == 3, notices
    opened, resolved, again = notices
    assert old["id"] in opened and old["id"] in resolved and new["id"] in again
    assert old["reason"] in opened and new["reason"] in again and "review_once" in resolved
    assert old["id"] not in again and new["id"] not in opened
    assert all(new[k][:7] in again for k in ("code_sha", "spec_sha", "docs_sha")), again
    visible = again.lower()
    for value in (cycle.TASK, new["id"], new["code_sha"], new["spec_sha"], new["docs_sha"]):
        visible = visible.replace(value.lower(), "")
    checks = {"счёт": bool(re.search(r"(?<!\d)4(?!\d)", visible)),
              "последний номер": bool(re.search(r"(?<!\d)7(?!\d)", visible)),
              "расход": _money(visible, 13.50), "остаток": _money(visible, 36.50),
              "действие": any(s in visible for s in ("заключен", "ответ", "answer", "решени"))}
    assert all(checks.values()), ("Новый пересмотр не даёт актуальную сводку", checks, again)
~~~

### test_restore.py

~~~python
"""Диагностика #573. Пять отдельных случаев, только временная БД и имитаторы."""
import json
import sqlite3
from contextlib import closing, contextmanager
from unittest.mock import patch

import test_review_checkpoint_routes as routes
from test_review_checkpoint_routes import cycle, no_paid_step

from orchestrator import config, fsm, gitcmd, runner, store


def reopened(env, label, **observed):
    """Проверить сохранённое состояние после нового входа и отдельным читателем."""
    with closing(store.db()) as conn:
        facts = store.review_checkpoint_facts(conn, env.TASK)
        events = [r["action"] for r in store.task_steps(conn, env.TASK)
                  if r["action"] in ("пересмотр открыт", "пересмотр решён")]
    assert routes.read_saved(env.TASK)[0] == facts
    attempt = facts["attempt"] or {}
    print(json.dumps(dict(case=label, state=facts["state"], history=facts["history"],
                          checkpoint=facts["checkpoint"], events=events, spent=facts["spent_usd"],
                          permit=attempt.get("checkpoint_id"), started=attempt.get("started"),
                          stage=attempt.get("stage"), price=attempt.get("spent_usd"),
                          **observed), ensure_ascii=False))
    return facts, events


@contextmanager
def legacy_three(env, *, wrong_document=False):
    """До первой миграции добавить только старые шаги, номера и версии Git.

    Два approved с последующим возвратом из merge_gate. Третий вердикт
    возвращает код в разработку. В отрицательном опыте вторая версия
    под именем REVIEW.md имеет правильные ID и статус, но это PLAN.
    """
    env.set_state("in_dev", reviewed_iter=3)
    env.write_review("changes_requested", 3)
    old_show = gitcmd.show
    versions = {}

    def read_version(rev, rel, **kwargs):
        if rev in versions and rel == f"tasks/{env.TASK}/REVIEW.md":
            return versions[rev], None
        return old_show(rev, rel, **kwargs)

    with routes.earlier_database(env, 3), patch.object(gitcmd, "show", read_version):
        # Никогда не открывать настоящий файл и не записывать новую схему.
        assert config.DB.name == "legacy-cycle.sqlite"
        with closing(sqlite3.connect(config.DB)) as db:
            assert not db.execute("SELECT 1 FROM sqlite_master WHERE name='review_checkpoint_state'").fetchone()
            db.execute("UPDATE tasks SET review_iters=1 WHERE id=?", (env.TASK,))

            def append(actor, action, detail):
                db.execute("INSERT INTO steps (task_id,target,ts,actor,action,detail,session_id) "
                           "SELECT id,target,created_at,?,?,?,'legacy' FROM tasks WHERE id=?",
                           (actor, action, detail, env.TASK))

            for number, status in enumerate(("approved", "approved", "changes_requested"), 1):
                sha = f"{number:040x}"
                contents = routes.fixtures.REVIEW_MD.format(task=env.TASK, status=status, iteration=number)
                if wrong_document and number == 2:
                    contents = contents.replace("type: review\n", "type: plan\n").replace(
                        "author_role: reviewer\n", "author_role: developer\n")
                    assert "type: plan\n" in contents and "author_role: developer\n" in contents
                versions[sha] = contents
                append("fsm", "state -> verifying", "код сдан")
                append("fsm", "state -> review", "проверка пройдена")
                if status == "approved":
                    append("fsm", "state -> acceptance", "ревью пройдено — вход в приёмку")
                else:
                    append("fsm", "state -> in_dev", "замечания ревью, итерация 1")
                append("fsm", "sha зафиксирован",
                       f"target=artel, sha={sha}, чисто=True, код={env.versions['code']}, артефакты={sha}")
                if status == "approved":
                    append("operator", "state -> merge_gate", "приёмка пройдена")
                    append("operator", "state -> in_dev", "возврат из merge_gate: уточнить исправление")
            db.commit()
        yield


def require_gate(env, before, label):
    """Отказ без возможности дать одноразовое разрешение оставляет тупик."""
    output = routes.outcome(runner.cmd_run, env.TASK, "restore-A")
    after, events = reopened(env, label, run=output)
    assert after["history"] == before["history"] and after["spent_usd"] == before["spent_usd"]
    assert after["state"] == "escalated" and after["checkpoint"] and not after["attempt"], (
        "Старой задаче недоступно штатное решение без нового вердикта", after)
    key = after["checkpoint"]["id"]
    assert key and events == ["пересмотр открыт"]
    replay = routes.outcome(runner.cmd_run, env.TASK, "restore-B")
    again, replay_events = reopened(env, label + "-repeat", run=replay)
    assert again == after and replay_events == events
    return after


def test_ac12_old_review_needs_next_step(cycle, no_paid_step):
    """Не принимать старый REVIEW повторно. Дать выход, когда нужен новый шаг."""
    cycle.set_state("review", reviewed_iter=7)
    cycle.write_review("approved", 7)
    with routes.earlier_database(cycle, 7):
        before, _ = reopened(cycle, "review-stale")
        assert before["history"]["count"] == 0 and before["history"]["incomplete"]
        output = routes.outcome(fsm.cmd_advance, cycle.TASK, "restore-stale")
        seen, _ = reopened(cycle, "review-stale-advance", advance=output)
        assert seen["history"] == before["history"] and seen["state"] in ("review", "escalated")
        require_gate(cycle, before, "review-stale-held")


def test_ac12_proven_third_return_restarts_once(cycle, no_paid_step):
    """Три подтверждённые версии. После старого возврата нет новых вердиктов."""
    cycle.write_plan("draft")
    with legacy_three(cycle):
        before, _ = reopened(cycle, "three-proven")
        history = before["history"]
        assert [(e["iteration"], e["status"]) for e in history["events"]] == [
            (1, "approved"), (2, "approved"), (3, "changes_requested")]
        assert history["count"] == 3 and not history["incomplete"]
        assert before["review_iters"] == 1 and before["accept_rejects"] == 0
        held = require_gate(cycle, before, "three-returned")
        key = held["checkpoint"]["id"]
        text = routes.operator_text(held)
        text = (text.split("### Динамика")[0] + "### Динамика\n"
                "Два approved с возвратом из merge_gate. Третий вердикт changes_requested. "
                "Учтено три ревью и один возврат с замечаниями. Расход $0, остаток $50.\n"
                "### Диагноз" + text.split("### Диагноз")[1])
        sha = routes.submit(cycle, text)
        result = routes.approve_once(cycle, key, sha)
        granted, events = reopened(cycle, "three-permitted", approve=result)
        assert granted["state"] == "in_dev" and not granted["checkpoint"]
        assert granted["attempt"]["checkpoint_id"] == key and not granted["attempt"]["started"]
        assert granted["history"] == history and granted["review_iters"] == 1
        assert events == ["пересмотр открыт", "пересмотр решён"]
        routes.approve_once(cycle, key, sha)
        assert reopened(cycle, "three-approval-repeated") == (granted, events)


def test_ac12_old_ready_plan_cannot_strand_reviewer(cycle, no_paid_step):
    """Бесплатные проверки старого PLAN допустимы, новый платный цикл требует решения."""
    cycle.set_state("in_dev", reviewed_iter=7)
    cycle.write_plan("ready")
    cycle.write_review("approved", 7)
    with routes.earlier_database(cycle, 7):
        before, _ = reopened(cycle, "old-ready")
        assert before["history"]["incomplete"] and before["history"]["last_iteration"] == 7
        first = routes.outcome(fsm.cmd_advance, cycle.TASK, "restore-ready")
        middle, _ = reopened(cycle, "old-ready-processed", advance=first)
        if middle["state"] == "verifying":
            second = routes.outcome(fsm.cmd_advance, cycle.TASK, "restore-ci")
            middle, _ = reopened(cycle, "old-ready-ci", advance=second)
        assert middle["history"] == before["history"]
        assert middle["state"] in ("in_dev", "review", "escalated")
        require_gate(cycle, before, "old-ready-held")


def test_ac12_wrong_document_is_not_a_proven_verdict(cycle, no_paid_step):
    """Версия PLAN разработчика вместо REVIEW не доказывает второй вердикт."""
    cycle.write_plan("draft")
    with legacy_three(cycle, wrong_document=True):
        facts, _ = reopened(cycle, "wrong-document")
        history = facts["history"]
        assert [e["iteration"] for e in history["events"]] == [1, 3], history
        assert history["count"] == 2 and history["last_iteration"] == 3
        assert history["incomplete"] and (
            history["possible_count"] is None or history["possible_count"] >= 3)
        held = require_gate(cycle, facts, "wrong-document-held")
        assert held["history"] == history


def test_ac9_spawn_denied_preserves_single_grant_on_restart(cycle):
    """ОС не создала процесс. Не терять стадию, повторное согласование не даёт вторую."""
    opened = routes.open_gate(cycle)
    key = opened["checkpoint"]["id"]
    sha, response = routes.authorize_one(cycle, opened)
    before, notices = reopened(cycle, "permission-issued", approve=response)
    assert notices == ["пересмотр открыт", "пересмотр решён"]
    assert before["attempt"]["checkpoint_id"] == key and not before["attempt"]["started"]
    with patch.object(runner, "spawn_agent", side_effect=PermissionError("EACCES before spawn")) as denied:
        try:
            refusal = routes.outcome(runner.cmd_run, cycle.TASK, "restore-denied")
        except PermissionError as error:
            refusal = str(error)
        assert denied.call_count == 1
    failed, events = reopened(cycle, "permission-denied", run=refusal)
    assert failed["spent_usd"] == before["spent_usd"] and events == notices
    routes.approve_once(cycle, key, sha)
    replay, events = reopened(cycle, "permission-replay")
    assert replay == failed and events == notices
    with patch.object(runner, "spawn_agent", side_effect=[routes.fake_step(0.5)]) as issued:
        retry = routes.outcome(runner.cmd_run, cycle.TASK, "restore-retry")
        assert issued.call_count == 1, retry
        repeat = routes.outcome(runner.cmd_run, cycle.TASK, "restore-other")
        assert issued.call_count == 1, repeat
    completed, events = reopened(cycle, "permission-retried", retry=retry, repeat=repeat)
    assert completed["attempt"]["checkpoint_id"] == key and completed["attempt"]["stage"] == "reviewer"
    assert completed["attempt"]["spent_usd"] == 0.5 and events == notices
    assert completed["spent_usd"] == before["spent_usd"] + 0.5
    assert failed["attempt"] == before["attempt"], "Выдача отмечена до создания процесса"
~~~

## Матрица неослабления

| Что меняется | Какое свойство сейчас держит | Остаётся ли свойство после изменения | Чем покрыто после | Решение |
|---|---|---|---|---|
| orchestrator/advance_gates/outcome_integrity.py | Возврат сломанного результата на исправление с причиной и запретом продвижения | Да | tests/test_review_checkpoint.py:99 | Сохранить отказ и учёт, связать с пересмотром |
| orchestrator/fsm_merge_gate.py | Сохранение конфликтов, запрет неприменимого приложения, технический повтор и очистка копии | Да | tests/test_review_checkpoint.py:99, tests/test_merge_gate_ci_wait.py:140 | При необходимости правки сохранить причину и пересмотр |
| orchestrator/verify.py | Ручной отказ, независимый счётчик и эскалация при пределе | Да | tests/test_review_checkpoint.py:99, tests/test_review_checkpoint.py:282 | Сохранить оба препятствия |
| orchestrator/pull.py | Конфликт подтяжки требует ответа роли, защищённые пути не снимаются | Да | tests/test_pull.py:285, tests/test_pull.py:307 | Совместить с пересмотром |
| orchestrator/budget.py | Исчерпание блокирует, повышение только по команде, сумма не теряется | Да | tests/test_review_checkpoint.py:282 | Устранять только финансовую причину |
| orchestrator/spend.py | Учёт суммы, оценки, неизвестной цены и отказ следующей оплаты | Да | tests/test_review_checkpoint.py:370, tests/test_review_checkpoint.py:342 | Сохранить учёт и в точности передать данные |
| orchestrator/canary.py | Изоляция канарейки, запрет самовольного разрешения и оплаты | Да | tests/test_canary_synthetic_answer.py:318, tests/test_review_checkpoint.py:192 | Исключить снятие пересмотра синтетическим ответом, не менять исход пробы и пин |
