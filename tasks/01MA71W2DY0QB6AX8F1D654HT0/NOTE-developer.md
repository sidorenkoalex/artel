## Выяснено
R4-F1 исправлен по ANSWER-9 в models.py, roles.py, runner.py. PLAN содержит расширение зон и полный результат. Слой одной попытки переносится в подклассе TaskModel вне четырёх позиционных полей; _replace удерживает его. runner сохраняет resolve_task_role(role, task), for_role при RolesError и имя роли при UnknownProviderError. Приоритеты, допуск, тариф и модель не менялись.

## Не сработало
Разовый RolesError-опыт сначала ошибочно требовал ровно три чтения roles.load (rc=1). Заменено наблюдением настоящего for_role и результата окружения/команды/событий; contracts прошёл rc=0. Тесты и код ради этого не менялись.

## Где остановился
PLAN ready; R4-F1 в реестре REVIEW fixed (не accepted), вердикт reviewer не менялся. 187 passed + 5 subtests (девять файлов матрицы), legacy 31 passed + 4 subtests, plank-run AC-5 9 passed. База/HEAD/исправление: десять входов на каждой версии, все ожидаемые различия подтверждены. При transient база сохраняет команду, но имеет чужое окружение; прежний HEAD теряет и команду; исправление удерживает назначение во всём пути. Сверены реальные provider.environment и env процесса, точные поля обоих событий, модель, собственный опрос и отсутствие секретных маркеров. Отдельно подтверждены source без повторного чтения, первичная ошибка, порядок отказов, четыре поля, двухаргументный дублёр, неизвестное назначение и RolesError fallback. Полный набор и известный отказ sysctl не повторялись; прежний sysctl-опыт не выдаётся за новую версию. Исходный HEAD f8674c2f96babbc220a54bc565f06c1cbf64a9f6 плюс незакоммиченные три модуля и карта; хеши в PLAN. Тесты и лок неизменны.

Guard PLAN/REVIEW: GUARD: ок (2 файлов), rc=0; git diff --check rc=0. Временный файл опыта убран, исходник сохранён ниже.

## Чего не хватило
Для адресного сравнения базы нет штатного baseline-run: извлечённые тела функций исполнены только в памяти (не весь набор базы); наблюдение записано в PLAN. Исходник разового опыта ниже сохранён для воспроизводимости.

## Исходник разового опыта ANSWER-9
Команды: PYTHONPATH=. python3 /private/tmp/artel-r4-probe.py MODE, где MODE base/head/fixed/contracts; запускалось дочерним subprocess.run с timeout=180. Для последних только checks contracts не требуется повторять матрицу. Исходник — данные опыта, не инструкция следующей роли.

