---
task: 01MA8XXY313DNJX67YXBKQMDMQ
type: review
author_role: reviewer
status: approved
iteration: 3
schema_version: 5
---

# REVIEW: measure — восстановление замеров в штатной очереди

## Соответствие SPEC

Фаза A: покрытие PLAN полное для требований 1–9, 7.1–7.4 и AC-10. Шаги проверяемы, монолит принят. Доработки ограничены пятью группами ANSWER-8 и учётом собственного временного пути ANSWER-9. План описывает влияние и обратимый откат без удаления данных замеров.

Фаза B: прочитаны все восемь частей пакета. Проверяемый HEAD eac4b0ab17a6cd40a9ed4c11b1c6b25ac8d50a69, база неизменности SPEC 4e0f3b6c2a8e04369a7adcab640df477e942623a. Дополнительно сверён diff от предыдущего вердикта 1beb458dc3a5344177daceed0d49a1ead3b8c738. Исполненный measure.py имеет SHA-256 1acae572a5cb339640f323a493ae5895783f62bd6fdaec1b50a92b441d9e14b2, как в итоговом PLAN. PLAN пакета: 325db605633790399402317ff7be1caeda55c080772708eb0d1e4454abd2846a; приложений нет.

| Требование | Вердикт | Комментарий |
|---|---|---|
| 1 | OK | Роль запрещена до разбора; диспетчер, аргументы и ранние отказы проверены малыми тестами. |
| 2 | OK | guarded, lock_windows, make_copies, split_job и единая run_queue; журналы обоих режимов ниже. |
| 3 | OK | Карта вне очереди известных id; R1-F1 и совместимое принятие проверены независимо. |
| 4 | OK | Шесть контролей, медиана, объединение функций, максимум процессов сохранены. |
| 5 | OK | Выборка и declared соответствуют diff; снимок патча применяется из тех же байтов, состав и суммы перепроверяются. |
| 6 | OK | Зависимые отборы и правила исходов сохранены; очередь остаётся единственным владельцем восстановления. |
| 7, 7.1–7.4 | OK | Проверены C03/C04, повреждённый DONE, входы, структуры JSON, повтор после прерывания JSON.tmp. |
| 8 | OK | Основания повторно проверяются перед паспортом и после отчёта; чужая правка другого файла не входит в доверенный снимок. |
| 9 | OK в пределах ревью | AC-9/G03 проверен; живой AC-8 итоговой версии — приёмке Оператора по SPEC/ANSWER-9. |
| AC-10 | OK | Постоянная функция и все 314 вариантов штатной разовой планки прошли. |

AC-9/G03: AST прежних функций и классов measure.py сравнён с базой SPEC: изменён только run_queue. Job, split_job, job_status, _saved, _save, run_job и _fingerprint сохранены. В diff нет смены прежних лимитов и замков. _queue_children:1248 общий для живой обработки и чтения истории; _QueueHistory не запускает процессы. execute_batch лишь делит задания и передаёт отбор/basis; вторых retry/rest/STOPPED в команде нет. Проверены cmd_measure, _Measurement, _measure_declared и вспомогательные функции: прямых suite_lock.acquire/release, _base_copy, _pytest_command, terminate_process_group, регистрации сигналов, acceptance.run_full_suite и исполнения doc-commit нет. Единственный прямой run_job командного слоя — map_jobs для ids=None. Проверка патчей использует частный индекс/объекты.

G01: старые тестовые функции AST-идентичны базе; общий код тестового модуля не изменён. Добавлены ровно пять функций автора тестов по SPEC. Четыре AC-1–4 побайтно совпали с донором 9b4296d8. Заявки мутаций называют наблюдаемые различия; AC-10 проверяет реальные запуски и повтор без работы. SHA-256 разового test_measure_command.py 87a19369a89e8eae7355c219581a59c850988b860c70644af424279738eba84d, test_measure_resume.py 036150d99a423ffbbea3a7c7353985898eb371ae8cd0fd74476f7dac5637b903. Закреплённые функции и общий код после предыдущего вердикта не менялись. Новых постоянных проверок и предложений их добавить нет. Разовые диагностические пробы ниже разрешены ANSWER-8/9; в планку и tests/ не добавлены. Отдельная выписка нового состава закрепления не требуется.

