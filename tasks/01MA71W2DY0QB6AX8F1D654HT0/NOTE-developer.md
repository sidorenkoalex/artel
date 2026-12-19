## Выяснено
ANSWER-4 закрыт кодом: runner берёт провайдера уже разрешённой модели и передаёт фазам, включая окружение и учёт. Повторные for_role не влияют на назначенного исполнителя. При отсутствии разрешения — один for_role. Разовый опыт на journal_attempt до правки воспроизвёл Codex launch при Claude в двух событиях и опросе; после все пять случаев совпали, исходы ok. agent_log, тесты и лок не менялись.

## Не сработало
На новом runner test_log_path_printed_at_start снова красный: 1 failed in 0.51s, первая строка содержит предупреждение kern.maxprocperuid. Ограничения не обходились; ANSWER-3 относится к старому коду. PLAN escalate запрашивает актуальный опыт С2.1 одним пакетом.

## Где остановился
74 passed, 4 subtests passed in 6.63s; plank-run на локе ANSWER-4 89e35ae443c2fb2b37b31ecf2c54f35b27b9b36d — 9 passed in 3.64s, rc=0, выкладка убрана. Все 12 целей AC-5 сохранены, операторская изоляция PATH дочернего pytest присутствует. Карта регенерирована, diff --check успешен. Два изменённых файла: runner и карта; код оставлен пульту. SHA и точная команда недостающего опыта — в PLAN. Guard итогового PLAN — ок (1 файлов), rc=0. Полный набор не запускался.

## Чего не хватило
Доступа к системному kern.maxprocperuid для старой проверки первой строки вывода на новой версии. Нужен ANSWER с актуальным С2.1, затем повторное ревью.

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
