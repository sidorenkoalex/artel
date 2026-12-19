## Выяснено
Iteration 6: REVIEW сохранён approved; R5-F1 accepted, R3/R4 accepted. HEAD 8794405d448b40930eea22774127dc32bf79ae3f, дерево 697c6871071e003a4791d1d2b240d0ea4860ef97. Все семь сумм совпали с ANSWER-12; С2.1 применим. Обе фазы ревью выполнены.
R5-F1: 8 случаев до/после (тела 1abe4eaf/текущие), оба направления контроль/сбой каталога — исправление сохраняет команду, реальный источник среды, версию и оба события. Матрица R4: 16 случаев базы 6165c4c/текущих, оба направления и R3-F1, rc=0. В диагностической печати второго опыта поле both_events для базы заменено на литерал legacy events asserted separately; остальной исходник ниже неизменен.
Дополнительные контракты ANSWER-9/11 прошли rc=0: явные назначения, неизвестные провайдеры, RolesError, source, четыре поля, _replace, двухаргументный дублёр, первичный ModelsError, порядок отказов, реальный набор, обычный Claude, transient ANSWER-4.

## Не сработало
Отказов опытов и тестов iteration 6 нет. Первый большой вывод инструмента усечён, недостающие фрагменты затем прочитаны адресно. Нет baseline-run — наблюдение сохранено в REVIEW.

## Где остановился
218 passed, 9 subtests passed in 18.41s, rc=0. Планка 9 passed in 5.70s, внешний pytest 6.20s, rc=0; выкладки нет. REVIEW проверен guard: ок (1 файлов), rc=0. git diff --check rc=0, git status пуст; контрольные суммы кода и теста неизменны. Работа завершена. Полный набор/мёрж/коммит не выполнялись, код/тесты не правились. Источники новых опытов в конце записки; старые выше сохранены как история.

## Чего не хватило
Причины адресных чтений сверх пакета перечислены в REVIEW при закрытии R5-F1. Чужие записки не читались. Применимость внешнего С2.1 подтверждена семью SHA256.

