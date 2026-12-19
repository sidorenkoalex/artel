## Выяснено
ANSWER-5 закрывает недостающее свидетельство С2.1 на исправленной версии. Текущий HEAD b64d4a14b2d25229f859f0b32b77bfa09bd5f7a2, дерево baf90fedc14b0cee4a4d2477f5e7ad1866fc46b0; рабочая копия чистая. Независимо сверены все пять SHA256 из последней таблицы PLAN и ANSWER-5 — совпали. show подтвердил in_dev и ветку задачи. REVIEW approved iteration 2, реестр пуст.

## Не сработало
Новых отказов нет. Прежний отказ sysctl в среде роли остаётся историческим фактом; его блокер закрыт актуальным опытом Оператора: 1 passed in 1.34s, rc=0, настоящий sysctl=4000, путь лога в первой строке. Недоступный опыт не повторялся.

## Где остановился
Сверка ANSWER-5 завершена; PLAN обновлён со status: ready, вопрос снят, свидетельство привязано к сдаваемой версии. Код, тесты и лок не меняются. По ANSWER-5 дополнительно подтверждены обе ветви опыта ANSWER-4 и штатная планка 9 passed, rc=0; это исполнения Оператора, не текущего developer. Лок 89e35ae443c2fb2b37b31ecf2c54f35b27b9b36d. Guard PLAN: GUARD: ок (1 файлов), rc=0. git diff --check: rc=0; дерево кода чистое. Самостоятельного коммита и мержа нет.

## Чего не хватило
Недостающих сведений нет: ANSWER-5 содержит актуальную версию, результаты, условия и уборку опыта.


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