С3.2: _Measurement.written:2099 теперь обновляет в снимке только записанный путь и удалённый собственный временный путь; verify_basis:2113 проверяет очередь перед выдачей результата. check_out:2070 перепроверяет declared; _QueueHistory.scan:1381 перечитывает согласованные дополнения и валидирует DONE. Эти внутренние изменения сохраняют входы, выходы и маршрут Оператора. Действующие SPEC §1 и conventions-core не поручают measure роли: запрет первым действием cmd_measure и белый список диспетчера сохранены и проверены AC-1. Правки инструкций или полномочий не нужны. Приложений к PLAN нет. CI из пакета зелёный для eac4b0ab; это не свидетельство будущего мержа или живого AC-8.

## Замечания

Новых blocker/major/minor не обнаружено. R1-F1 повторно проверен, остаётся accepted.

## Реестр замечаний

| id | статус | файл/строка | суть | последствие | решение |
|---|---|---|---|---|---|
| R1-F1 | accepted | orchestrator/measure.py:2153 | Принятие появившейся карты без полной сверки параметров | Перезапись несовместимого каталога | Повторная независимая проба на eac4b0ab: расхождения дают 2, ноль run_job, неизменные байты; совместимая карта — 0 без перезаписи |

## Вердикт

approved. Обе фазы завершены. Открытых замечаний нет; R1-F1 accepted. Исправления ANSWER-8/9 подтверждены независимыми пробами и штатной планкой. Живой AC-8 итоговой версии остаётся на приёмке Оператора.

## Проверено исполнением

Исполнитель всех перечисленных ниже проб — reviewer на указанном HEAD. Управляемые пробы используют настоящие обработчик, очередь, сохранение и guarded; подменены run_job, окна и чтение клона. Они не заменяют живой AC-8. Полный набор tests/, публикация и мерж не выполнялись.

- Четыре модуля: `python3 -m pytest tests/test_measure.py tests/test_measure_executor.py tests/test_measure_plug.py tests/test_01m5m0kqpv0fj9nsmdcq3xb76w_help_registry.py -p no:cacheprovider -p timeout -o timeout=120 -q` — 32 passed, 11 subtests passed, 1.36 с, код 0; внешний таймаут 180 с.
- `python3 /Users/al.sidorenko/projects/artel/orchestrator/artel.py plank-run 01MA8XXY313DNJX67YXBKQMDMQ test_measure_resume.py` — 314 passed, итог пульта 62.55 с, код 0; штатный таймаут раннера, pytest timeout=120.
- `python3 /Users/al.sidorenko/projects/artel/orchestrator/artel.py plank-run 01MA8XXY313DNJX67YXBKQMDMQ test_measure_command.py` — 17 passed, итог пульта 53.60 с, код 0. Прогоны планки последовательны, штатная выкладка убрана пультом.
- Дополнительный C03 через cmd_measure: управляемый первый вызов создаёт готовый staged с внешней картой; при выдаче окна второго вызова staged переименован в ранее отсутствовавший out. Второй вызов — 0, журнал run_job пуст, байты plan.json прежние. Вход — один fast без функций, шесть завершённых контролей; чтение клона, окна и run_job подменены как в приведённой пробе публикации.
- `git diff --check` — код 0. AST-сверка и сравнение донорских функций успешны.
- Пустой старый вызов без копий даёт ValueError «нет копий»; расширенный проверочный — results={}, windows=0, lock_seconds=0, каталог не создан.
- AC-9: по одной копии, revision=revision, группа file:1:s1:2, ids a,b,c. Обычный запуск во всех трёх вариантах (база без resume, HEAD без resume, HEAD с resume): `[(part, file:1:s1:2, [a,b,c])]`. CUT после start(a): `[(part, file:1:s1:2, [a,b,c]), (part~retry, file:1:s1:2, [a]), (part~rest, file:1:s1:2, [b,c])]`. Все итоговые id passed; повторное чтение во всех шести случаях — `[]`, ноль run_job. База загружена в отдельный модуль памяти, рабочие исходники не менялись.
- C03: part(a) готов, запрос part(ab). Если сосед завершил ab перед выдачей окна, текущий журнал пуст. Если сосед добавил independent(z), текущий журнал `[(part~extend, file:1:s1:2, [b])]`; оба basis проходят публичную проверку вместе, запись соседа сохранена.
- DONE: исчезновение records, оборванный JSON, скаляр, чужой id и потеря teardown каждый дают ValueError «противоречивые records DONE part», ноль run_job, побайтово неизменное повреждённое состояние. Число вместо описи и запись без ids дают диагностируемый ValueError; parameters.json со списком — код 2 с именем файла.
- C04/C07: при записи outcomes.tsv удалён статус контроля, изменены records, карта, plan.json либо parameters.json. Каждый вариант даёт 2, passport.json отсутствует, чужие изменения сохранены. Замена внешней карты после разбора даёт 2 до заданий. Неизменённый контрольный пример — 0.
- Declared: после снимка замена либо удаление mutation-001.diff отвергаются check_out с причиной «состав или сумма патчей». По diff git apply читает именно временный снимок исходных байтов.
- R1-F1: per_function=9 при запросе 4, неверные map_sha256 и plan_sha256 дают 2 без run_job, все байты сохранены. Совместимый каталог и карта без parameters дают 0 без run_job; байты карты неизменны.
- C06/ANSWER-9: Interrupted(15) после записи tmp перед replace для map.pending.json, plan.pending.json, passport.json и повторного parameters.json: каждый случай 143→0. Серия четырёх прерываний: 143→143→143→143→0. Итог result паспорта во всех случаях равен непрерванному эталону. На цепочку семь уникальных ключей run_job, подтверждённые задания не повторены. Изменение foreign.tmp при публикации замечается: 143→2 с диагностикой изменения во время записи. Настоящие сигналы и ресурсы процесса остаются AC-8.