## Исходник независимого опыта ANSWER-11
Первый запуск: rc=1, проверки запуска/среды/событий первого контроля прошли, но предположение опыта об одном чтении каталога неверно: наблюдалось 3. Добавлено наблюдение стеков чтения, проверка внутреннего количества снята; проверяемый отказ остаётся вторым Path.read_text каталога.
```python

import ast,contextlib,io,json,subprocess,sys,traceback
from pathlib import Path
import pytest
from orchestrator import runner,models,roles,providers,config,store
from tests.sandbox import TmpRootTest,CATALOG_FIXTURE_TEXT,FIXTURE_TIER_MODEL,FIXTURE_CODEX_MODEL
from tests.test_runner_cli_journal import journal_attempt
versions={'previous':'f8674c2f96babbc220a54bc565f06c1cbf64a9f6'}
old={}
for label,sha in versions.items():
    old[label]={}
    for module,names in [(models,{'resolve_role','_combat_task_model'}),(roles,{'provider','_local_provider_override'}),(runner,{'run_agent_once','_prepare_step','_finish_ok'})]:
        src=subprocess.check_output(['git','show',f'{sha}:orchestrator/{module.__name__.split(".")[-1]}.py'],text=True)
        tree=ast.parse(src)
        old[label][module]=compile(ast.Module(body=[node for node in tree.body if isinstance(node,ast.FunctionDef) and node.name in names],type_ignores=[]),f'<{label}:{module.__name__}>','exec'),names
for label in ['previous','current']:
  with pytest.MonkeyPatch.context() as version_patch:
    for module,(code,names) in old.get(label,{}).items():
        for name in names: version_patch.setattr(module,name,getattr(module,name))
        exec(code,module.__dict__)
    originals=(models.resolve_task_role,roles.provider,providers.for_role,runner.role_env)
    for selected,model,mapped in [('codex','gpt-6-astra','claude'),('claude','claude-opus-5','codex')]:
      for fail in [False,True]:
        with contextlib.ExitStack() as stack:
          box=TmpRootTest(); box.setUp()
          stack.callback(box.doCleanups); stack.callback(box.tearDown)
          cat=box.use_catalog_fixture(CATALOG_FIXTURE_TEXT.replace(FIXTURE_TIER_MODEL,'claude-opus-5').replace(FIXTURE_CODEX_MODEL,'gpt-6-astra'))
          mp=stack.enter_context(pytest.MonkeyPatch.context())
          gen=journal_attempt.__wrapped__(box,mp); s=next(gen)
          stack.callback(lambda: next(gen,None))
          for module,name,fn in [(models,'resolve_task_role',originals[0]),(roles,'provider',originals[1]),(providers,'for_role',originals[2]),(runner,'role_env',originals[3])]: mp.setattr(module,name,fn)
          mp.setattr(roles,'load',lambda:{'developer':{'model_tier':'strong','provider':mapped}})
          config.MODELS_LOCAL.write_text(f'tiers:\n  strong: claude-opus-5\nrole_models:\n  developer: {model}\nallow_experimental:\n  gpt-6-astra: true\n')
          reads=[]; original_read=Path.read_text
          def read(path,*args,**kwargs):
            if path==cat:
              reads.append([f.name for f in traceback.extract_stack(limit=8)])
              if fail and len(reads)==2: raise OSError('diagnostic-secret')
            return original_read(path,*args,**kwargs)
          mp.setattr(Path,'read_text',read)
          env_calls=[]
          for name in ['claude','codex']:
            obj=providers.get(name); original_env=obj.environment
            def env(*args,_name=name,_original=original_env,**kwargs):
              result=_original(*args,**kwargs); env_calls.append((_name,dict(result))); return result
            mp.setattr(obj,'environment',env)
          spawn=runner.spawn_agent; env_seen=[]
          def capture(cmd,**kwargs):
            env_seen.append(kwargs['env'].copy()); return spawn(cmd,**kwargs)
          mp.setattr(runner,'spawn_agent',capture)
          captured=io.StringIO()
          with contextlib.redirect_stdout(captured),contextlib.redirect_stderr(captured):
            outcome=runner.run_agent_once(s.conn,s.task,'developer','prompt-secret',1,project=config.DEFAULT_TARGET)
          expected=mapped if label=='current' and fail else selected
          assert outcome[0]=='ok',outcome
          argv,at_spawn=s.launched[0]
          assert Path(argv[0]).name==expected,(label,fail,argv)
          assert any(f in ('-m','--model') and v==model for f,v in zip(argv,argv[1:])),argv
          assert len(env_calls)==len(env_seen)==1
          assert env_calls[0][0]==expected,env_calls[0][0]
          assert all(env_seen[0].get(k)==v for k,v in env_calls[0][1].items()),'environment overlay lost'
          assert len([r for r in at_spawn if r['action']=='agent run started'])==1
          assert not any(r['action']=='agent run finished' for r in at_spawn)
          rows=[dict(r) for r in store.task_steps(s.conn,s.task) if r['action'] in ('agent run started','agent run finished')]
          assert len(rows)==2
          version={'codex':'0.155.1','claude':'2.1.283'}[expected]
          fields=runner.executor_journal_fields(expected,model,expected,version)
          assert all(fields in r['detail'] for r in rows),rows
          queries=[cmd for cmd,kwargs in s.queries if cmd[0] in ('codex','claude')]
          assert queries==[(expected,'--version')],queries
          assert 'diagnostic-secret' not in captured.getvalue()+str(rows)
          print(json.dumps({'version':label,'model':model,'catalog_failure':fail,'catalog_reads':len(reads),'read_stacks':reads,'command':expected,'environment_source':env_calls[0][0],'both_events':fields,'outcome':outcome[0]},ensure_ascii=False))
print('8 cases verified; fixtures and patches closed')

```

