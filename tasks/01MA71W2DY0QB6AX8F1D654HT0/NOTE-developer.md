## Выяснено
R3-F1 исправлен в runner: resolution.provider только для from_set или source=role_models; ярус и отсутствие модели используют однократный providers.for_role. Исходный HEAD b64d4a14b2d25229f859f0b32b77bfa09bd5f7a2. Разовый опыт на реальном resolve_task_role: оба назначения Codex при ярусе Claude до правки запускали/писали Claude, после — Codex. role_models, transient ANSWER-4, набор и Claude сохранились. Все 12 попыток ok; секретов/чужих опросов нет.

## Не сработало
Новых отказов нет. Известное ограничение sysctl не повторялось, согласно REVIEW iteration 3. ANSWER-5 не выдаётся за исполнение нового runner.

## Где остановился
82 passed, 4 subtests passed in 10.73s; plank-run 9 passed in 4.91s, rc=0, выкладка убрана. Карта регенерирована, diff --check чист. PLAN ready, R3-F1 fixed в реестре REVIEW (не accepted, вердикт не менялся). Тесты и планка не менялись. Runner SHA256 3551bc3f35b8fb5468d3735d8e120f66473893ec1d5ce1846e196f48d27d979c. Изменены runner и карта; код оставлен для автокоммита пульта. Guard PLAN и REVIEW: GUARD: ок (2 файлов), rc=0. Работа завершена, мержа и полного прогона нет.

## Чего не хватило
Provider разрешения модели через ярус относится к каталогу, а role_models учитывает назначение роли. Эта разница теперь явно описана в коде и PLAN.

Разовый опыт ANSWER-4 сохранён ниже для воспроизводимости, не добавлен в tests/ или планку. Выполнен с PYTHONPATH=. в переднем плане: до исправления без аргумента, после с --fixed. Все внешние эффекты изолированы фикстурой; каждая запись results относится к отдельной песочнице.

```python
import contextlib
import io
import json
import sys
from pathlib import Path
from types import SimpleNamespace
import pytest
from orchestrator import config, models, roles, runner, store
from tests.sandbox import TmpRootTest
from tests.test_runner_cli_journal import journal_attempt

real_provider = roles.provider
results = []
for case in ("control", "transient", "explicit_set", "role_default", "local_override"):
    with contextlib.ExitStack() as stack:
        output = io.StringIO()
        stack.enter_context(contextlib.redirect_stdout(output))
        sandbox = TmpRootTest()
        sandbox.setUp()
        stack.callback(sandbox.doCleanups)
        mp = stack.enter_context(pytest.MonkeyPatch.context())
        fixture = journal_attempt.__wrapped__(sandbox, mp)
        sample = next(fixture)
        stack.callback(lambda: next(fixture, None))
        chosen = "claude" if case == "role_default" else "codex"
        model = "claude-opus-5" if case in ("role_default", "local_override") else "gpt-6-astra"
        sample.selected.update(provider=chosen, model=model, from_set=case == "explicit_set")
        mp.setattr(roles, "provider", real_provider)
        mp.setattr(roles, "load", lambda: {"developer": {"provider": "claude"}})
        calls = []
        def load_local():
            calls.append(1)
            if case == "transient" and len(calls) == 1:
                raise models.ModelsError("temporary local read")
            return SimpleNamespace(role_providers={} if case in ("explicit_set", "role_default") else {"developer": chosen},
                                   role_models={} if case in ("explicit_set", "role_default") else {"developer": model})
        mp.setattr(models, "load_local", load_local)
        outcome = runner.run_agent_once(sample.conn, sample.task, "developer", "prompt-secret", 1, project=config.DEFAULT_TARGET)
        launched = Path(sample.launched[0][0][0]).name
        events = [dict(r) for r in store.task_steps(sample.conn, sample.task) if r["action"] in ("agent run started", "agent run finished")]
        labels = [r["detail"].split("исполнитель: ", 1)[1].split(", окружение:", 1)[0] for r in events]
        queries = [cmd for cmd, kw in sample.queries if cmd[0] != "git"]
        expected = runner.executor_journal_fields(chosen, model, chosen, "0.155.1" if chosen == "codex" else "2.1.283")
        matched = labels == [expected, expected] and queries == [(chosen, "--version")] and launched == chosen
        assert outcome[0] == "ok" and launched == chosen, (case, outcome, launched)
        assert "secret" not in "\n".join(r["detail"] for r in events)
        assert [r["action"] for r in events] == ["agent run started", "agent run finished"]
        assert "agent run started" in [r["action"] for r in sample.launched[0][1]]
        if "--fixed" in sys.argv:
            assert matched, (case, labels, queries, launched)
        results.append(dict(case=case, outcome=outcome[0], launch=launched, model=model, labels=labels, queries=queries,
                            local_reads=len(calls), matched=matched))
print(json.dumps(results, ensure_ascii=False, indent=2))
```


