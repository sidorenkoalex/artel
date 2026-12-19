## Выяснено
Возврат аудита R1 подтверждён чтением кода на aa49c1e570a11adcab12362858629849fd84f008: notes.py:1478–1485 и :1621–1628 проверяют checkout отдельно от fetch. Прежний AC-5 описывал только отказ fetch. tests/test_doc_commit_module.py:1439 проверяет успешный checkout, поэтому не заменяет различающий случай его отказа.
БД через artel.py show подтверждает задачу в spec_writing и собственную ветку. ТЗ достаточно; ANSWER отсутствует. Зоны, бюджет $25, пять AC, владельцы и два постоянных сценария сохраняются. Дополнение относится к разовой проверке AC-5, developer передаёт свидетельство через PLAN. Предыдущий опыт сохранён ниже; независимый опыт аудитора доступен в SPEC-AUDIT.md.
## Не сработало
Новых неудачных попыток нет. Из прошлого шага: cat отсутствует в PATH, чтение через python3; tests/conftest.py отсутствует, используется корневой conftest.py; карточек knowledge для notes.py не найдено.
## Где остановился
R1 закрыт правкой SPEC: AC-5 содержит отдельные отказы checkout после успешного fetch для прямого вызова и flush, наблюдения удержания/вывода/истории/текста/журнала, нулевые commit/push и различающую мутацию. Уточнено, что сравнение разрешают успешные fetch И checkout. Основание — код и сохранённое свидетельство аудитора; повторно опыт в этом шаге не запускался. SPEC status: ready. GUARD: ок (1 файлов); spec_green_check: expected=actual=пустое множество, отказа нет; два сценария spec_declaration без ошибок. Весь SPEC сверен с ТЗ, владельцами, зонами и покрытием. QUESTIONS.md отсутствует. Кодовая рабочая копия чистая, существующие тесты не менялись.
## Чего не хватило
В прежней редакции не хватало отдельного различающего примера отказа checkout при успешном fetch. Аудит сохранил воспроизводимый опыт обоих путей в SPEC-AUDIT.md; нового опыта для установления смысла требования не требуется.

## Воспроизводимость опыта
Команда: `python3 /private/tmp/artel-priority-probe-01MA6P4.py` из worktree. Сценарий сохранён ниже, чтобы знание не зависело от временного файла. Для каждого примера создаются отдельные bare origin и два клона под TemporaryDirectory; любой git вне его отсекается. Подменены только адреса окружения, допуск тестового вызова, окно и журнал; `_run`, `_flush_pending`, `_flush_batch`, `_attempt` обёрнуты с исполнением оригинала. Fetch/push с отказом — транспортный дубль; конкурентная публикация — настоящий локальный git. Сравниваются история origin, итоговый файл, pending, журнал, статус дерева и число операций. Это диагностика частного пути, не полный опыт общего гейта.