## Исходник матрицы R4-F1
```python

import ast,contextlib,io,json,subprocess,sys,traceback
from pathlib import Path
import pytest
from orchestrator import runner,models,roles,providers,config,store
from tests.sandbox import TmpRootTest,CATALOG_FIXTURE_TEXT,FIXTURE_TIER_MODEL,FIXTURE_CODEX_MODEL
from tests.test_runner_cli_journal import journal_attempt
versions={'base':'6165c4ca26ff8d28f2ab20e8557caf2a646b0d25'}
old={}
for label,sha in versions.items():
    old[label]={}
    for module,names in [(models,{'resolve_role','_combat_task_model'}),(roles,{'provider','_local_provider_override'}),(runner,{'run_agent_once','_prepare_step','_finish_ok'})]:
        src=subprocess.check_output(['git','show',f'{sha}:orchestrator/{module.__name__.split(".")[-1]}.py'],text=True)
        tree=ast.parse(src)
        old[label][module]=compile(ast.Module(body=[node for node in tree.body if isinstance(node,ast.FunctionDef) and node.name in names],type_ignores=[]),f'<{label}:{module.__name__}>','exec'),names
for label in ['base','current']:
  with pytest.MonkeyPatch.context() as version_patch:
    for module,(code,names) in old.get(label,{}).items():
        for name in names: version_patch.setattr(module,name,getattr(module,name))
        exec(code,module.__dict__)
    originals=(models.resolve_task_role,roles.provider,providers.for_role,runner.role_env)
    for selected,model,mapped,local_override in [('codex','gpt-6-astra','claude',True),('claude','claude-opus-5','codex',True),('codex','claude-opus-5','claude',True),('codex','claude-opus-5','codex',False)]:
      for fail in [False,True]:
        with contextlib.ExitStack() as stack:
          box=TmpRootTest(); box.setUp()
          stack.callback(box.doCleanups); stack.callback(box.tearDown)
          cat=box.use_catalog_fixture(CATALOG_FIXTURE_TEXT.replace(FIXTURE_TIER_MODEL,'claude-opus-5').replace(FIXTURE_CODEX_MODEL,'gpt-6-astra'))
          mp=stack.enter_context(pytest.MonkeyPatch.context())
          gen=journal_attempt.__wrapped__(box,mp); s=next(gen)
          stack.callback(lambda: next(gen,None))
          for module,name,fn in [(models,'resolve_task_role',originals[0]),(roles,'provider',originals[1]),(providers,'for_role',originals[2]),(runner,'role_env',originals[3])]: mp.setattr(module,name,fn)
          mp.setattr(roles,'load',lambda:{'developer':{'model_tier':'strong','provider':mapped}})
          config.MODELS_LOCAL.write_text(f'tiers:\n  strong: {model}\nallow_experimental:\n  gpt-6-astra: true\n' + (f'role_providers:\n  developer: {selected}\n' if local_override else ''))
          reads=[]; original_load=models.load_local
          def load(*args,**kwargs):
            if sys._getframe(1).f_code.co_name=='_local_provider_override':
              reads.append('provider override')
              if fail and len(reads)==1: raise models.ModelsError('diagnostic-secret')
            return original_load(*args,**kwargs)
          mp.setattr(models,'load_local',load)
          env_calls=[]
          for name in ['claude','codex']:
            obj=providers.get(name); original_env=obj.environment
            def env(*args,_name=name,_original=original_env,**kwargs):
              result=_original(*args,**kwargs); env_calls.append((_name,dict(result))); return result
            mp.setattr(obj,'environment',env)
          spawn=runner.spawn_agent; env_seen=[]
          def capture(cmd,**kwargs):
            env_seen.append(kwargs['env'].copy()); return spawn(cmd,**kwargs)
          mp.setattr(runner,'spawn_agent',capture)
          captured=io.StringIO()
          with contextlib.redirect_stdout(captured),contextlib.redirect_stderr(captured):
            outcome=runner.run_agent_once(s.conn,s.task,'developer','prompt-secret',1,project=config.DEFAULT_TARGET)
          expected=selected
          expected_env=mapped if label=='base' and fail and local_override else selected
          assert outcome[0]=='ok',outcome
          argv,at_spawn=s.launched[0]
          assert Path(argv[0]).name==expected,(label,fail,argv)
          assert any(f in ('-m','--model') and v==model for f,v in zip(argv,argv[1:])),argv
          assert len(env_calls)==len(env_seen)==1
          assert env_calls[0][0]==expected_env,env_calls[0][0]
          assert all(env_seen[0].get(k)==v for k,v in env_calls[0][1].items()),'environment overlay lost'
          assert len([r for r in at_spawn if r['action']=='agent run started'])==1
          assert not any(r['action']=='agent run finished' for r in at_spawn)
          rows=[dict(r) for r in store.task_steps(s.conn,s.task) if r['action'] in ('agent run started','agent run finished')]
          assert len(rows)==2
          version={'codex':'0.155.1','claude':'2.1.283'}[expected]
          fields=runner.executor_journal_fields(expected,model,expected,version)
          assert label=='base' or all(fields in r['detail'] for r in rows),rows
          queries=[cmd for cmd,kwargs in s.queries if cmd[0] in ('codex','claude')]
          assert queries==[('claude' if label=='base' else expected,'--version')],queries
          assert 'diagnostic-secret' not in captured.getvalue()+str(rows)
          print(json.dumps({'version':label,'model':model,'local_failure':fail,'local_override':local_override,'provider_layer_reads':len(reads),'command':expected,'environment_source':env_calls[0][0],'both_events':fields,'outcome':outcome[0]},ensure_ascii=False))
print('16 tier cases verified; fixtures and patches closed')

```

