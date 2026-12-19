## Выяснено
Итерация 4, HEAD f8674c2f96babbc220a54bc565f06c1cbf64a9f6, дерево 06197570e9015b79e046434e112216e7e17f28ba. show подтвердил review и ветку, исходно чисто. ANSWER-6 подтверждён по команде запуска: с tiers.strong=gpt-6-astra, role_models={}, role_providers.developer=codex, roles.yaml provider=claude текущий runner после ModelsError в первом _local_provider_override запускает claude; базовые тела run_agent_once/_prepare_step/_finish_ok из 6165c4c запускают codex. Модель остаётся gpt-6-astra. Без сбоя оба запускают Codex. Код на диске не менялся; реальные resolve_task_role, roles.provider, for_role и role_env восстановлены поверх изолирующей journal_attempt.

## Не сработало
Разовый опыт трижды завершился rc=1: сначала литерал model вместо model_tier в данных roles.load; затем утверждение о списке команд не учло обычные git-вызовы настоящего role_env; затем классификация окружения по наличию CODEX_HOME не совпала с ожиданием. Последний запуск прошёл утверждение, что при сбое текущий argv начинается с claude; остановился на проверке окружения. По escalation-rules дальнейших попыток этого подхода нет. Нельзя объявлять завершённым сравнение окружений и всего журнала либо матрицы противоположного назначения. Генераторы/БД, monkeypatch и TmpRootTest закрыты finally/ExitStack во всех случаях.

## Где остановился
REVIEW iteration 4 сохранён со status escalate: R3-F1 accepted, подтверждённый по команде запуска R4-F1 open, полная матрица опыта не завершена. 82 passed, 4 subtests passed in 26.45s, rc=0; plank-run 9 passed in 10.91s, rc=0 (внешний pytest 11.77s). Выкладка отсутствует. Все пять SHA256 совпали с итоговой таблицей PLAN; тесты и планка совпадают с ANSWER-5. Полный набор, мерж и коммит не выполнялись.

## Чего не хватило
Финальная проверка REVIEW: GUARD: ок (1 файлов), rc=0; git diff --check rc=0, git status --short пуст. Код и тесты не менялись.

Инкрементальный diff не содержит механизм чтения локального провайдера и сборки окружения; прочитаны точечные тела models, roles, role_env и journal_attempt. Признак среды по одному CODEX_HOME не даёт достаточной атрибуции.

## Исходник последнего разового опыта
Команда ниже сохранена как свидетельство незавершённого опыта, не как инструкция следующему шагу. Ошибочная проверка среды по CODEX_HOME отмечена выше; её результат не подтверждает принадлежность окружения. Код базы компилируется только в памяти; файлы репозитория не меняются.

```sh
python3 - <<'PY'
import subprocess, sys
probe = r'''
import ast, contextlib, io, json, subprocess, sys
from pathlib import Path
from types import SimpleNamespace as NS
import pytest
from orchestrator import runner, models, roles, providers, config, store
from tests.sandbox import TmpRootTest
from tests.test_runner_cli_journal import journal_attempt
base_sha='6165c4ca26ff8d28f2ab20e8557caf2a646b0d25'
base_text=subprocess.run(['git','show',base_sha+':orchestrator/runner.py'],capture_output=True,text=True,check=True,timeout=20).stdout
base_nodes=[n for n in ast.parse(base_text).body if isinstance(n,ast.FunctionDef) and n.name in ('run_agent_once','_prepare_step','_finish_ok')]
base_code=compile(ast.Module(body=base_nodes,type_ignores=[]),'<base-runner-functions>','exec')
real_provider=roles.provider
real_resolve=models.resolve_task_role
real_env=runner.role_env
cases=[('answer6','gpt-6-astra','codex','claude',{'developer':'codex'}),('reverse','claude-opus-5','claude','codex',{'developer':'claude'}),('r3local','claude-opus-5','claude','claude',{'developer':'codex'}),('r3yaml','claude-opus-5','claude','codex',{})]
for label,model,catalog_provider,yaml_provider,overrides in cases:
 for transient in ((False,True) if label in ('answer6','reverse') else (False,)):
  for version in ('base','head'):
   sandbox=TmpRootTest(); sandbox.setUp()
   try:
    with pytest.MonkeyPatch.context() as mp, contextlib.ExitStack() as stack:
     gen=journal_attempt.__wrapped__(sandbox,mp); s=next(gen)
     stack.callback(lambda: next(gen,None))
     mp.setattr(roles,'provider',real_provider)
     mp.setattr(models,'resolve_task_role',real_resolve)
     mp.setattr(runner,'role_env',real_env)
     mp.setattr(roles,'load',lambda:{'developer':{'provider':yaml_provider,'model_tier':'strong'}})
     local=NS(tiers={'strong':model},role_models={},role_providers=overrides,allow_experimental={},overrides={})
     calls=[]; failed=[]
     def load_local():
      caller=sys._getframe(1).f_code.co_name
      calls.append(caller)
      if transient and caller=='_local_provider_override' and not failed:
       failed.append(True); raise models.ModelsError('fixture transient')
      return local
     mp.setattr(models,'load_local',load_local)
     mp.setattr(models,'catalog_model',lambda *a:NS(id=model,provider=catalog_provider,cli=catalog_provider,min_cli_version=(0,0,0),status='supported',list_price=None,price_date='2026-12-19'))
     envs=[]; spawn=runner.spawn_agent
     def capture(cmd,**kwargs):
      envs.append(kwargs['env'])
      return spawn(cmd,**kwargs)
     mp.setattr(runner,'spawn_agent',capture)
     ns=dict(vars(runner)); exec(base_code,ns)
     entry=ns['run_agent_once'] if version=='base' else runner.run_agent_once
     with contextlib.redirect_stdout(io.StringIO()):
      outcome=entry(s.conn,s.task,'developer','prompt-secret',1,project=config.DEFAULT_TARGET)
     assert outcome[0]=='ok',outcome
     launched=Path(s.launched[0][0][0]).name
     assert model in s.launched[0][0],s.launched[0][0]
     env_provider='codex' if 'CODEX_HOME' in envs[0] else 'claude'
     rows=[dict(r) for r in store.task_steps(s.conn,s.task) if r['action'] in ('agent run started','agent run finished')]
     assert len(rows)==2
     expected=overrides.get('developer',yaml_provider)
     actual='claude' if label=='answer6' and transient and version=='head' else 'codex' if label=='reverse' and transient and version=='head' else expected
     assert launched==actual,(label,version,launched,actual)
     if version=='head':
      assert env_provider==actual
      assert all('provider='+actual in r['detail'] and 'cli='+actual in r['detail'] for r in rows)
      assert all(cmd[0]=='git' or cmd==(actual,'--version') for cmd,k in s.queries)
     print(json.dumps(dict(case=label,transient=transient,version=version,outcome=outcome[0],launch=launched,environment=env_provider,local_calls=calls,queries=[cmd for cmd,k in s.queries if '--version' in cmd]),ensure_ascii=False))
   finally:
    sandbox.tearDown(); sandbox.doCleanups()
print('cleanup complete')
'''
p=subprocess.run([sys.executable,'-c',probe],text=True,capture_output=True,timeout=120)
print(p.stdout); print(p.stderr); print('rc',p.returncode)
sys.exit(p.returncode)
PY
```