```python
import os, sys, json, tempfile, subprocess, io
from pathlib import Path
from contextlib import ExitStack, redirect_stdout
from unittest.mock import patch
sys.path.insert(0, str(Path.cwd()))
from orchestrator import notes, config, workspace, runner, store, gitcmd, canary
ENV = {k:v for k,v in os.environ.items() if not k.startswith("GIT_")}
def raw(repo,*args):
    p=subprocess.run(["git","-C",str(repo),"-c","core.hooksPath=/dev/null","-c","user.name=Probe","-c","user.email=probe@example.invalid",*map(str,args)],env=ENV,text=True,capture_output=True)
    if p.returncode: raise RuntimeError((args,p.stderr))
    return p.stdout.strip()
def content(a="2",b="2",odd=False):
    first=f"| AKEY | {a} | alpha |"
    if odd: first=f"|AKEY|  {a}   |alpha|"
    return "## Бэклог\n\n| Ключ | П | Состояние |\n|---|---|---|\n"+first+f"\n| BKEY | {b} | beta |\n"
def request(key="AKEY",value="2"):
    return {"kind":"set-priority","key":key,"text":value}
def probe(label,initial,queue=None,mode="",value="2"):
    with tempfile.TemporaryDirectory(prefix="priority-origin-") as tmp:
        root=Path(tmp); origin=root/"origin.git"; author=root/"author"; work=root/"work"
        origin.mkdir(); author.mkdir()
        raw(origin,"init","--bare","-q","-b","main")
        raw(author,"init","-q","-b","main")
        (author/"docs").mkdir(); (author/notes.BACKLOG_REL).write_text(initial)
        raw(author,"add","."); raw(author,"commit","-qm","initial")
        raw(author,"remote","add","origin",origin); raw(author,"push","-q","origin","main")
        raw(root,"clone","-q",origin,work)
        pending=root/".artel/notes-pending"; pending.mkdir(parents=True)
        for i,r in enumerate(queue or []):
            (pending/f"{i+1:013d}-probe.json").write_text(json.dumps(r))
        events=[]; journals=[]; paths=[]; conflict=[False]
        before=raw(origin,"rev-parse","main")
        def in_repo(repo,*args,**kwargs):
            repo=Path(repo).resolve()
            assert repo.is_relative_to(root.resolve()), repo
            args=tuple(map(str,args)); events.append(args)
            if args[0]=="fetch" and mode=="fetch-fail":
                return subprocess.CompletedProcess(args,1,"","simulated fetch failure")
            if args[0]=="push" and mode=="push-fail":
                return subprocess.CompletedProcess(args,1,"","simulated push failure")
            if args[0]=="push" and mode=="conflict" and not conflict[0]:
                conflict[0]=True
                (author/notes.BACKLOG_REL).write_text(content("2"))
                raw(author,"add","."); raw(author,"commit","-qm","concurrent author")
                raw(author,"push","-q","origin","main")
            return subprocess.run(["git","-C",str(repo),"-c","core.hooksPath=/dev/null","-c","user.name=Probe","-c","user.email=probe@example.invalid",*args],env=ENV,text=True,capture_output=True)
        with ExitStack() as stack:
            for obj,name,new in [(config,"ROOT",root),(config,"MAIN_BRANCH","main"),(workspace,"ensure_clone",lambda *a:(work,None)),(workspace,"repo",lambda *a:work),(runner,"in_role_environment",lambda:False),(notes,"_silence_window_reason",lambda:None),(store,"db",lambda:None),(store,"journal",lambda *a,**k:journals.append(a[2:])),(canary,"refuse_main_move_during_canary",lambda *a:None),(gitcmd,"in_repo",in_repo)]:
                stack.enter_context(patch.object(obj,name,new))
            for name in ("_run","_flush_pending","_flush_batch","_attempt"):
                original=getattr(notes,name)
                def wrapper(*args,_original=original,_name=name,**kwargs):
                    paths.append(_name); return _original(*args,**kwargs)
                stack.enter_context(patch.object(notes,name,wrapper))
            out=io.StringIO(); code=0
            with redirect_stdout(out):
                try: notes.cmd_note(["--flush"] if queue is not None else ["--set-priority","AKEY","--text",value])
                except SystemExit as exc: code=exc.code
        after=raw(origin,"rev-parse","main")
        result={"case":label,"exit":code,"output":out.getvalue().strip(),"paths":paths,"commits_delta":int(raw(origin,"rev-list","--count",f"{before}..{after}")),"commit_attempts":sum("commit" in e for e in events),"push_attempts":sum(e[0]=="push" for e in events),"fetch_attempts":sum(e[0]=="fetch" for e in events),"pending":[json.loads(p.read_text()) for p in sorted(pending.glob("*.json"))],"journals":journals,"origin_text":raw(origin,"show",f"main:{notes.BACKLOG_REL}"),"bytes_unchanged":raw(origin,"show",f"main:{notes.BACKLOG_REL}")==initial.strip(),"work_status":raw(work,"status","--porcelain")}
        print(json.dumps(result,ensure_ascii=False))
probe("direct-equal",content())
probe("direct-spaced",content("П 2",odd=True),value="П2")
probe("direct-change",content("1"))
probe("direct-conflict",content("1"),mode="conflict")
probe("flush-equal",content(),queue=[request()])
probe("flush-mixed",content(),queue=[request(),request("BKEY","3")])
probe("flush-dependent-failure",content("1"),queue=[request(),request(),request("BKEY","3")],mode="push-fail")
probe("flush-conflict",content("1"),queue=[request()],mode="conflict")
probe("flush-order",content(),queue=[request(value="3"),request()])
probe("direct-fetch-failure",content(),mode="fetch-fail")
probe("flush-fetch-failure",content(),queue=[request()],mode="fetch-fail")

```