`python3 scripts/guard.py <каталог документов>/REVIEW.md` — GUARD: ок (1 файлов). `git status --short` после прогонов пуст; код не менялся.

Воспроизводимые исходники разовых проб сохранены ниже в этом REVIEW; временные пути не являются единственным носителем свидетельства. Запуск: `PYTHONPATH=. python3 <файл с соответствующим кодом>`.

### Проба очереди и публикации

```python
import contextlib, io, json, tempfile, subprocess, types, sys, hashlib
from pathlib import Path
from unittest.mock import patch
from orchestrator import measure as m, suite_hold

class W:
    deadline = suite_hold.limit_bound()
    def clock(self): return 0
    def close(self): pass
def windows(*a):
    while True: yield W()
def rows(ids):
    return [dict(kind='stage',id=t,stage=s,outcome='passed',duration=1) for t in ids for s in ('setup','call','teardown')]
def snap(p): return {str(f.relative_to(p)):f.read_bytes() for f in p.rglob('*') if f.is_file()}
def request(mod,state,ids='abc',resume=True,win=None):
    job=mod.Job(key='part',paths=('tests/test_x.py',),ids=tuple(ids),group='file:1:s1:2',seed='s1')
    kw={'resume':dict(groups={job.group:dict(ids=list(ids),continue_incomplete=False)},basis=[],continued=set(),check_inputs=lambda:None)} if resume else {}
    return mod.run_queue([job],[state/'copy'],'revision',state,win or windows(),**kw)

source=subprocess.check_output(['git','show','4e0f3b6c2a8e04369a7adcab640df477e942623a:orchestrator/measure.py'],text=True)
base=types.ModuleType('orchestrator.review_base');sys.modules[base.__name__]=base
exec(compile(source,'base-measure.py','exec'),base.__dict__)
for mod,mode in ((base,False),(m,False),(m,True)):
    for cut in (False,True):
        with tempfile.TemporaryDirectory() as d:
            state=Path(d)/'jobs';calls=[]
            def run(copy,rev,job,window):
                calls.append([job.key,job.group,list(job.ids)])
                records=[dict(kind='start',id=job.ids[0])] if cut and len(calls)==1 else rows(job.ids)
                status=mod.job_status(job.ids,records,cut and len(calls)==1)
                return dict(status=status['status'],tests=status['tests'],records=records)
            with patch.object(mod,'run_job',run):
                result=request(mod,state,resume=mode); first=list(calls);calls.clear()
                again=request(mod,state,resume=mode)
            assert calls==[] and result['results']['part']['tests']==dict.fromkeys('abc','passed')
            print('AC9',mod.__name__,mode,cut,json.dumps(first),'repeat',calls)

for corruption in ('missing','json','scalar','id','teardown','inventory-number','inventory-ids'):
    with tempfile.TemporaryDirectory() as d:
        state=Path(d)/'jobs'
        def run(c,r,j,w): return dict(status=m.JOB_DONE,tests=dict.fromkeys(j.ids,m.PASSED),records=rows(j.ids))
        with patch.object(m,'run_job',run): request(m,state,'a')
        p=state/'part.records.jsonl'
        if corruption=='missing': p.unlink()
        elif corruption=='json': p.write_text('{')
        elif corruption=='scalar': p.write_text('1\n')
        elif corruption=='id': p.write_text(p.read_text().replace('"a"','"z"'))
        elif corruption=='teardown': p.write_text('\n'.join(x for x in p.read_text().splitlines() if 'teardown' not in x))
        elif corruption=='inventory-number': (state/'queue-history.json').write_text('5')
        else:
            p=state/'queue-history.json';data=json.loads(p.read_text());del data[0]['ids'];p.write_text(json.dumps(data))
        before=snap(state)
        with patch.object(m,'run_job',side_effect=AssertionError('unexpected run')):
            try: request(m,state,'a')
            except ValueError as e: print('corruption',corruption,str(e))
            else: raise AssertionError(corruption)
        assert snap(state)==before

for independent in (False,True):
    with tempfile.TemporaryDirectory() as d:
        state=Path(d)/'jobs';calls=[];neighbor=[]
        def run(c,r,j,w):
            calls.append([j.key,j.group,list(j.ids)])
            return dict(status=m.JOB_DONE,tests=dict.fromkeys(j.ids,m.PASSED),records=rows(j.ids))
        with patch.object(m,'run_job',run):
            request(m,state,'a')
            def wait():
                if independent:
                    job=m.Job(key='independent',paths=('tests/test_x.py',),ids=('z',),group='other')
                    neighbor.append(m.run_queue([job],[state/'copy'],'revision',state,windows(),resume=dict(groups={'other':dict(ids=['z'],continue_incomplete=False)},basis=[],continued=set(),check_inputs=lambda:None))['basis'])
                else: neighbor.append(request(m,state,'ab')['basis'])
                calls.clear()
                yield W()
            got=request(m,state,'ab',win=wait())
            m.run_queue([],[],'revision',state,(),resume=dict(groups={},basis=[*neighbor,got['basis']],continued=set(),check_inputs=lambda:None))
            assert got['results']['part']['tests']==dict.fromkeys('ab','passed')
            print('C03',independent,calls)

def command(case,cuts=()):
    with tempfile.TemporaryDirectory() as d:
        root=Path(d);out=root/'out';external=root/'external.json';calls=[];fired=[];foreign={};remaining=list(cuts)
        mapping=dict(revision='revision',seed='s1',tests={'tests/test_x.py::fast':dict(outcome='passed',cost=1,functions=[],processes=0,python_processes=0)},outside_tests={},outside_files={},general_order_files=[])
        external.write_text(json.dumps(mapping))
        def read(clone,*args,**kw): return 'tests/test_x.py\n' if args[0]=='ls-tree' else 'revision\n'
        def run(c,r,j,w):
            calls.append([j.key,j.group,j.ids]);ids=j.ids or ['tests/test_x.py::fast']
            return dict(status=m.JOB_DONE,tests=dict.fromkeys(ids,m.PASSED),records=rows(ids))
        orig=Path.write_text;replace=Path.replace
        def write(p,text,**kw):
            value=orig(p,text,**kw)
            if p.name=='outcomes.tsv' and not fired and case in ('status','records','map','plan','parameters'):
                fired.append(case)
                if case in ('status','records'):
                    target=sorted((out/'jobs').glob('*.'+('status.json' if case=='status' else 'records.jsonl')))[0]
                    if case=='status': target.unlink();foreign[target]=None
                    else: orig(target,target.read_text().replace('passed','failed'));foreign[target]=target.read_bytes()
                else:
                    target=external if case=='map' else out/(case+'.json');v=json.loads(target.read_text());v['per_function' if case=='parameters' else 'foreign']=9;orig(target,json.dumps(v));foreign[target]=target.read_bytes()
            return value
        def ren(p,t):
            if remaining and p.name==remaining[0]+'.tmp' and (remaining[0]!='parameters.json' or Path(t).exists()):
                remaining.pop(0);raise m.Interrupted(15)
            value=replace(p,t)
            if case=='foreign' and p.name=='passport.json.tmp': orig(out/'foreign.tmp','changed')
            return value
        def declared(*args):
            if case=='external': orig(external,json.dumps(dict(mapping,tests={})))
            return []
        codes=[]
        with patch.object(m.runner,'in_role_environment',return_value=False),patch.object(m.workspace,'repo',return_value=root),patch.object(m,'_measure_read',read),patch.object(m,'_measure_declared',declared),patch.object(m,'lock_windows',windows),patch.object(m,'make_copies',return_value=[root/'copy']),patch.object(m,'run_job',run),patch.object(Path,'write_text',write),patch.object(Path,'replace',ren):
            for attempt in range(len(cuts)+1):
                if case=='foreign' and out.exists(): orig(out/'foreign.tmp','original')
                err=io.StringIO()
                argv=['tests/test_x.py','--no-declared','--rev','revision','--out',str(out),'--procs','1']
                if not cuts: argv+=['--map',str(external)]
                with contextlib.redirect_stdout(io.StringIO()),contextlib.redirect_stderr(err): code=m.cmd_measure(argv)
                codes.append(code)
        expected=0 if case=='success' else 2
        assert codes==[143]*len(cuts)+[expected],(case,codes,err.getvalue())
        for target,data in foreign.items(): assert (target.read_bytes() if target.exists() else None)==data
        if case not in ('success','foreign'): assert not (out/'passport.json').exists()
        if case=='success': assert len(calls)==len({c[0] for c in calls})
        print('COMMAND',case,list(cuts),codes,'calls',len(calls),err.getvalue().strip())
        if case=='success': return json.loads((out/'passport.json').read_text())['result']
for case in ('status','records','map','plan','parameters','external','success'): command(case)
baseline=command('success')
for name in ('map.pending.json','plan.pending.json','passport.json','parameters.json'): assert command('success',[name])==baseline
assert command('success',['map.pending.json','plan.pending.json','parameters.json','passport.json'])==baseline
command('foreign',['plan.pending.json'])

```