## Исходник R5-F1 iteration 6
```python

import ast,contextlib,io,json,subprocess,sys,traceback
from pathlib import Path
import pytest
from orchestrator import runner,models,roles,providers,config,store
from tests.sandbox import TmpRootTest,CATALOG_FIXTURE_TEXT,FIXTURE_TIER_MODEL,FIXTURE_CODEX_MODEL
from tests.test_runner_cli_journal import journal_attempt
versions={'before':'1abe4eaf9848dabfb10374815e133aba3f07e0f7'}
old={}
for label,sha in versions.items():
    old[label]={}
    for module,names in [(models,{'resolve_role','_combat_task_model'}),(roles,{'provider','_local_provider_override'}),(runner,{'run_agent_once','_prepare_step','_finish_ok'})]:
        src=subprocess.check_output(['git','show',f'{sha}:orchestrator/{module.__name__.split(".")[-1]}.py'],text=True)
        tree=ast.parse(src)
        old[label][module]=compile(ast.Module(body=[node for node in tree.body if isinstance(node,ast.FunctionDef) and node.name in names],type_ignores=[]),f'<{label}:{module.__name__}>','exec'),names
for label in ['before','current']:
  with pytest.MonkeyPatch.context() as version_patch:
    for module,(code,names) in old.get(label,{}).items():
        for name in names: version_patch.setattr(module,name,getattr(module,name))
        exec(code,module.__dict__)
    originals=(models.resolve_task_role,roles.provider,providers.for_role,runner.role_env)
    for selected,model,mapped in [('codex','gpt-6-astra','claude'),('claude','claude-opus-5','codex')]:
      for fail in [False,True]:
        with contextlib.ExitStack() as stack:
          box=TmpRootTest(); box.setUp()
          stack.callback(box.doCleanups); stack.callback(box.tearDown)
          cat=box.use_catalog_fixture(CATALOG_FIXTURE_TEXT.replace(FIXTURE_TIER_MODEL,'claude-opus-5').replace(FIXTURE_CODEX_MODEL,'gpt-6-astra'))
          mp=stack.enter_context(pytest.MonkeyPatch.context())
          gen=journal_attempt.__wrapped__(box,mp); s=next(gen)
          stack.callback(lambda: next(gen,None))
          for module,name,fn in [(models,'resolve_task_role',originals[0]),(roles,'provider',originals[1]),(providers,'for_role',originals[2]),(runner,'role_env',originals[3])]: mp.setattr(module,name,fn)
          mp.setattr(roles,'load',lambda:{'developer':{'model_tier':'strong','provider':mapped}})
          config.MODELS_LOCAL.write_text(f'tiers:\n  strong: claude-opus-5\nrole_models:\n  developer: {model}\nallow_experimental:\n  gpt-6-astra: true\n')
          reads=[]; original_read=Path.read_text
          def read(path,*args,**kwargs):
            if path==cat:
              reads.append([f.name for f in traceback.extract_stack(limit=8)])
              if fail and len(reads)==2: raise OSError('diagnostic-secret')
            return original_read(path,*args,**kwargs)
          mp.setattr(Path,'read_text',read)
          env_calls=[]
          for name in ['claude','codex']:
            obj=providers.get(name); original_env=obj.environment
            def env(*args,_name=name,_original=original_env,**kwargs):
              result=_original(*args,**kwargs); env_calls.append((_name,dict(result))); return result
            mp.setattr(obj,'environment',env)
          spawn=runner.spawn_agent; env_seen=[]
          def capture(cmd,**kwargs):
            env_seen.append(kwargs['env'].copy()); return spawn(cmd,**kwargs)
          mp.setattr(runner,'spawn_agent',capture)
          captured=io.StringIO()
          with contextlib.redirect_stdout(captured),contextlib.redirect_stderr(captured):
            outcome=runner.run_agent_once(s.conn,s.task,'developer','prompt-secret',1,project=config.DEFAULT_TARGET)
          expected=mapped if label=='before' and fail else selected
          assert outcome[0]=='ok',outcome
          argv,at_spawn=s.launched[0]
          assert Path(argv[0]).name==expected,(label,fail,argv)
          assert any(f in ('-m','--model') and v==model for f,v in zip(argv,argv[1:])),argv
          assert len(env_calls)==len(env_seen)==1
          assert env_calls[0][0]==expected,env_calls[0][0]
          assert all(env_seen[0].get(k)==v for k,v in env_calls[0][1].items()),'environment overlay lost'
          assert len([r for r in at_spawn if r['action']=='agent run started'])==1
          assert not any(r['action']=='agent run finished' for r in at_spawn)
          rows=[dict(r) for r in store.task_steps(s.conn,s.task) if r['action'] in ('agent run started','agent run finished')]
          assert len(rows)==2
          version={'codex':'0.155.1','claude':'2.1.283'}[expected]
          fields=runner.executor_journal_fields(expected,model,expected,version)
          assert all(fields in r['detail'] for r in rows),rows
          queries=[cmd for cmd,kwargs in s.queries if cmd[0] in ('codex','claude')]
          assert queries==[(expected,'--version')],queries
          assert 'diagnostic-secret' not in captured.getvalue()+str(rows)
          print(json.dumps({'version':label,'model':model,'catalog_failure':fail,'catalog_reads':len(reads),'command':expected,'environment_source':env_calls[0][0],'both_events':fields,'outcome':outcome[0]},ensure_ascii=False))
print('8 cases verified; fixtures and patches closed')


```