Разовый опыт R3-F1: до исправления без аргумента, после с --fixed.
```python
import contextlib
import io
import json
import sys
from pathlib import Path
import pytest
from orchestrator import config, models, roles, runner, store
from tests.sandbox import TmpRootTest
from tests.test_runner_cli_journal import journal_attempt

real_provider = roles.provider
real_resolve = models.resolve_task_role
fixed = "--fixed" in sys.argv
results = []
for case in ("tier_local", "tier_roles", "role_model", "transient", "explicit_set", "claude"):
    with contextlib.ExitStack() as stack:
        captured = io.StringIO()
        stack.enter_context(contextlib.redirect_stdout(captured))
        sandbox = TmpRootTest()
        sandbox.setUp()
        stack.callback(sandbox.doCleanups)
        stack.callback(sandbox.tearDown)
        mp = stack.enter_context(pytest.MonkeyPatch.context())
        fixture = journal_attempt.__wrapped__(sandbox, mp)
        sample = next(fixture)
        stack.callback(lambda: next(fixture, None))
        tier = case.startswith("tier_")
        chosen = "claude" if case == "claude" else "codex"
        model = "claude-opus-5" if tier or case == "claude" else "gpt-6-astra"
        sample.selected.update(provider=chosen, model=model, from_set=case == "explicit_set")
        mp.setattr(roles, "provider", real_provider)
        mp.setattr(roles, "load", lambda: {"developer": {"provider": "codex" if case == "tier_roles" else "claude", "model_tier": "strong"}})
        local = models.LocalLayer({"strong": "claude-opus-5"}, {}, set(),
                                  {"developer": "codex"} if case in ("tier_local", "role_model", "transient") else {},
                                  {} if tier else {"developer": model})
        calls = []
        def load_local():
            calls.append(1)
            if case == "transient" and len(calls) == 1:
                raise models.ModelsError("temporary local read")
            return local
        mp.setattr(models, "load_local", load_local)
        def catalog_model(model_id, catalog=None):
            provider = "codex" if model_id == "gpt-6-astra" else "claude"
            return models.CatalogModel(model_id, provider, model_id, (0, 0, 0), "stable", models.Tariff(1, 1, 1, 1), "2026-12-19", True)
        mp.setattr(models, "catalog_model", catalog_model)
        if case not in ("transient", "explicit_set"):
            mp.setattr(models, "resolve_task_role", real_resolve)
        if case == "explicit_set":
            store.update_task(sample.conn, sample.task, model_set="fixture-set", model_set_members='{"developer": "gpt-6-astra"}')
        outcome = runner.run_agent_once(sample.conn, sample.task, "developer", "prompt-secret", 1, project=config.DEFAULT_TARGET)
        assert outcome[0] == "ok", outcome
        assert len(sample.launched) == 1
        argv, at_spawn = sample.launched[0]
        expected = "claude" if tier and not fixed else chosen
        assert Path(argv[0]).name == expected, (case, argv)
        assert any(flag in ("-m", "--model") and value == model for flag, value in zip(argv, argv[1:]))
        assert sum(r["action"] == "agent run started" for r in at_spawn) == 1
        assert not any(r["action"] == "agent run finished" for r in at_spawn)
        rows = store.task_steps(sample.conn, sample.task)
        version = "0.155.1" if expected == "codex" else "2.1.283"
        fields = runner.executor_journal_fields(expected, model, expected, version)
        for action in ("agent run started", "agent run finished"):
            matched = [r for r in rows if r["action"] == action]
            assert len(matched) == 1
            assert fields in matched[0]["detail"], (case, matched[0]["detail"])
        commands = [cmd for cmd, kwargs in sample.queries]
        assert commands.count((expected, "--version")) == 1
        assert all(cmd in (("git", "--version"), (expected, "--version")) for cmd in commands)
        assert "secret" not in "\n".join(r["detail"] for r in rows)
        assert "secret" not in captured.getvalue()
        if case in ("transient", "explicit_set"):
            assert calls == [], calls
        results.append({"case": case, "outcome": outcome[0], "executor": expected, "commands": commands, "local_reads": len(calls)})
print(json.dumps(results, ensure_ascii=False, indent=2))

```