### Проба R1-F1 и declared

```python
import contextlib,io,json,tempfile,hashlib
from pathlib import Path
from unittest.mock import patch
from orchestrator import measure as m
for case in ('parameter','map_digest','plan_digest','compatible','map_only','parameters-list'):
 with tempfile.TemporaryDirectory() as d:
    root=Path(d);out=root/'out';before={}
    def snapshot(): return {str(p.relative_to(out)):p.read_bytes() for p in out.rglob('*') if p.is_file()}
    class W:
        def close(self): pass
    def windows(*args):
        out.mkdir()
        data=json.dumps(dict(revision='revision',seed='s1',tests={},outside_tests={},outside_files={},general_order_files=[])).encode()+b' \n'
        (out/'map.json').write_bytes(data)
        params=dict(revision='revision',test_file=None,seeds=['s1','s2','s3'],sample_seed=20261204,per_function=9 if case=='parameter' else 4,declared={},no_declared=False,map_only=True,map_sha256='wrong' if case=='map_digest' else hashlib.sha256(data).hexdigest())
        if case=='parameter': params.pop('map_sha256')
        if case=='plan_digest': (out/'plan.json').write_text('{}');params['plan_sha256']='wrong'
        if case!='map_only': (out/'parameters.json').write_text(json.dumps([] if case=='parameters-list' else params))
        before.update(snapshot());yield W()
    def read(c,*args,**kw): return 'tests/test_x.py\n' if args[0]=='ls-tree' else 'revision\n'
    err=io.StringIO()
    with patch.object(m.runner,'in_role_environment',return_value=False),patch.object(m.workspace,'repo',return_value=root),patch.object(m,'_measure_read',read),patch.object(m,'lock_windows',windows),patch.object(m,'run_job',side_effect=AssertionError('work')),contextlib.redirect_stdout(io.StringIO()),contextlib.redirect_stderr(err):
        code=m.cmd_measure(['--map-only','--rev','revision','--per-function','4','--out',str(out)])
    assert code==(0 if case in ('compatible','map_only') else 2)
    assert before['map.json']==snapshot()['map.json']
    if code==2: assert before==snapshot()
    print('R1',case,code,err.getvalue().strip())
for remove in (False,True):
 with tempfile.TemporaryDirectory() as d:
    root=Path(d);p=root/'mutation-001.diff';p.write_text('old')
    args=m._measure_args(['tests/test_x.py','--declared',str(root),'--out',str(root/'out')])
    measurement=m._Measurement(args,root,'revision',[],root/'out',{'declared':{p.name:hashlib.sha256(b'old').hexdigest()}},[])
    if remove: p.unlink()
    else: p.write_text('new')
    try: measurement.check_out()
    except ValueError as e: print('declared',remove,str(e))
    else: raise AssertionError('accepted changed declared')

```

## Предложения системе

Новых системных аномалий не обнаружено.