## Исходник контрактов iteration 6
```python

import contextlib,io,json,sys
from pathlib import Path
import pytest
from orchestrator import runner,models,roles,providers,config,store
from tests.sandbox import TmpRootTest,CATALOG_FIXTURE_TEXT,FIXTURE_TIER_MODEL,FIXTURE_CODEX_MODEL
from tests.test_runner_cli_journal import journal_attempt
from tests.test_01m3ychs4f08vtv6xx10vf92h3_task_model_set import model_sets_text
originals=(models.resolve_task_role,roles.provider,providers.for_role,runner.role_env)
@contextlib.contextmanager
def attempt(model='gpt-6-astra',mapped='claude',override=None,kind='role_models'):
 with contextlib.ExitStack() as stack:
  box=TmpRootTest(); box.setUp()
  stack.callback(box.doCleanups); stack.callback(box.tearDown)
  box.use_catalog_fixture(CATALOG_FIXTURE_TEXT.replace(FIXTURE_TIER_MODEL,'claude-opus-5').replace(FIXTURE_CODEX_MODEL,'gpt-6-astra'))
  mp=stack.enter_context(pytest.MonkeyPatch.context())
  gen=journal_attempt.__wrapped__(box,mp); s=next(gen); stack.callback(lambda: next(gen,None))
  for module,name,fn in [(models,'resolve_task_role',originals[0]),(roles,'provider',originals[1]),(providers,'for_role',originals[2]),(runner,'role_env',originals[3])]: mp.setattr(module,name,fn)
  mp.setattr(roles,'load',lambda:{'developer':{'model_tier':'strong','provider':mapped}})
  text=f'tiers:\n  strong: {model if kind=="tier" else "claude-opus-5"}\nallow_experimental:\n  gpt-6-astra: true\n'
  if kind=='role_models': text+=f'role_models:\n  developer: {model}\n'
  if override is not None: text+=f'role_providers:\n  developer: {override}\n'
  config.MODELS_LOCAL.write_text(text)
  s.env_calls=[]; s.env_seen=[]
  for name in ('claude','codex'):
   obj=providers.get(name); real=obj.environment
   def env(*args,_name=name,_real=real,**kwargs):
    result=_real(*args,**kwargs); s.env_calls.append((_name,dict(result))); return result
   mp.setattr(obj,'environment',env)
  spawn=runner.spawn_agent
  def capture(cmd,**kwargs):
   s.env_seen.append(kwargs['env'].copy()); return spawn(cmd,**kwargs)
  mp.setattr(runner,'spawn_agent',capture)
  yield s,mp

def run(s,expected,model,source=None):
 captured=io.StringIO()
 with contextlib.redirect_stdout(captured),contextlib.redirect_stderr(captured):
  outcome=runner.run_agent_once(s.conn,s.task,'developer','prompt-secret',1,project=config.DEFAULT_TARGET)
 assert outcome[0]=='ok',outcome
 assert len(s.launched)==1
 argv,at_spawn=s.launched[0]
 assert Path(argv[0]).name==expected,(argv,expected)
 assert any(f in ('-m','--model') and v==model for f,v in zip(argv,argv[1:]))
 assert len(s.env_calls)==len(s.env_seen)==1 and s.env_calls[0][0]==expected
 assert all(s.env_seen[0].get(k)==v for k,v in s.env_calls[0][1].items())
 assert [r['action'] for r in at_spawn if r['action'].startswith('agent run ') ]==['agent run started']
 rows=[dict(r) for r in store.task_steps(s.conn,s.task) if r['action'] in ('agent run started','agent run finished')]
 assert [r['action'] for r in rows]==['agent run started','agent run finished']
 version={'codex':'0.155.1','claude':'2.1.283'}[expected]
 fields=runner.executor_journal_fields(expected,model,expected,version)
 assert all(fields in r['detail'] for r in rows)
 if source is not None: assert f'источник модели: {source}' in rows[0]['detail']
 assert [cmd for cmd,_ in s.queries if cmd[0] in ('codex','claude')]==[(expected,'--version')]
 assert 'secret' not in str(rows)+captured.getvalue()
 print('PASS attempt',expected,model,source)

for expected,model,mapped in [('claude','gpt-6-astra','codex'),('codex','claude-opus-5','claude')]:
 with attempt(model,mapped,expected) as (s,mp): run(s,expected,model,'role_models')
for kind in ('role_models','tier'):
 with attempt(override='unregistered-fixture',kind=kind) as (s,mp):
  try: runner.run_agent_once(s.conn,s.task,'developer','prompt-secret',1,project=config.DEFAULT_TARGET)
  except providers.UnknownProviderError as exc:
   assert 'unregistered-fixture' in str(exc) and 'developer' in str(exc)
  else: raise AssertionError('unknown provider accepted')
  assert not s.env_calls and not s.launched and not s.queries and not list(store.task_steps(s.conn,s.task))
  print('PASS named unknown',kind)
 with attempt(override='codex',kind=kind) as (s,mp):
  real_resolve=models.resolve_task_role
  def unreadable(): raise roles.RolesError('diagnostic-secret')
  def resolve(role,task):
   result=real_resolve(role,task); mp.setattr(roles,'load',unreadable); return result
  mp.setattr(models,'resolve_task_role',resolve)
  calls=[]
  def fallback(role): calls.append(role); return originals[2](role)
  mp.setattr(providers,'for_role',fallback)
  run(s,'claude','gpt-6-astra','role_models' if kind=='role_models' else 'ярус strong')
  assert calls==['developer'],calls
  print('PASS RolesError fallback',kind)
 with attempt(kind=kind) as (s,mp):
  real_load=models.load_local; reads=[]
  def load(*a,**kw):
   reads.append(1)
   if len(reads)>1: raise models.ModelsError('diagnostic-secret')
   return real_load(*a,**kw)
  mp.setattr(models,'load_local',load)
  step=models.resolve_task_role('developer',store.get_task(s.conn,s.task))
  expected_source='role_models' if kind=='role_models' else 'ярус strong'
  assert step.source==expected_source and len(reads)==1
  assert len(step)==4 and isinstance(step,models.TaskModel)
  assert models.TaskModel(*step)==step
  assert step._replace(withdrawn='fixture').local is step.local
  assert roles.provider('developer',local=step.local,resolved_provider=step.resolution.provider if kind=='role_models' else None)==('codex' if kind=='role_models' else 'claude')
  assert len(reads)==1
  print('PASS source and four-field API',kind)

with attempt() as (s,mp):
 mp.setattr(roles,'load',lambda:{})
 with pytest.raises(roles.RolesError): roles.provider('developer',resolved_provider='codex')
 print('PASS missing role before resolved provider')
with attempt() as (s,mp):
 error=models.ModelsError('fixture-primary'); calls=[]
 def load(): calls.append(1); raise error
 mp.setattr(models,'load_local',load)
 try: models.resolve_task_role('developer',store.get_task(s.conn,s.task))
 except models.ModelsError as exc: assert exc is error
 else: raise AssertionError('primary error lost')
 assert runner._resolved_task_model('developer',store.get_task(s.conn,s.task)) is None
 for task,rolemap,cls in [(None,{'developer':{}},models.RoleTierError),({'model_set':'broken','model_set_members':'bad'},{},models.TaskSetError)]:
  calls.clear(); mp.setattr(roles,'load',lambda:rolemap)
  with pytest.raises(cls): models.resolve_task_role('developer',task)
  assert not calls
 print('PASS primary error and refusal order')
with attempt() as (s,mp):
 resolved=models.resolve_task_role('developer',store.get_task(s.conn,s.task))
 legacy=models.TaskModel(*resolved); calls=[]
 def two_args(role,task): calls.append((role,task)); return legacy
 mp.setattr(models,'resolve_task_role',two_args)
 run(s,'codex','gpt-6-astra','role_models')
 assert len(calls)==1 and calls[0][0]=='developer'
 print('PASS two-argument resolver and four-field result at runner')
with attempt(kind='tier',model='claude-opus-5') as (s,mp):
 models.model_sets_path().write_text(model_sets_text({'fixture':{'developer':'gpt-6-astra'}},{'developer':{'gpt-6-astra':'допущена'}},{}))
 store.update_task(s.conn,s.task,model_set='fixture',model_set_members=json.dumps({'developer':'gpt-6-astra'}))
 run(s,'codex','gpt-6-astra','набор задачи fixture')
 print('PASS real task set selection')
with attempt(model='claude-opus-5',mapped='claude') as (s,mp): run(s,'claude','claude-opus-5','role_models')
with attempt(override='codex') as (s,mp):
 real_load=models.load_local; calls=[]
 def load(*a,**kw):
  if sys._getframe(1).f_code.co_name=='_local_provider_override':
   calls.append(1)
   if len(calls)==1: raise models.ModelsError('diagnostic-secret')
  return real_load(*a,**kw)
 mp.setattr(models,'load_local',load)
 run(s,'codex','gpt-6-astra','role_models'); assert not calls
 print('PASS ANSWER-4 transient')
print('All supplemental contracts passed; fixtures and patches closed')

```