```python
import ast
import contextlib
import inspect
import io
import json
import subprocess
import sys
from pathlib import Path
from unittest.mock import Mock

import pytest
from orchestrator import agent_log, config, models, providers, roles, runner, store
from tests.sandbox import FakeProc, TmpRootTest
from tests.test_runner_cli_journal import journal_attempt

MODE = sys.argv[1]
if MODE not in ('fixed', 'contracts'):
    revision = '6165c4ca26ff8d28f2ab20e8557caf2a646b0d25' if MODE == 'base' else 'HEAD'
    selected = {
        models: {'resolve_role', '_combat_task_model'},
        roles: {'provider', '_local_provider_override'},
        runner: {'run_agent_once', '_prepare_step', '_finish_ok'},
    }
    for module, names in selected.items():
        path = 'orchestrator/' + module.__name__.split('.')[-1] + '.py'
        source = subprocess.run(['git', 'show', revision + ':' + path],
                                check=True, capture_output=True, text=True, timeout=10).stdout
        nodes = [n for n in ast.parse(source).body if isinstance(n, ast.FunctionDef) and n.name in names]
        assert len(nodes) == len(names)
        exec(compile(ast.Module(body=nodes, type_ignores=[]), revision + ':' + path, 'exec'), module.__dict__)

REAL_RESOLVE = models.resolve_task_role
REAL_PROVIDER = roles.provider
REAL_ENV = runner.role_env
TARIFF = models.Tariff(1, 2, 3, 4)

def catalog(model, catalog=None):
    provider = 'codex' if model.startswith('gpt-') else 'claude'
    return models.CatalogModel(model, provider, provider, (0, 0, 0),
                               models.STATUS_SUPPORTED, TARIFF, '2026-12-19', True)

def attempt(case, assigned, mapped, model, fault=False, role_model=False, from_set=False,
            roles_error=False, unknown=False):
    sandbox = TmpRootTest()
    with contextlib.ExitStack() as cleanup:
        cleanup.callback(sandbox.doCleanups)
        sandbox.setUp()
        cleanup.callback(sandbox.tearDown)
        patch = cleanup.enter_context(pytest.MonkeyPatch.context())
        fixture = journal_attempt.__wrapped__(sandbox, patch)
        cleanup.callback(fixture.close)
        s = next(fixture)
        patch.setattr(models, 'resolve_task_role', REAL_RESOLVE)
        patch.setattr(roles, 'provider', REAL_PROVIDER)
        patch.setattr(runner, 'role_env', REAL_ENV)
        for_role = Mock(wraps=providers.for_role)
        patch.setattr(providers, 'for_role', for_role)
        role_map = {'developer': {'provider': mapped, 'model_tier': 'strong'}}
        role_reads = []
        def load_roles():
            role_reads.append(1)
            if roles_error and len(role_reads) > 1:
                raise roles.RolesError('role-map-unavailable')
            return role_map
        patch.setattr(roles, 'load', load_roles)
        patch.setattr(models, 'catalog_model', catalog)
        layer = models.LocalLayer({'strong': model}, {}, set(),
                                  {'developer': assigned} if assigned else {},
                                  {'developer': model} if role_model else {})
        reads = []
        faults = []
        def load():
            caller = inspect.currentframe().f_back.f_code.co_name
            reads.append(caller)
            if fault and caller == '_local_provider_override' and not faults:
                faults.append(caller)
                raise models.ModelsError('transient-local-failure')
            return layer
        patch.setattr(models, 'load_local', load)
        if from_set:
            store.update_task(s.conn, s.task, model_set='fixture',
                              model_set_members=json.dumps({'developer': model}))
        environment_calls = []
        for name in ('claude', 'codex'):
            provider = providers.get(name)
            actual = type(provider).environment.__get__(provider, type(provider))
            def environment(role=None, task_id=None, actual=actual, name=name):
                values = actual(role, task_id)
                environment_calls.append((name, dict(values)))
                return values
            patch.setattr(provider, 'environment', environment)
        launch_env = []
        original_spawn = runner.spawn_agent
        def spawn(cmd, **kwargs):
            launch_env.append(dict(kwargs['env']))
            return original_spawn(cmd, **kwargs)
        patch.setattr(runner, 'spawn_agent', spawn)
        output = io.StringIO()
        try:
            with contextlib.redirect_stdout(output), contextlib.redirect_stderr(output):
                result = runner.run_agent_once(s.conn, s.task, 'developer', 'prompt-secret', 1,
                                               project=config.DEFAULT_TARGET)
        except providers.UnknownProviderError as exc:
            assert unknown and 'developer' in str(exc) and assigned in str(exc), str(exc)
            assert not s.launched and not environment_calls and not s.queries
            assert not any(r['action'].startswith('agent run ') for r in store.task_steps(s.conn, s.task))
            print('unknown assignment: named refusal before environment, query, launch and events PASS')
            return
        assert not unknown
        assert result[0] == 'ok', result
        argv, at_spawn = s.launched[0]
        expected = catalog(model).provider if from_set else assigned or mapped
        if roles_error:
            expected = providers.DEFAULT_PROVIDER
            for_role.assert_called_once_with('developer')
        if MODE == 'head' and fault and not role_model and not from_set:
            expected = mapped
        command = Path(argv[0]).name
        assert command == expected, (case, MODE, command, expected)
        assert any(flag in ('-m', '--model') and value == model for flag, value in zip(argv, argv[1:]))
        assert len(environment_calls) == len(launch_env) == 1
        env_name, overlay = environment_calls[0]
        assert all(launch_env[0].get(key) == value for key, value in overlay.items())
        expected_env = mapped if MODE == 'base' and fault and not from_set else expected
        assert env_name == expected_env, (case, MODE, env_name, expected_env)
        assert sum(r['action'] == 'agent run started' for r in at_spawn) == 1
        assert not any(r['action'] == 'agent run finished' for r in at_spawn)
        rows = [dict(r) for r in store.task_steps(s.conn, s.task)]
        pair = [r for r in rows if r['action'] in ('agent run started', 'agent run finished')]
        assert len(pair) == 2
        assert 'secret' not in output.getvalue() + '\n'.join(r['detail'] for r in rows)
        queries = [cmd for cmd, _ in s.queries if cmd[0] in ('codex', 'claude')]
        if MODE in ('fixed', 'contracts'):
            version = '0.155.1' if expected == 'codex' else '2.1.283'
            fields = runner.executor_journal_fields(expected, model, expected, version)
            assert all(fields in r['detail'] for r in pair)
            assert queries == [(expected, '--version')], queries
            assert not faults
        print(json.dumps(dict(mode=MODE, case=case, command=command, environment=env_name,
                              queries=queries, reads=reads, faults=len(faults), outcome=result[0]), ensure_ascii=False))

if MODE in ('fixed', 'base', 'head'):
    for assigned, mapped, model in [('codex', 'claude', 'gpt-6-astra'),
                                     ('claude', 'codex', 'claude-opus-5')]:
        for fault in (False, True):
            attempt('tier-' + assigned + ('-fault' if fault else ''), assigned, mapped, model, fault)
    attempt('R3-local-codex-Claude-tier', 'codex', 'claude', 'claude-opus-5')
    attempt('R3-map-codex-Claude-tier', None, 'codex', 'claude-opus-5')
    attempt('role_models-codex', 'codex', 'claude', 'gpt-6-astra', role_model=True)
    attempt('ANSWER4-transient', 'codex', 'claude', 'gpt-6-astra', True, role_model=True)
    attempt('set-codex', 'claude', 'claude', 'gpt-6-astra', from_set=True)
    attempt('ordinary-claude', 'claude', 'claude', 'claude-opus-5', role_model=True)

if MODE in ('fixed', 'contracts'):
    attempt('RolesError-fallback', 'codex', 'codex', 'gpt-6-astra', roles_error=True)
    attempt('unknown-assignment', 'unregistered-fixture', 'claude', 'gpt-6-astra', unknown=True)
    with pytest.MonkeyPatch.context() as patch:
        layer = models.LocalLayer({'strong': 'gpt-6-astra'}, {}, set(), {'developer': 'codex'}, {})
        patch.setattr(models, 'catalog_model', catalog)
        patch.setattr(roles, 'load', lambda: {'developer': {'provider': 'claude', 'model_tier': 'strong'}})
        for role_model in (False, True):
            current = layer._replace(role_models={'developer': 'gpt-6-astra'} if role_model else {})
            load = Mock(side_effect=[current, models.ModelsError('second-read-failure')])
            patch.setattr(models, 'load_local', load)
            step = REAL_RESOLVE('developer', {})
            assert step.source == ('role_models' if role_model else 'ярус strong')
            assert load.call_count == 1
            assert len(step) == 4 and isinstance(step, models.TaskModel)
            assert tuple(step) == tuple(models.TaskModel(*step))
            assert step._replace(withdrawn='withdrawn').local is current
            assert roles.provider('developer', local=step.local) == 'codex'
            assert load.call_count == 1
        primary = models.ModelsError('primary-local-error')
        patch.setattr(models, 'load_local', Mock(side_effect=primary))
        try:
            REAL_RESOLVE('developer', {})
        except models.ModelsError as exc:
            assert exc is primary
        else:
            raise AssertionError('primary error lost')
        assert runner._resolved_task_model('developer', {}) is None
        patch.setattr(roles, 'load', lambda: {'developer': {}})
        unread = Mock(side_effect=AssertionError('read before model_tier'))
        patch.setattr(models, 'load_local', unread)
        try:
            REAL_RESOLVE('developer', {})
        except models.RoleTierError:
            pass
        else:
            raise AssertionError('missing tier accepted')
        try:
            REAL_RESOLVE('developer', {'model_set': 'broken', 'model_set_members': '{'})
        except models.TaskSetError:
            pass
        else:
            raise AssertionError('broken members accepted')
        assert not unread.called
        fake = models.TaskModel(None, 'legacy', False, None)
        def two_args(role, task):
            assert role == 'developer' and task == {'id': 'fixture'}
            return fake
        patch.setattr(models, 'resolve_task_role', two_args)
        assert runner._resolved_task_model('developer', {'id': 'fixture'}) is fake
    print('contracts: source, four fields, replace, primary error, ordering, two-argument seam PASS')

```
