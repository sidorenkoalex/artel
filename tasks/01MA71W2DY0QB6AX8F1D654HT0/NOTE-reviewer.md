## Выяснено
REVIEW iteration 5 сохранён: changes_requested. R4-F1 accepted, R5-F1 open. HEAD 1abe4eaf9848dabfb10374815e133aba3f07e0f7, дерево 9e767afe24384b85f5b3c1be5060bd6608383fff; show подтвердил review. Все семь SHA256 совпали с ANSWER-11/PLAN.
R5-F1: role_models без role_providers, карта противоположного провайдера; OSError второго чтения каталога меняет команду, источник среды, версию и оба события. Подтверждено в двух направлениях; контроли и f8674c2f сохраняют исполнителя. 8 случаев, rc=0. Реальный provider.environment наблюдался обёрткой, значения сверены с env на spawn.
R4-F1: 16 случаев базы 6165c4c и текущих тел — оба направления яруса и оба R3-F1, со сбоем и без. Исправление сохраняет назначение. Поле both_events в печати базы — ожидаемая строка, новые поля базы не утверждались.

## Не сработало
Первый опыт ANSWER-11: rc=1 на неверном ожидании одного чтения каталога. Два дополнительных чтения идут из required_tools; трассировка их различила. Исправленный опыт завершён rc=0, ловушка второго Path.read_text сохранена. Реальных CLI/сети не было.

## Где остановился
218 passed и 9 subtests passed двумя адресными группами (139/79), rc=0. Планка 9 passed in 5.04s, внешний pytest 5.63s, rc=0; выкладки нет. Guard REVIEW: ок (1 файлов), rc=0; git diff --check rc=0, git status пуст. Код/тесты не правились, мерж/коммит/полный набор не выполнялись. ANSWER-11 даёт применимый sysctl-опыт Оператора. Исходники ниже; базовые тела только в памяти, ExitStack закрыл ресурсы. Лок по ANSWER-9: 89e35ae443c2fb2b37b31ecf2c54f35b27b9b36d.

## Чего не хватило
Адресно прочитаны catalog_model, обработка CatalogError, journal_attempt и границы sandbox для R5-F1. Чужие записки не читались. Отсутствие baseline-run записано в «Предложения системе» REVIEW.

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
