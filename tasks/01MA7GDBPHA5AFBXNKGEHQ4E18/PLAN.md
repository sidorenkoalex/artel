---
task: 01MA7GDBPHA5AFBXNKGEHQ4E18
type: plan
author_role: developer
status: ready
schema_version: 5
---

# PLAN: Команда measure

## Подход
В orchestrator/measure.py добавлен слой команды поверх неизменённых правил и исполнителя. Чистые mutation_outcomes, mutations_diff и outcomes_text отвечают за исходы и форматы. _Measurement соединяет карту, контроль, выборку, прогоны и паспорт. Диспетчер orchestrator/artel.py регистрирует команду и передаёт её код завершения через sys.exit; белый список ролей не меняется.

Проверки формы, ревизии, карты, заявленных патчей, параметров и сумм выполняются до замка. Для declared используется частный индекс и каталог объектов git с чтением объектов клона: рабочая копия и ссылки клона не меняются. Перечень затронутых путей читается без распознавания переименований, чтобы проверить обе стороны переноса.

Карта с неизвестными id идёт через run_job, can_start и _save/_saved; задания известных id пакетируются по этапам и передаются run_queue после split_job. Рабочие копии создаются после взятия окна. guarded сохраняет ответственность за сигналы и уборку. Повтор читает план с проверкой суммы, восстанавливает типы пар функций и использует сохранённые результаты.

Возврат R1-F1: сохранить все места declared (файл, функция, исходный текст, замена, координаты и смещение от def), передать sites в план; добавить declared_file в заголовки сводного diff. Проверить существующие тесты и планку без изменения закреплённых проверок.

## Шаги
1. Выполнено: чистые функции форматов/исходов, проверка аргументов и регистрация CLI.
2. Выполнено: карта с повтором общего сбора, шесть контролей, медиана цен и объединение покрытия, механические/заявленные мутации, контроль прочих и повторы failed, продолжение.
3. Выполнено: паспорт JSON/Markdown, TSV, патчи и пять строк публикации, регенерация docs/codebase-map.md. Проверки приведены ниже.

## Покрытие требований
| Требование | Шаг и реализация |
|---|---|
| 1 | 1: cmd_measure, _measure_args, регистрация artel.py |
| 2 | 2: guarded, lock_windows, make_copies, split_job, run_queue |
| 3 | 2: _Measurement.collect_map и map_jobs |
| 4 | 2: full и build_plan, шесть контролей |
| 5 | 2: build_plan, существующие select_functions/mutation_sites/pick_mutations/functions_at |
| 6 | 2: mutations, execute_batch, mutation_outcomes |
| 7 | 2: parameters.json, суммы карты/плана, сохранённые итоги исполнителя |
| 8 | 3: _measure_report, outcomes_text, mutations_diff и cmd_measure |
| 9 | 2, 3: прежний исполнитель, отсутствие записи в origin, штатная уборка |

## Влияние на систему
Изменены orchestrator/measure.py, orchestrator/artel.py и генерируемая карта. Гейты, белый список ролей, лимиты и существующие исполнители сохраняются. Сверка AST существующих функций и классов measure.py с HEAD 9320c07569b61fa7164c9e8a770aa435dddced33: изменённых узлов нет. Откат — revert коммита задачи после штатного автокоммита пульта.

Закреплённые тесты не менялись и дополнительные проверки не добавлялись: новые поверхности уже покрыты четырьмя функциями test_ac1_measure_command_role_and_dispatch, test_ac2_measure_command_argument_boundaries, test_ac3_measure_command_output_formats, test_ac4_measure_command_mutation_outcomes в tests/test_measure.py. Соединение этапов держит закреплённая разовая планка AC-5–7. Поэтому отдельная выписка лока для дополнительных правок тестов не требовалась.

## Исправление ревью R1-F1
В _measure_declared_sites изменения исходного и наложенного текста разбиваются на блоки строк для каждого затронутого файла. Каждый блок сохраняет file, function, line/col, end_line/end_col, original и replacement; блок, пересекающий несколько функций, представлен для каждой функции. Координаты задают полуоткрытый диапазон строк; def_offset присутствует только у функций. _measure_declared сохраняет sites, build_plan переносит их в plan.json. mutations_diff добавляет declared_file к виду в заголовке, не меняя kind плана и байты патча.

Проверки возврата: 31 passed (1.27 с) для тех же четырёх модульных файлов; штатный plank-run всей планки — 17 passed (39.25 с), код 0. Одноразовое наблюдение на литералах двух файлов: четыре места (уровень модуля, f, g, h), original/replacement сохранены; у функций def_offset=1, у модуля поля нет; заголовок `# mutation-014 orchestrator/a.py::f заявленная mutation-001.diff`. Закреплённые проверки не менялись, дополнительные тестовые файлы/функции не создавались. Карта регенерирована, git diff --check чист.

## Проверки первой сдачи
- python3 -m pytest tests/test_measure.py tests/test_measure_executor.py tests/test_measure_plug.py tests/test_01m5m0kqpv0fj9nsmdcq3xb76w_help_registry.py -p no:cacheprovider -p timeout -o timeout=120 — 31 passed, 1.39 с.
- Штатный plank-run 01MA7GDBPHA5AFBXNKGEHQ4E18 на реализации с валидацией карты и передачей кода CLI — 17 passed, 39.44 с (сводка раннера 38.69 с).
- Первый прогон выявил восстановление списков вместо tuple при чтении плана и две недостаточные диагностики: исправлено. Пакетирование этапов сократило исполнение планки с 138 до 39 с. Отдельный повтор проверки параметров после исправления — 1 passed.
- После уточнения перечня путей declared через --no-renames: штатный plank-run test_measure_command.py::test_ac6_real_map_and_read_refusals — 1 passed, 19.73 с.
- scripts/codebase_map.py выполнен; git diff --check без замечаний. guard PLAN проверяется с итоговым status: ready.
- Полный набор tests/ не запускался, слияний и публикаций не было.

## Риски
AC-8 (живые окна, конкуренция и SIGTERM) по SPEC выполняет сессия Оператора на приёмке; разработчик не приписывает себе этот результат. AC-9 проверяет ревьювер. Локально проверены автоматизированные AC-1–7 и неизменность прежних узлов. Настоящий замер всего репозитория в объём задачи не входит.

## Предложения системе
`scripts/guard.py --help` трактуется как имя артефакта и возвращает «файл не найден». Добавить штатную краткую справку CLI; повтор отказа не выполнялся.

## Возврат ANSWER-10: план исправления
1. Ленивое получение только копий make_copies после открытия окна очередью; готовая очередь не создаёт ресурсов.
2. Разделение записей попыток по start, завершённость по teardown, приоритет окончательных tests очереди.
3. Проекция others только непойманных мутаций для итогового passport без изменения сохранённого плана.
4. Сначала временный план, затем сохранённая сумма, затем публикация; продолжение проверяет сумму временного плана.
5. Отдельный список остановленных групп и причины неисполненных мутаций.
Проверки: безопасные одноразовые опыты ANSWER-10, существующие модульные тесты и штатный plank-run. Закреплённые тесты не правятся.

## Выполнение ANSWER-10
Все пять пунктов исправлены в слое команды orchestrator/measure.py. Исходный HEAD шага: 792b270b78d49cc1a0eb25600a1e4480cfcc199f. Код сдаётся незакоммиченным для штатного checkpoint. Блок правил и исполнителя до разделителя «команда» побайтно совпадает с HEAD; закреплённые тесты, гейты и лимиты не изменены. REVIEW approved предыдущей итерации не редактировался.

- P0: run_queue получает ленивую последовательность Copies. Получение настоящих копий происходит при разворачивании очередью свободных копий после settle и открытия окна. Готовое состояние не открывает окно и не вызывает make_copies/run_job. Каталог результатов больше не может выступить рабочей копией. Для первого запуска окно берётся до создания каталога состояния очередью.
- P1 исходов: окончательные tests исполнителя имеют приоритет; записи без итогов читаются только после teardown. start отделяет попытки; цена и карта берутся из последней завершённой попытки, без примеси снятой.
- P1 прочих: итоговый паспорт получает поверхностную проекцию плана с others только для not_caught_by_file; кандидаты сохраняются до фильтра контроля, исходный plan.json не меняется.
- P1 записи: plan.pending.json записывается полностью, его сумма сохраняется в parameters.json, затем он переименовывается в plan.json. До сохранения суммы временный план не принимается и допускается пересчёт. После сохранения суммы продолжение читает и проверяет временный план, если публикация не успела завершиться. Опубликованный план без суммы и любая порча подтверждённых байтов отклоняются до замка.
- Отчёт: отдельная таблица остановленных групп и колонка причины у каждой неисполненной мутации; остальные таблицы и JSON заданий сохранены.

Изменяется только внутренняя реализация уже предписанного SPEC поведения команды Оператора. CLI, маршрут роли (отказ), порядок сверки входов, владельцы проверок и публикация через печатаемые doc-commit остаются прежними. Инструкции ролей менять не требуется; это подтверждают модульные проверки диспетчера/границ и штатная планка. Откат правок шага — revert штатного checkpoint; новый формат промежуточного плана предназначен для продолжения этой версией команды.

### Проверки возврата
31 passed, 1.57 с: python3 -m pytest tests/test_measure.py tests/test_measure_executor.py tests/test_measure_plug.py tests/test_01m5m0kqpv0fj9nsmdcq3xb76w_help_registry.py -p no:cacheprovider -p timeout -o timeout=120.
Первый plank-run: 16 passed, 1 failed (43.43 с); обнаружен каталог jobs без parameters после отказа занятого замка. Исправлен порядок первого создания каталога. Повтор test_ac7_busy_lock_is_not_released: 1 passed, 21.19 с. Итоговый повтор всей планки записан ниже.

Безопасный одноразовый опыт ниже выполнен через PYTHONPATH=. python3 /tmp/measure-answer10-probe.py, exit 0. Это свидетельство по прямому мандату ANSWER-10, не добавление/правка закреплённых тестов или планки. Исходник сохранён здесь для воспроизводимости; постоянных тестовых функций не добавлено. В опыте очереди run_job полностью подменён, reset_copy и публичные Git-входы запрещены; реальный сброс не выполнялся. Состояние — TemporaryDirectory. Проверены: обрыв до сохранения retry, новый экземпляр, только retry/rest, готовый повтор без ресурсов; две снятые попытки и завершённый повтор, ошибка сбора; кандидат только пойманной мутации; отдельная группа и причина; обрывы после pending, parameters, публикации и отказ на подмену. Первые попытки сценария исправляли только данные дублёров (обязательные поля карты и закрываемый итератор окон); они не выдаются за результат реализации.

Генерация scripts/codebase_map.py выполнена; git diff --check чист. Полный набор tests/ не запускался. Новый живой AC-8 по ANSWER-10 остаётся сессии Оператора на приёмке.

### Воспроизводимый безопасный опыт ANSWER-10
```python
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch
from contextlib import ExitStack
from orchestrator import measure as m
A,B='tests/test_a.py::a','tests/test_a.py::b'
def rows(t,done=True,out='passed'):
 return [dict(kind='start',id=t),dict(kind='stage',id=t,stage='call',outcome=out,duration=2)]+([dict(kind='stage',id=t,stage='teardown',outcome='passed',duration=1)] if done else [])
def forbidden(*a,**k): raise AssertionError('real Git/reset forbidden')
class Window:
 taken_at=0; deadline=10000
 def clock(self): return 0
 def close(self): pass
def measurement(out):
 args=SimpleNamespace(test_file='tests/test_a.py',wait_lock=0,procs=1,seeds=['s1','s2','s3'],sample_seed=1,no_declared=True)
 obj=m._Measurement(args,Path('/unused'),'rev',['tests/test_a.py'],out,{},[])
 obj.mapping=dict(general_order_files=[],tests={A:dict(cost=3,functions=[],python_processes=0,processes=0,outcome=m.PASSED)},outside_tests={},outside_files={})
 return obj
with TemporaryDirectory() as temp, ExitStack() as stack:
 root=Path(temp); calls=[]; copies=[]; windows=[]
 def window_iter(*a):
  while True:
   windows.append(1); yield Window()
 stack.enter_context(patch.object(m,'lock_windows',window_iter))
 stack.enter_context(patch.object(m,'make_copies',lambda *a:copies.append(1) or [root/'copy']))
 for name in ('read','read_env','in_repo','git'): stack.enter_context(patch.object(m.gitcmd,name,forbidden))
 stack.enter_context(patch.object(m,'reset_copy',forbidden))
 def run(copy,rev,job,window):
  assert copy==root/'copy'; calls.append(job.key)
  if len(calls)==2: raise m.Interrupted(15)
  records=rows(A,False) if len(calls)==1 else sum((rows(t) for t in job.ids),[])
  return dict(m.job_status(job.ids,records,len(calls)==1),records=records)
 stack.enter_context(patch.object(m,'run_job',run))
 request=([A,B],1,m.SCOPE_FILE,'s1',1,{A:3,B:3},None,False)
 first=measurement(root/'out')
 try: first.execute_batch([request])
 except m.Interrupted: pass
 else: raise AssertionError('no interruption')
 assert len(list(first.state.glob('*.status.json')))==1
 measurement(root/'out').execute_batch([request])
 assert len(calls)==4 and '~retry' in calls[2] and '~rest' in calls[3]
 before=(len(calls),len(copies),len(windows)); measurement(root/'out').execute_batch([request])
 assert before==(len(calls),len(copies),len(windows))
 print('P0: only retry/rest on fresh instance; complete repeat zero resources')
r=rows(A,False)+rows(A,False)
assert m.mutation_outcomes([A],dict(status=m.JOB_DONE,records=r,tests={A:m.TIMEOUT}),[])=={A:m.TIMEOUT}
assert m._measure_map_rows(r)=={}
r=rows(A,False,'failed')+rows(A)
assert m.mutation_outcomes([A],dict(status=m.JOB_DONE,records=r,tests={A:m.PASSED}),[])=={A:m.PASSED}
assert m._measure_map_rows(r)[A]['cost']==3
assert m.mutation_outcomes([A],dict(status=m.JOB_COLLECT_ERROR,records=[dict(kind='collect-error',path='tests/test_a.py')],tests={A:m.NOT_RUN}),['tests/test_a.py'])=={A:m.FAILED}
print('P1: timeout retained; incomplete map excluded; completed retry cost=3; collect-error failed')
with TemporaryDirectory() as temp,patch.object(m,'lock_windows',lambda *a:(x for x in ())):
 obj=measurement(Path(temp)); O1,O2='tests/test_o.py::caught','tests/test_o.py::missing'
 plan=dict(seeds=obj.args.seeds,tests={A:dict(cost=3,functions=[])},mutations={n:dict(tests=[A],kind='mechanical',functions=[],patch='',overlay={}) for n in (1,2)},others={1:[O1],2:[O2]},functions=[],skipped=[])
 def batch(requests):
  for ids,num,scope,seed,run,*_ in requests: obj.records.extend(dict(mutation=num,scope=scope,seed=seed,run=run,id=t,outcome=m.PASSED) for t in ids)
  return [{} for _ in requests]
 def mutations(plan,numbers,scope,seeds,fit=None):
  for n in numbers:
   for seed in seeds:
    for run in (1,2): obj.records.append(dict(mutation=n,scope=scope,seed=seed,run=run,id=A if scope==m.SCOPE_FILE else O2,outcome=m.FAILED if n==1 else m.PASSED))
 obj.execute_batch=batch; obj.mutations=mutations
 _,report=obj.full(plan)
 assert report['not_caught_by_file']==[2] and report['unfit_others']==[]
 assert plan['others']=={1:[O1],2:[O2]}
 report['not_executed']=[2]; obj.details=[dict(mutation=2,scope=m.SCOPE_FILE,seed='s1',run=1,status=m.JOB_STOPPED,group='group-2')]
 text=m._measure_report(obj,plan,report)
 assert '| group-2 | остановлено по пределу времени |' in text
 assert '| 2 |  | mechanical | остановлено по пределу времени |' in text
 print('P1/report: correct others projection; plan unchanged; explicit group and reason')
for boundary in ('pending','parameters','published'):
 with TemporaryDirectory() as temp,ExitStack() as stack:
  root=Path(temp); out=root/'out'; out.mkdir()
  stack.enter_context(patch.object(m,'lock_windows',lambda *a:(x for x in ())))
  stack.enter_context(patch.object(m.runner,'in_role_environment',lambda:False))
  stack.enter_context(patch.object(m.workspace,'repo',lambda *a:root))
  stack.enter_context(patch.object(m,'_measure_read',lambda clone,*a,**k:'tests/test_a.py\n' if a[0]=='ls-tree' else 'rev\n'))
  stack.enter_context(patch.object(m,'_measure_declared',lambda *a:[]))
  obj=measurement(out)
  obj.parameters=dict(revision='rev',test_file=obj.args.test_file,seeds=obj.args.seeds,sample_seed=1,per_function=4,declared={},no_declared=True,map_only=False)
  m._measure_write(out/'map.json',dict(obj.mapping,revision='rev',seed='s1'))
  obj.parameters['map_sha256']=m._measure_digest(out/'map.json');obj.save_parameters()
  obj.execute_batch=lambda requests:[{} for _ in requests]
  plan=dict(tests={A:dict(cost=3,functions=[])},mutations={},others={},seeds=obj.args.seeds); obj.build_plan=lambda *a:plan
  write=m._measure_write; replace=Path.replace
  def interrupted_write(path,value):
   write(path,value)
   if (boundary=='pending' and Path(path).name=='plan.pending.json') or (boundary=='parameters' and Path(path).name=='parameters.json'): raise m.Interrupted(15)
  def interrupted_replace(path,target):
   value=replace(path,target)
   if boundary=='published' and Path(target).name=='plan.json': raise m.Interrupted(15)
   return value
  with patch.object(m,'_measure_write',interrupted_write),patch.object(Path,'replace',interrupted_replace):
   try: obj.full(None)
   except m.Interrupted: pass
   else: raise AssertionError('no interruption')
  seen=[]
  class Reached(Exception): pass
  def full(self,recovered): seen.append(recovered); raise Reached
  stack.enter_context(patch.object(m._Measurement,'full',full))
  argv=['tests/test_a.py','--no-declared','--rev','rev','--sample-seed','1','--per-function','4','--out',str(out)]
  try: m.cmd_measure(argv)
  except Reached: pass
  assert len(seen)==1 and (seen[0] is None)==(boundary=='pending')
  (out/'plan.json').write_text('{}')
  assert m.cmd_measure(argv)==m.EXIT_REFUSAL and len(seen)==1
  print('atomic:',boundary,'resumes; altered/unconfirmed plan refused')

```

Наблюдение окружения: `cat` снова отсутствует в PATH (exit 127); доступен `/bin/cat`. Предложение: явно назвать абсолютный путь в описании окружения роли.

### Итог сдачи ANSWER-10
Штатный итоговый plank-run: **17 passed, 42.26 с**, код 0 (сводка раннера 41.76 с). PLAN ready. Guard: ок. SHA-256 сдаваемого orchestrator/measure.py: `8da504e530989e9a5600ec32f9d5c519c8742bbfed913f5a59b7e4c05aec961d`.

## Возврат ANSWER-11: план
1. Восстановить начальную запись параметров при сигнале; jobs создавать только после параметров, чужой непустой каталог отклонять.
2. Публиковать карту через подтверждённый суммой pending-файл и проверять его до замка при продолжении.
3. Учитывать все известные id общего повтора и причины по каждому файлу.
4. Строить declared sites по исходным хункам с проверкой исходника и результата.
Проверки — безопасные опыты в PLAN по мандату ANSWER-11, прежний опыт ANSWER-10, модульные тесты и plank-run. Закреплённые тесты не меняются.

## Выполнение ANSWER-11
Исходный HEAD — 858cd90e34942460c8e2851d9e179c90004e927e. Изменён только командный слой measure.py и регенерирована карта. Блок прежних правил/исполнителя до mutation_outcomes побайтно совпадает с HEAD. Тесты, SPEC, гейты и лимиты не менялись. Дополнительные постоянные проверки не добавлялись: наблюдения ниже выполняются по прямому мандату ANSWER-11.

1. save_parameters создаёт jobs после публикации параметров; при прерывании первой записи удаляет свой временный файл. Остаётся пустой, пригодный для повтора out. Чужой непустой out по-прежнему отклоняется до ресурсов.
2. Карта пишется в map.pending.json, её сумма сохраняется в parameters.json, затем файл публикуется. Подтверждённый pending проверяется и возобновляется; неподтверждённый пересобирается из сохранённых итогов. Опубликованная карта без суммы отклоняется. Внешняя --map сохраняет прежнюю проверку суммы.
3. Результат общего повтора учитывается независимо от наличия завершённых тестов. Известные id объединены из tests и записей обеих попыток; причины вычисляются по ошибке сбора конкретного файла, пределу или отсутствию записей. Признак общего порядка сохраняется и для начатого теста; без teardown тест в карту не входит.
4. Declared sites вычисляются по исходным хункам: проверяются диапазоны, контекст/удаляемые строки и полное совпадение восстановленного текста с результатом git apply. Повторяющиеся строки больше не сдвигают место. Байты патча, имя, функции и модульные изменения сохранены.

CLI и маршрут роли не меняются: мера доступна Оператору, роль получает отказ; новые правила реализуют прежние требования 3, 5, 7. Инструкции ролей менять не требуется; согласованность подтверждают модульные проверки и планка. Откат — revert штатного checkpoint. AC-8 остаётся сессии Оператора на исправленной версии.

### Проверки ANSWER-11
- 31 passed, 1.43 с: четыре прежних модульных файла, timeout=120; повтор после уточнения объединения id — результат ниже.
- Штатная планка: 17 passed, 41.04 с, код 0. После уточнения объединения id адресно проверяется AC-6. Ошибочно названный node test_ac6_map_outside_and_partial_resume отсутствует: код 4, тестов не исполнял; исправлен адрес на существующий test_ac6_incomplete_map_and_interrupted_resume.
- Безопасный опыт ANSWER-10 повторён из Python-блока этого PLAN: exit 0, все пять прежних исправлений сохранены.
- Опыт ANSWER-11 ниже: exit 0. Восемь обрывов до/после replace параметров, pending-карты, подтверждения суммы и публикации; повтор; отказ на подмену seed; чужой непустой out; четыре исхода общего сбора; удаление/замена/вставка первой одинаковой строки; несколько файлов/функций, уровень модуля, отсутствие завершающего newline. Отдельный опыт с настоящими _save/_saved подтвердил повтор без нового run_job после обрыва и сохранённую сумму при LockBusy следующего этапа. Все ресурсы заменены безопасными дублёрами, настоящий reset запрещён.
- scripts/codebase_map.py выполнен; git diff --check чист. SHA-256 measure.py: 24face4ea9de324b7168636075a78cd8a38ac1ca94105470f2f8c25c7893d944.

### Воспроизводимый безопасный опыт ANSWER-11
Команда: PYTHONPATH=. python3 /tmp/measure-answer11-probe.py. Временный сценарий целиком сохранён здесь, постоянный набор не расширялся. Первая попытка запуска сценария использовала отсутствующий cat (уже известное наблюдение выше); затем /bin/cat. В дублёре окон tuple_iterator заменён закрываемым генератором согласно интерфейсу исполнителя. Эти неудачные попытки не считаются проверкой реализации.
```python
from pathlib import Path
from tempfile import TemporaryDirectory
from contextlib import ExitStack
from unittest.mock import patch
from types import SimpleNamespace
from orchestrator import measure as m
A='tests/test_a.py';B='tests/test_b.py';T=B+'::b';U=B+'::c'
def forbidden(*a,**k): raise AssertionError('real resources forbidden')
def rows(t): return [dict(kind='start',id=t),dict(kind='stage',id=t,stage='teardown',outcome='passed',duration=1)]
class Reached(Exception): pass
for target,occurrence in [('parameters.json',1),('map.pending.json',1),('parameters.json',2),('map.json',1)]:
 for when in ('before','after'):
  with TemporaryDirectory() as tmp,ExitStack() as st:
   root=Path(tmp);out=root/'out';seen=[]
   for obj,name,value in [(m.runner,'in_role_environment',lambda:False),(m.workspace,'repo',lambda *a:root),(m,'_measure_read',lambda clone,*a,**k:A+'\n' if a[0]=='ls-tree' else 'rev\n'),(m,'lock_windows',lambda *a:(x for x in ())),(m,'make_copies',forbidden),(m,'reset_copy',forbidden)]:st.enter_context(patch.object(obj,name,value))
   def collect(self):
    self.save_parameters()
    return dict(revision='rev',seed='s1',tests={},outside_tests={},outside_files={},general_order_files=[])
   def full(self,plan):seen.append(1);raise Reached
   st.enter_context(patch.object(m._Measurement,'collect_map',collect));st.enter_context(patch.object(m._Measurement,'full',full))
   argv=[A,'--no-declared','--rev','rev','--out',str(out)]
   replace=Path.replace;hits=[0]
   def stop(self,dest):
    hit=Path(dest).name==target
    if hit:hits[0]+=1
    trigger=hit and hits[0]==occurrence
    if trigger and when=='before':raise m.Interrupted(15)
    result=replace(self,dest)
    if trigger and when=='after':raise m.Interrupted(15)
    return result
   with patch.object(Path,'replace',stop):assert m.cmd_measure(argv)==143
   try:m.cmd_measure(argv)
   except Reached:pass
   else:raise AssertionError('repeat failed')
   assert len(seen)==1
   assert m._measure_json(out/'parameters.json')['map_sha256']==m._measure_digest(out/'map.json')
   data=m._measure_json(out/'map.json');data['seed']='changed';m._measure_write(out/'map.json',data)
   assert m.cmd_measure(argv)==2 and len(seen)==1
   print('boundary',target,occurrence,when,'OK')
with TemporaryDirectory() as tmp,ExitStack() as st:
 root=Path(tmp);out=root/'out';out.mkdir();(out/'foreign').write_text('keep')
 for obj,name,value in [(m.runner,'in_role_environment',lambda:False),(m.workspace,'repo',lambda *a:root),(m,'_measure_read',lambda clone,*a,**k:A+'\n' if a[0]=='ls-tree' else 'rev\n'),(m,'lock_windows',forbidden)]:st.enter_context(patch.object(obj,name,value))
 assert m.cmd_measure([A,'--no-declared','--rev','rev','--out',str(out)])==2
 assert (out/'foreign').read_text()=='keep'
 print('foreign out OK')
for status,records,reason in [(m.JOB_CUT,[dict(kind='start',id=T)],'предел времени'),(m.JOB_CUT,rows(U)+[dict(kind='start',id=T)],'предел времени'),(m.JOB_COLLECT_ERROR,[dict(kind='collect-error',path=B)],'ошибка сбора и при повторе'),(m.JOB_NO_RECORDS,[],'нет записей')]:
 with patch.object(m,'lock_windows',lambda *a:(x for x in ())):
  obj=m._Measurement(SimpleNamespace(test_file=B,wait_lock=0,seeds=['s1']),Path('/unused'),'rev',[A,B],Path('/unused'),{},[])
  def jobs(js):return {j.key:dict(status=status,records=records) if j.key=='map-repeat' else dict(status=m.JOB_COLLECT_ERROR,records=[dict(kind='collect-error',path=B)]) if j.paths==(B,) else dict(status=m.JOB_DONE,records=rows(A+'::a')) for j in js}
  obj.map_jobs=jobs;result=obj.collect_map();assert T not in result['tests']
  if any(r.get('id')==T for r in records):assert result['outside_tests'][T]==reason and B in result['general_order_files']
  if U not in result['tests']:assert result['outside_files'][B]==reason
  print('repeat',status,len(records),'OK')
source='def F():\n    observe()\n    observe()\n    return 1\n'
for change,new,count in [('-    observe()\n','',3),('-    observe()\n+    other()\n','    other()\n',4),('+    added()\n','    added()\n    observe()\n',5)]:
 body=('     observe()\n' if count==5 else '')+'     observe()\n     return 1\n'
 text=f'--- a/orchestrator/a.py\n+++ b/orchestrator/a.py\n@@ -1,4 +1,{count} @@\n def F():\n'+change+body
 replacement='def F():\n'+new+'    observe()\n    return 1\n'
 sites=m._measure_declared_sites('orchestrator/a.py',source,replacement,text)
 assert len(sites)==1 and sites[0]['line']==2 and sites[0]['def_offset']==1
 try:m._measure_declared_sites('orchestrator/a.py',source,replacement+'x',text)
 except ValueError:pass
 else:raise AssertionError('bad result accepted')
 print('hunk',count,'OK')
class Window:
 taken_at=0;deadline=10000
 def clock(self):return 0
 def close(self):pass
with TemporaryDirectory() as tmp,ExitStack() as st:
 root=Path(tmp);out=root/'out';executed=[];entered=[]
 def windows(*a):
  while True:yield Window()
 def run(copy,revision,job,window):
  executed.append(job.key)
  return dict(status=m.JOB_DONE,records=rows(A+'::a'))
 def full(self,plan):entered.append(1);raise m.LockBusy('busy')
 for obj,name,value in [(m.runner,'in_role_environment',lambda:False),(m.workspace,'repo',lambda *a:root),(m,'_measure_read',lambda clone,*a,**k:A+'\n' if a[0]=='ls-tree' else 'rev\n'),(m,'lock_windows',windows),(m,'make_copies',lambda *a:[root/'copy']),(m,'run_job',run),(m,'reset_copy',forbidden),(m._Measurement,'full',full)]:st.enter_context(patch.object(obj,name,value))
 argv=[A,'--no-declared','--rev','rev','--out',str(out)]
 write=m._measure_write
 def stop(path,value):
  write(path,value)
  if Path(path).name=='map.pending.json':raise m.Interrupted(15)
 with patch.object(m,'_measure_write',stop):assert m.cmd_measure(argv)==143
 assert len(executed)==1
 assert m.cmd_measure(argv)==3 and len(executed)==1
 assert m._measure_json(out/'parameters.json')['map_sha256']==m._measure_digest(out/'map.json')
 data=m._measure_json(out/'map.json');data['seed']='changed';m._measure_write(out/'map.json',data)
 assert m.cmd_measure(argv)==2 and len(entered)==1
 print('saved map jobs reused; busy full; altered map refused before resources OK')
import difflib
sources={'orchestrator/a.py':'VALUE = 1\ndef F():\n    return 1\ndef G():\n    return 2\n','scripts/b.py':'def H():\n    return 3'}
replacements={p:s.replace('1','9').replace('2','8').replace('3','7') for p,s in sources.items()}
patches=[]
for p,s in sources.items():
 old,no_old=m._lines(s);new,no_new=m._lines(replacements[p])
 text='\n'.join(difflib.unified_diff(old,new,fromfile='a/'+p,tofile='b/'+p,lineterm=''))+'\n'
 if no_old:
  text=text.replace('-    return 3\n','-    return 3\n\\ No newline at end of file\n').replace('+    return 7\n','+    return 7\n\\ No newline at end of file\n')
 patches.append(text)
combined=''.join(patches)
found=[site for p,s in sources.items() for site in m._measure_declared_sites(p,s,replacements[p],combined)]
assert {s['function'] for s in found}=={m.MODULE_LEVEL,'F','G','H'}
assert all(s['original'] and s['replacement'] for s in found)
print('multiple files/functions/module/no-final-newline OK')

```

Итоговый модульный повтор: 31 passed, 1.28 с.
Итоговый адресный AC-6: 1 passed, 2.85 с, код 0. PLAN ready; guard — ок. Полный набор проекта не запускался, коммит и merge не выполнялись.

## Возврат ANSWER-12: план
1. Проверять актуальное владение out при записи и после получения окна; сохранить предварительную сверку.
2. Возобновлять недостающие исходы прочих отдельными заданиями штатной очереди с сохранением готовой части и ограничением одной новой попытки на вызов.
3. Отклонять пересечение tests/outside_tests до замка.
Проверки: безопасные опыты по мандату ANSWER-12, модульные тесты, планка. Закреплённые проверки не меняются.

## Выполнение ANSWER-12
Исходный HEAD: 7bcb9c51ea820e8078f693061ae3e82f79e01b33. Изменён командный слой orchestrator/measure.py; docs/codebase-map.md регенерирован. Весь блок до EXIT_REFUSAL побайтно равен HEAD. Закреплённые тесты, SPEC, гейты, лимиты и исполнитель не менялись; дополнительных постоянных тестов нет. REVIEW approved не редактировался.

1. Каталог проверяется при создании объекта после предварительной сверки, перед записью параметров, публикацией pending и отчётов, после получения окон и перед получением копий. Снимок содержит идентичность каталога и суммы файлов команды; собственные записи обновляют снимок. Каталог jobs остаётся под управлением исполнителя. При появлении совпадающих параметров допустимо продолжение с проверкой сохранённых сумм. При смене каталога/файлов — отказ с сохранением чужих данных. Новый каталог не создаётся до окна. Ошибка сверки после выдачи окна закрывает его. Нового замка или механизма запуска нет.
2. Сохранённые неполные исходы прочих дополняются заданиями ~continue-N с теми же группой, зерном и наложением, только для недостающих id. Все исполнения идут через run_queue. Готовые исходы объединяются; исходные статусы не удаляются. За один вызов для части допускается одна новая попытка; сохранённые продолжения читаются без ресурсов. Чужой статус на ключе продолжения отклоняется. Учтённые timeout, collect-error и остановки группы не повторяются.
3. _measure_validate_map отклоняет пересечение tests/outside_tests с причиной и id. Корректные неполные карты и правило зерна сохранены.

С3.2: входы CLI, отказ роли, печать строк doc-commit, владельцы AC-8/9 сохранены. Изменён внутренний способ выполнения требований 3, 7, 8; инструкции ролей из миссии не требуют смены. Согласованность подтверждают прежние модульные проверки и планка. Откат — revert штатного checkpoint. Настоящую конкуренцию и SIGTERM AC-8 выполняет Оператор на итоговой версии; безопасная модель ниже этот опыт не заменяет.

### Проверки ANSWER-12
- Модульные файлы: tests/test_measure.py, tests/test_measure_executor.py, tests/test_measure_plug.py, tests/test_01m5m0kqpv0fj9nsmdcq3xb76w_help_registry.py; команда прежняя, timeout=120. Первый прогон 31 passed (1.27 с), итоговый после уточнений — 31 passed (1.33 с).
- Первый штатный plank-run: 17 passed, 40.19 с, код 0. Итоговый прогон после всех правок указан ниже.
- Безопасный опыт ниже: PYTHONPATH=. python3 /tmp/measure-answer12-probe.py, exit 0. Реальные reset, копии, git и процессы заданий не используются. Проверены пустые исходы NO_RECORDS/CUT без start, смешанное задание, пропущенный второй failed, три последовательных вызова, окончательные passed/failed/timeout, ошибка сбора, остановка группы. Подмена out до выдачи первого окна и в модели паузы не затирается; в паузе первое окно уже закрыто. Проверены совпадающий out, публикация вне окна и ранний отказ команды на пересечение карты.
- Две первоначальные ошибки дублёра исправлены: смешанный CUT закономерно запускает rest уже в штатной очереди; timeout в записи стадии задаётся failed с timeout=True. Они не выдаются за дефекты реализации.
- Опыты ANSWER-10 и ANSWER-11 повторены из блоков PLAN, оба exit 0. В опыте ANSWER-10 одна подготовительная запись `m._measure_write(out/'map.json', ...)` заменена на `obj.write_json(out/'map.json', ...)`: собственная запись теперь учитывается снимком. Остальные утверждения сохранены. ANSWER-11 выполнен без изменений.
- git diff --check чист. SHA-256 measure.py: d0b544e546715c02c4a9c6fe168992c1ff19f1bd313c153513aea96dcd4c4410. Полный набор не запускался; merge и публикация не выполнялись.

### Воспроизводимый безопасный опыт ANSWER-12
Опыт разрешён ANSWER-12 и сохранён целиком в артефакте; это не дополнительный файл планки или tests/.
```python
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch
from contextlib import ExitStack
from orchestrator import measure as m
A,B='tests/test_o.py::a','tests/test_o.py::b'
def rows(t,out='passed'):
 return [dict(kind='start',id=t),dict(kind='stage',id=t,stage='call',outcome=out,duration=1),dict(kind='stage',id=t,stage='teardown',outcome='passed',duration=0)]
def forbidden(*a,**k):raise AssertionError('real resources forbidden')
class Window:
 taken_at=0;deadline=10000
 def clock(self):return 0
 def close(self):pass
def windows(*a):
 while True:yield Window()
def obj(out):
 x=m._Measurement(SimpleNamespace(test_file='tests/test_a.py',wait_lock=0,procs=1,seeds=['s1']),Path('/unused'),'e'*40,['tests/test_o.py'],out,{'revision':'e'*40},[])
 x.mapping={'general_order_files':[]};return x
with TemporaryDirectory() as tmp, ExitStack() as st:
 root=Path(tmp)
 for target,name,value in [(m,'lock_windows',windows),(m,'make_copies',lambda *a:[root/'copy']),(m,'reset_copy',forbidden),(m.gitcmd,'read',forbidden),(m.gitcmd,'read_env',forbidden)]:st.enter_context(patch.object(target,name,value))
 for status in (m.JOB_NO_RECORDS,m.JOB_CUT):
  for mixed in (False,True):
   if status==m.JOB_CUT and mixed:continue
   out=root/(status+str(mixed));calls=[]
   def run(copy,rev,job,window):
    calls.append(tuple(job.ids))
    records=rows(A) if mixed and len(calls)==1 else [] if len(calls)==1 else sum((rows(t) for t in job.ids),[])
    return dict(status=status if len(calls)==1 else m.JOB_DONE,records=records,tests=m.job_status(job.ids,records,len(calls)==1 and status==m.JOB_CUT)['tests'])
   with patch.object(m,'run_job',run):
    request=([A,B],1,m.SCOPE_OTHERS,'s1',1,{A:1,B:1})
    first=obj(out);first.execute(*request)
    assert len(calls)==1
    second=obj(out);second.execute(*request)
    assert {r['id'] for r in second.records}=={A,B}
    assert calls==[(A,B),(B,) if mixed else (A,B)]
    third=obj(out);third.execute(*request)
    assert len(calls)==2 and third.records==second.records
    assert third.window_count==0
   print('resume',status,mixed,'OK')
 for outcome in (m.PASSED,m.TIMEOUT,m.FAILED):
  out=root/outcome;calls=[]
  def run(copy,rev,job,window):
   calls.append(1);records=rows(A,m.FAILED if outcome==m.TIMEOUT else outcome)
   if outcome==m.TIMEOUT:records[1]['timeout']=True
   return dict(status=m.JOB_DONE,records=records,tests={A:outcome})
  with patch.object(m,'run_job',run):
   for _ in range(3):obj(out).execute([A],2,m.SCOPE_OTHERS,'s1',2,{A:1})
   assert len(calls)==1
 print('final outcomes unchanged OK')
 for moment in ('before-window','pause','publish'):
  out=root/moment;x=obj(out)
  if moment!='before-window':x.save_parameters()
  original={'revision':'b'*40};out.mkdir(exist_ok=True);m._measure_write(out/'parameters.json',original)
  try:x.save_parameters() if moment!='publish' else x.write_text(out/'passport.md','wrong')
  except ValueError:pass
  else:raise AssertionError('foreign state accepted')
  assert m._measure_json(out/'parameters.json')==original and not (out/'passport.md').exists()
 print('foreign parameters at all three boundaries preserved OK')
 out=root/'matching';x=obj(out);out.mkdir();m._measure_write(out/'parameters.json',x.parameters);x.save_parameters();obj(out).save_parameters()
 print('matching out and unchanged repeat OK')
 mapping=dict(revision='rev',seed='any',tests={A:dict(cost=1,functions=[],processes=0,python_processes=0,outcome=m.PASSED)},outside_tests={B:'нет записей'},outside_files={},general_order_files=[])
 m._measure_validate_map(mapping,'rev');mapping['outside_tests'][A]='нет записей'
 try:m._measure_validate_map(mapping,'rev')
 except ValueError as e:assert 'пересечение' in str(e)
 else:raise AssertionError('overlap accepted')
 print('map overlap refused; incomplete map and seed preserved OK')
with TemporaryDirectory() as tmp,ExitStack() as st:
 root=Path(tmp);out=root/'out';closed=[]
 class CheckedWindow(Window):
  def close(self):closed.append(1)
 def inject(*a):
  assert not out.exists()
  out.mkdir();m._measure_write(out/'parameters.json',{'revision':'b'*40})
  yield CheckedWindow()
 for target,name,value in [(m,'lock_windows',inject),(m,'make_copies',forbidden),(m,'run_job',forbidden),(m,'reset_copy',forbidden)]:st.enter_context(patch.object(target,name,value))
 x=obj(out)
 try:x.execute([A],1,m.SCOPE_OTHERS,'s1',1,{A:1})
 except ValueError:pass
 else:raise AssertionError('window replacement accepted')
 assert closed==[1] and m._measure_json(out/'parameters.json')=={'revision':'b'*40}
 print('replacement before first yield refused, acquired window closed OK')
with TemporaryDirectory() as tmp,ExitStack() as st:
 root=Path(tmp);calls=[]
 for target,name,value in [(m,'lock_windows',windows),(m,'make_copies',lambda *a:[root/'copy']),(m,'reset_copy',forbidden)]:st.enter_context(patch.object(target,name,value))
 def run(copy,rev,job,window):
  calls.append(job.key)
  empty='-2-' in job.key and '~continue' not in job.key
  records=[] if empty else rows(A,m.FAILED)
  return dict(status=m.JOB_NO_RECORDS if empty else m.JOB_DONE,records=records,tests=m.job_status(job.ids,records,False)['tests'])
 st.enter_context(patch.object(m,'run_job',run))
 for n in range(3):
  x=obj(root/'out')
  x.execute([A],1,m.SCOPE_OTHERS,'s1',1,{A:1})
  x.execute([A],1,m.SCOPE_OTHERS,'s1',2,{A:1})
  assert len(calls)==(2 if n==0 else 3)
  if n:assert [r['outcome'] for r in x.records]==[m.FAILED,m.FAILED]
 print('missing second failed confirmation resumes; third call no work OK')
with TemporaryDirectory() as tmp,ExitStack() as st:
 root=Path(tmp);path=root/'map.json';out=root/'out';seen=[]
 m._measure_write(path,mapping)
 for target,name,value in [(m.runner,'in_role_environment',lambda:False),(m.workspace,'repo',lambda *a:root),(m,'_measure_read',lambda clone,*a,**k:'tests/test_o.py\n' if a[0]=='ls-tree' else 'rev\n'),(m,'lock_windows',forbidden)]:st.enter_context(patch.object(target,name,value))
 assert m.cmd_measure(['tests/test_o.py','--no-declared','--rev','rev','--map',str(path),'--out',str(out)])==2
 assert not out.exists()
 print('contradictory external map: command exit 2 before lock/out OK')
with TemporaryDirectory() as tmp,ExitStack() as st:
 root=Path(tmp);out=root/'out';calls=[];closed=[]
 class PauseWindow(Window):
  now=0
  def clock(self):return self.now
  def close(self):closed.append(1)
 def paused(*a):
  yield PauseWindow()
  assert closed==[1]
  m._measure_write(out/'parameters.json',{'revision':'b'*40})
  yield PauseWindow()
 def run(copy,rev,job,window):
  calls.append(job.key);window.now=10000
  return dict(status=m.JOB_DONE,records=rows(A),tests={A:m.PASSED})
 for target,name,value in [(m,'lock_windows',paused),(m,'make_copies',lambda *a:[root/'copy']),(m,'run_job',run),(m,'reset_copy',forbidden)]:st.enter_context(patch.object(target,name,value))
 x=obj(out)
 try:x.map_jobs([m.Job(key=str(n),paths=('tests/test_o.py',),limit=300) for n in (1,2)])
 except ValueError:pass
 else:raise AssertionError('pause replacement accepted')
 assert calls==['1'] and closed==[1,1]
 assert m._measure_json(out/'parameters.json')=={'revision':'b'*40}
 print('pause after closed window: replacement refused, no second job OK')
with TemporaryDirectory() as tmp,ExitStack() as st:
 root=Path(tmp);calls=[]
 for target,name,value in [(m,'lock_windows',windows),(m,'make_copies',lambda *a:[root/'copy']),(m,'reset_copy',forbidden)]:st.enter_context(patch.object(target,name,value))
 def run(copy,rev,job,window):
  calls.append(job.key)
  records=[dict(kind='collect-error',path='tests/test_o.py')]
  return dict(status=m.JOB_COLLECT_ERROR,records=records,tests={A:m.NOT_RUN})
 st.enter_context(patch.object(m,'run_job',run))
 for _ in range(3):
  x=obj(root/'out');x.execute([A],1,m.SCOPE_OTHERS,'s1',1,{A:1})
  assert x.records[0]['outcome']==m.FAILED
 assert len(calls)==1
 print('accounted collection error never rerun OK')
with TemporaryDirectory() as tmp,ExitStack() as st:
 root=Path(tmp);calls=[];C='tests/test_o.py::c'
 for target,name,value in [(m,'lock_windows',windows),(m,'make_copies',lambda *a:[root/'copy']),(m,'reset_copy',forbidden),(m.suite_hold,'limit_bound',lambda:600)]:st.enter_context(patch.object(target,name,value))
 def run(copy,rev,job,window):
  calls.append(job.key);records=[]
  for tid in job.ids:
   r=rows(tid,m.FAILED);r[1]['timeout']=True;records+=r
  return dict(status=m.JOB_DONE,records=records,tests={t:m.TIMEOUT for t in job.ids})
 st.enter_context(patch.object(m,'run_job',run))
 for _ in range(3):
  x=obj(root/'out');x.execute([A,B,C],1,m.SCOPE_OTHERS,'s1',1,{t:300 for t in (A,B,C)})
  assert any(d['status']==m.JOB_STOPPED for d in x.details)
 assert len(calls)==2
 print('group stop retained through three invocations OK')

```

Итоговый plank-run ANSWER-12: **17 passed, 40.99 с**, код 0 (сводка раннера 40.15 с). PLAN ready.

## Возврат R5-F1: план
1. Сохранять в details результаты каждого продолжения с его ключом и группой, включая чтение сохранённого состояния.
2. Проверить три вызова безопасным опытом: пустой исход, остановка продолжения по группе, повтор без исполнения; сверить таблицу групп и причины Markdown/JSON.
3. Прогнать модульные проверки и штатную планку, регенерировать карту и проверить guard. Закреплённые тесты не меняются; опыт выполняется в рамках ANSWER-12.

## Выполнение R5-F1
Исходный HEAD `fdd0360935e6961f19eac2725f79adae84628d00`. В execute_batch после получения агрегата run_queue для каждого продолжения сохраняются mutation, scope, seed, run, group, key, status и tests. Это общий путь нового и сохранённого результата: Markdown-таблица остановленных групп, причины неисполнения и JSON details получают фактические сведения. Исходная запись остаётся историей первой попытки.

Изменены четыре строки командного слоя measure.py и метка генерируемой карты. Прежние правила, исполнитель, закреплённые тесты, лимиты и гейты не изменены. Новых тестовых функций нет: безопасный опыт по мандату ANSWER-12 сохранён ниже. CLI, отказ роли и печать doc-commit сохранены; инструкции conventions-core/coding-standards из миссии не требуют смены. Модульные проверки подтверждают прежние входы и маршрут роли. AC-8 остаётся Оператору на итоговой версии; откат — revert штатного checkpoint.

Проверки:
- Четыре модульных файла прежней команды с timeout=120: 31 passed, 1.26 с.
- Безопасный опыт R5-F1: exit 0. Настоящие run_queue/job_status/сохранение, дублёры окон, копий и run_job; Git/reset запрещены. Первый вызов пустой; второй даёт остановку продолжения; третий сохраняет исходы и details, не запускает заданий и не открывает окон. Проверены ключ и группа продолжения, таблица остановок, причина неисполнения и JSON отчёта.
- Первое ожидание опыта ошибочно исключало третий id из исходов mutation_outcomes: действующее правило JOB_STOPPED присваивает ему timeout, сохраняя NOT_RUN в tests очереди. Уточнено ожидание опыта; реализация исходов не менялась.
- Опыты ANSWER-10/11/12 повторены из PLAN, все exit 0; адаптация подготовительной записи ANSWER-10 ровно прежняя.
- scripts/codebase_map.py выполнен; git diff --check чист. Полный набор tests/ не запускался.

### Воспроизводимый безопасный опыт R5-F1
Команда: `PYTHONPATH=. python3 /tmp/measure-r5-probe.py`. Временный сценарий полностью приведён ниже; он не добавлен в tests/ или планку.
```python
from contextlib import ExitStack
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch
from orchestrator import measure as m

IDS = tuple('tests/test_o.py::' + name for name in 'abc')
def forbidden(*args, **kwargs):
    raise AssertionError('real resources forbidden')
class Window:
    taken_at = 0
    deadline = 10000
    def clock(self): return 0
    def close(self): pass
def windows(*args):
    while True: yield Window()
def rows(tid):
    return [dict(kind='start', id=tid),
            dict(kind='stage', id=tid, stage='call', outcome='failed', timeout=True, duration=1),
            dict(kind='stage', id=tid, stage='teardown', outcome='passed', duration=0)]

with TemporaryDirectory() as temp, ExitStack() as stack:
    root = Path(temp)
    calls = []
    resources = []
    def copies(*args):
        resources.append('copies')
        return [root / 'copy']
    def run(copy, revision, job, window):
        calls.append(job.key)
        records = [] if len(calls) == 1 else rows(IDS[0]) + rows(IDS[1])
        return dict(m.job_status(job.ids, records, len(calls) > 1), records=records)
    for target, name, value in [(m, 'lock_windows', windows), (m, 'make_copies', copies),
                                (m, 'run_job', run), (m, 'reset_copy', forbidden),
                                (m.gitcmd, 'read', forbidden), (m.gitcmd, 'read_env', forbidden)]:
        stack.enter_context(patch.object(target, name, value))
    previous = None
    for invocation in range(3):
        obj = m._Measurement(SimpleNamespace(test_file='tests/test_a.py', wait_lock=0,
                             procs=1, seeds=['s1'], sample_seed=1, no_declared=True),
                             Path('/unused'), 'e'*40, ['tests/test_o.py'], root/'out',
                             {'revision': 'e'*40}, [])
        obj.mapping = dict(general_order_files=[], outside_tests={}, outside_files={})
        obj.execute(IDS, 1, m.SCOPE_OTHERS, 's1', 1, dict.fromkeys(IDS, 1))
        if invocation == 0:
            assert obj.records == [] and len(calls) == 1
            continue
        assert len(calls) == 2
        assert {r['id']: r['outcome'] for r in obj.records} == dict.fromkeys(IDS, m.TIMEOUT)
        assert [d['status'] for d in obj.details] == [m.JOB_NO_RECORDS, m.JOB_STOPPED]
        detail = obj.details[-1]
        assert detail['key'].endswith('~continue-1')
        assert detail['group'] == obj.details[0]['group']
        assert detail['tests'][IDS[0]] == m.TIMEOUT
        assert detail['tests'][IDS[2]] == m.NOT_RUN
        plan = dict(tests={}, functions=[], skipped=[], mutations={1: dict(kind='mechanical', functions=[], tests=list(IDS))})
        result = dict(tests={}, not_executed_vs_others=[1], not_caught_by_anyone=[],
                      partial=[], timeout=[], not_executed=[1], unfit_others=[])
        report = m._measure_report(obj, plan, result)
        assert f"| {detail['group']} | {m.JOB_STOPPED} |" in report
        assert f"| 1 |  | mechanical | {m.JOB_STOPPED}; {m.JOB_NO_RECORDS} |" in report or f"| 1 |  | mechanical | {m.JOB_NO_RECORDS}; {m.JOB_STOPPED} |" in report
        import json
        serialized = report.split('## Причины исполнения и остановки групп\n', 1)[1].split('\n', 1)[0]
        assert json.loads(serialized) == obj.details
        if previous is not None:
            assert (obj.records, obj.details) == previous
            assert obj.window_count == 0 and len(resources) == 2
        previous = (obj.records, obj.details)
    print('R5-F1: continuation stop, report reasons/JSON, saved repeat without work OK')

```
SHA-256 measure.py: `a440ec705afaf73d1b68573701e62fb927d172c4f61e474a782b69a02bde2241`.

Итог R5-F1: штатный plank-run — **17 passed, 40.74 с**, код 0 (сводка раннера 39.97 с). PLAN ready; замечание R5-F1 размечено fixed для подтверждения ревьювером.

## Возврат ANSWER-13: план
1. Сохранять определения частей группы до исполнения; при расширении добавлять только новые id, сохраняя ключи и отпечатки прежних частей.
2. Передавать историю частей и продолжений совместно штатной run_queue: восстановление остановки и сброса последовательности остаётся у исполнителя.
3. Проверить расширение, прерывание, остановку и сохранённое чтение безопасными опытами; выполнить модульные проверки и plank-run.
Закреплённые тесты не меняются; малые опыты выполняются по мандату ANSWER-13.

## Выполнение ANSWER-13
Исходный HEAD e10b460affa054ddbc55cad0c5ed532e819e3e8b. Исправлен execute_batch командного слоя. Определения частей сохраняются атомарно в jobs/*.jobs.json до исполнения. Расширение перечня добавляет только новые id через прежний split_job, прежние ключи, наложения и границы частей сохраняются. После обрыва опубликованные определения восстанавливаются, готовые статусы не перезаписываются.

История исходных частей и продолжений передаётся целиком штатной run_queue. Команда не считает timeout самостоятельно: восстановление завершённости, исключение снятых отдельных повторов, сброс последовательности и STOPPED выполняет прежний исполнитель. На один вызов допускается одна новая попытка для недостающего id прочих; только сохранённые перед вызовом результаты дают право на продолжение. Детали всех частей передаются в отчёт и при чтении состояния.

Для прежнего формата без описи подхватываются совпавшие исходные задания и сохранённые продолжения. Если старый ключ уже имеет иной отпечаток, команда отказывает, сохраняя файлы: восстановить неизвестное определение по одному отпечатку невозможно. Новые каталоги сохраняют определения до первого исполнения, поэтому расширение и перемена деления не приводят к такому конфликту.

С3.2: CLI, роль Оператора, отказ процессу роли, порядок стадий, D9, пределы и правила исполнителя сохранены. Инструкции conventions-core/coding-standards из миссии не требуют изменения: исправлено продолжение ранее обещанного поведения. Узлы ТБ1а-2, закреплённые проверки, гейты и REVIEW не изменены. Откат — revert checkpoint этого шага. Живой AC-8 остаётся сессии при Операторе на итоговом SHA.

### Проверки ANSWER-13
31 модульный тест прошёл (1.27 с), команда прежняя с timeout=120. Четыре прежних опыта ANSWER-10/11/12/R5-F1 прошли, exit 0; адаптация ANSWER-10 — прежняя запись через obj.write_json. Дополнительные тесты в tests/ и планке не создавались: малый опыт разрешён ANSWER-13 и сохранён ниже.

Опыт проверил расширение failed и fit при ценах 1 и 300, сохранность байтов прежних статусов, обрыв нового второго прогона и продолжение, затем повтор без заданий и окон. Четыре NO_RECORDS → ровно два завершённых timeout, остальные STOPPED; уже остановленная группа не запускает прежний пропуск. Проверены сброс серии через passed и отсутствие вклада снятых отдельных повторов в остановку. Отчёт содержит STOPPED; повтор сохраняет records/details. Git и reset запрещены, run_job/окна/копии подменены; очередь, деление, сохранение и правила исходов настоящие.

### Воспроизводимый безопасный опыт ANSWER-13
Команда: `PYTHONPATH=. python3 /tmp/measure-answer13-probe.py`, exit 0. Код временного опыта:
```python
from contextlib import ExitStack
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch
from orchestrator import measure as m
IDS = tuple('tests/test_o.py::'+x for x in 'abcd')
def forbidden(*a, **k): raise AssertionError('real Git/reset forbidden')
class Window:
    taken_at=0; deadline=10000
    def clock(self): return 0
    def close(self): pass
def windows(*a):
    while True: yield Window()
def rows(t, value):
    return [dict(kind='start',id=t),dict(kind='stage',id=t,stage='call',outcome='failed' if value==m.TIMEOUT else value,timeout=value==m.TIMEOUT,duration=1),dict(kind='stage',id=t,stage='teardown',outcome='passed',duration=0)]
def obj(out):
    x=m._Measurement(SimpleNamespace(test_file='tests/test_a.py',wait_lock=0,procs=1,seeds=['s1'],sample_seed=1,no_declared=True),Path('/unused'),'e'*40,['tests/test_o.py'],out,{'revision':'e'*40},[])
    x.mapping=dict(general_order_files=[],tests={t:dict(cost=300 if out.name.endswith('split') else 1) for t in IDS},outside_tests={},outside_files={})
    return x
with TemporaryDirectory() as tmp, ExitStack() as st:
    root=Path(tmp)
    for target,name,value in [(m,'lock_windows',windows),(m,'make_copies',lambda *a:[root/'copy']),(m,'reset_copy',forbidden),(m.suite_hold,'limit_bound',lambda:600)]: st.enter_context(patch.object(target,name,value))
    for name in ('read','read_env','in_repo','git'): st.enter_context(patch.object(m.gitcmd,name,forbidden))
    # Расширение failed и fit, с обрывом перед исполнением новой части.
    for mode in ('failed','fit','failed_split','fit_split'):
        out=root/mode; calls=[]; phase=[0]; interrupted=[False]
        plan=dict(tests={},mutations={1:dict(tests=[],overlay={})},others={1:list(IDS[:2])})
        def run(copy,rev,job,window):
            calls.append((phase[0],job.group,job.ids))
            if phase[0]==1 and job.group.endswith('-2') and IDS[1] in job.ids and not interrupted[0]:
                interrupted[0]=True; raise m.Interrupted(15)
            selected=job.ids
            if mode.startswith('failed') and phase[0]==0 and job.group.endswith('-1'): selected=tuple(t for t in job.ids if t==IDS[0])
            records=sum((rows(t,m.FAILED) for t in selected),[])
            return dict(status=m.JOB_DONE,records=records,tests=m.job_status(job.ids,records,False)['tests'])
        with patch.object(m,'run_job',run):
            x=obj(out); x.mutations(plan,[1],m.SCOPE_OTHERS,['s1'],fit=set(IDS[:1] if mode.startswith('fit') else IDS[:2]))
            snapshots={p:p.read_bytes() for p in x.state.glob('*.status.json')}
            phase[0]=1
            try: obj(out).mutations(plan,[1],m.SCOPE_OTHERS,['s1'],fit=set(IDS[:2]))
            except m.Interrupted: pass
            else: raise AssertionError('missing interruption')
            phase[0]=2; x=obj(out); x.mutations(plan,[1],m.SCOPE_OTHERS,['s1'],fit=set(IDS[:2]))
            assert all(p.read_bytes()==data for p,data in snapshots.items())
            assert all(IDS[0] not in ids for phase,group,ids in calls if phase>0)
            assert {(r['id'],r['run'],r['outcome']) for r in x.records}=={(t,n,m.FAILED) for t in IDS[:2] for n in (1,2)}
            count=len(calls); y=obj(out); y.mutations(plan,[1],m.SCOPE_OTHERS,['s1'],fit=set(IDS[:2]))
            assert len(calls)==count and y.window_count==0 and y.records==x.records
        print(mode,'expansion/interruption/repeat OK')
    for variant in ('empty','already_stopped','reset','cut_retry'):
        out=root/variant; phase=[0]; calls=[]
        def run(copy,rev,job,window):
            calls.append((phase[0],job.ids))
            if phase[0]==0 and (variant in ('empty','reset') or job.ids==(IDS[0],)):
                return dict(status=m.JOB_NO_RECORDS,records=[],tests={t:m.NOT_RUN for t in job.ids})
            if variant=='cut_retry' and job.ids in ((IDS[1],),(IDS[2],)):
                records=[dict(kind='start',id=job.ids[0])]
                return dict(m.job_status(job.ids,records,True),records=records)
            value=m.PASSED if variant=='reset' and job.ids==(IDS[1],) else m.TIMEOUT
            records=sum((rows(t,value) for t in job.ids),[])
            return dict(m.job_status(job.ids,records,False),records=records)
        with patch.object(m,'run_job',run):
            def execute():
                x=obj(out); x.execute(IDS,1,m.SCOPE_OTHERS,'s1',1,dict.fromkeys(IDS,300)); return x
            execute(); phase[0]=1; x=execute()
            resumed=[ids for phase,ids in calls if phase==1]
            if variant=='empty': assert resumed==[(IDS[0],),(IDS[1],)]
            if variant=='already_stopped': assert resumed==[]
            if variant=='reset': assert resumed==[(t,) for t in IDS]
            if variant=='cut_retry': assert resumed==[(IDS[0],)]
            if variant in ('empty','already_stopped'):
                assert any(d['status']==m.JOB_STOPPED for d in x.details)
                plan=dict(tests={},functions=[],skipped=[],mutations={1:dict(kind='mechanical',functions=[],tests=list(IDS))})
                report=dict(tests={},not_executed_vs_others=[1],not_caught_by_anyone=[],partial=[],timeout=[],not_executed=[1],unfit_others=[])
                assert '| '+m.JOB_STOPPED+' |' in m._measure_report(x,plan,report)
            count=len(calls); y=execute()
            assert len(calls)==count and y.window_count==0 and y.records==x.records and y.details==x.details
        print(variant,'group history/repeat OK')

```

Итог ANSWER-13: штатный plank-run — **17 passed, 44.49 с**, код 0 (раннер 43.61 с). Карта регенерирована, git diff --check чист. ТБ1а-2 побайтно неизменён относительно HEAD. SHA-256 measure.py: `420a132b0f43e7a1c6291b1ccf5c517dcb8c6d0eb75ff72c384028c90a7070ce`. Полный набор не запускался; слияний и публикаций нет. PLAN ready.

## Возврат ANSWER-14 / R7-F1: план
1. Единая проверка существующего статуса для исходных частей, загруженной истории, старых продолжений и новых расширений/продолжений; проверка всех частей до публикации описи и передачи очереди.
2. Безопасные малые опыты по мандату ANSWER-14: чужие отпечатки, неизменность records/status/описи, восстановление без status и сохранённый повтор.
3. Прежние опыты, модульные тесты, штатный plank-run, карта и guard. Закреплённые проверки и исполнитель не меняются.

## Выполнение ANSWER-14 / R7-F1
Исходный HEAD 27baff1563dc9c46a67fe7468132a833d29d8eef. В execute_batch добавлена единая checked_saved: существующий status при отсутствии совместимого результата вызывает ValueError. Она применяется к исходным частям, подхватываемым старым продолжениям, загруженной истории, расширениям и новым продолжениям. Перед save_histories проверяется весь передаваемый пакет до первой записи описи. Отсутствующий status не блокирует восстановление оставшихся records.

С3.2: исправлен внутренний механизм сохранности состояния требования 7 и ANSWER-14. Входы CLI, отказ роли, порядок этапов, публикация через печатаемые doc-commit и ответственность за проверки сохранены. Инструкции conventions-core/coding-standards из миссии не требуют изменения. Блок правил и исполнителя до EXIT_REFUSAL побайтно совпадает с HEAD. Тесты, SPEC, гейты и лимиты не менялись. Откат — revert checkpoint шага. Живой AC-8 остаётся Оператору на итоговом SHA.

Проверки: 31 passed, 1.28 с, прежние четыре модульных файла с timeout=120. Пять прежних опытов PLAN (ANSWER-10/11/12, R5-F1, ANSWER-13) — exit 0; адаптация ANSWER-10 прежняя, подготовительная запись через obj.write_json. Новый безопасный опыт ниже — exit 0: восемь вариантов чужого статуса отклонены без исполнения и без изменения байтов всего jobs, включая опись; отсутствие status восстановлено, готовый повтор не исполняет заданий. Перехвачены run_job/копии/окна, Git/reset запрещены; очередь, деление и сохранение настоящие. Новых постоянных проверок не добавлено, опыт выполнен по прямому мандату ANSWER-14.

### Воспроизводимый безопасный опыт ANSWER-14
Команда: `PYTHONPATH=. python3 /tmp/measure-answer14-probe.py`.
```python
from contextlib import ExitStack
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch
import dataclasses
from orchestrator import measure as m
IDS = tuple('tests/test_o.py::'+x for x in 'abcd')
def forbidden(*a, **k): raise AssertionError('real Git/reset forbidden')
class Window:
    taken_at=0; deadline=10000
    def clock(self): return 0
    def close(self): pass
def windows(*a):
    while True: yield Window()
def rows(t):
    return [dict(kind='start',id=t),dict(kind='stage',id=t,stage='call',outcome='passed',duration=1),dict(kind='stage',id=t,stage='teardown',outcome='passed',duration=0)]
def obj(out):
    x=m._Measurement(SimpleNamespace(test_file='tests/test_a.py',wait_lock=0,procs=1,seeds=['s1']),Path('/unused'),'e'*40,['tests/test_o.py'],out,{'revision':'e'*40},[])
    x.mapping=dict(general_order_files=[])
    return x
with TemporaryDirectory() as tmp, ExitStack() as st:
    root=Path(tmp)
    for target,name,value in [(m,'lock_windows',windows),(m,'make_copies',lambda *a:[root/'copy']),(m,'reset_copy',forbidden),(m.suite_hold,'limit_bound',lambda:600)]: st.enter_context(patch.object(target,name,value))
    for name in ('read','read_env','in_repo','git'): st.enter_context(patch.object(m.gitcmd,name,forbidden))
    for mode in ('original','loaded','legacy','continuation','extension','extension_split','continuation_split','loaded_continuation','missing_status','ready'):
        out=root/mode; calls=[]; complete=[False]
        def run(copy,rev,job,window):
            calls.append(job)
            records=sum((rows(t) for t in job.ids),[]) if complete[0] else []
            return dict(m.job_status(job.ids,records,False),records=records)
        with patch.object(m,'run_job',run):
            x=obj(out)
            ids=IDS[:2] if mode=='continuation_split' else IDS[:1]
            costs=dict.fromkeys(IDS,1)
            x.execute(ids,1,m.SCOPE_OTHERS,'s1',1,costs)
            first=calls[0]; manifest=next(x.state.glob('*.jobs.json'))
            if mode in ('original','legacy'): manifest.unlink()
            if mode in ('original','loaded'): target=first
            elif mode.startswith('extension'):
                ids=IDS[:3] if mode.endswith('split') else IDS[:2]
                if mode.endswith('split'): costs=dict.fromkeys(IDS,300)
                target=m.split_job(dataclasses.replace(first,key=first.key+'~extend-1',ids=ids[1:],test_costs=costs),600)[-1]
            elif mode=='continuation_split':
                costs=dict.fromkeys(IDS,300)
                target=m.split_job(dataclasses.replace(first,key=first.key+'~continue-1',test_costs=costs),600)[-1]
            elif mode=='loaded_continuation':
                x=obj(out); x.execute(ids,1,m.SCOPE_OTHERS,'s1',1,costs)
                target=calls[-1]
            else: target=dataclasses.replace(first,key=first.key+'~continue-1')
            if mode in ('missing_status','ready'):
                complete[0]=True
                if mode=='missing_status':
                    (x.state/(first.key+'.status.json')).unlink()
                    assert (x.state/(first.key+'.records.jsonl')).exists()
                else:
                    m._save(x.state,x.revision,first,dict(status=m.JOB_DONE,records=rows(IDS[0])))
                count=len(calls)
                y=obj(out); y.execute(ids,1,m.SCOPE_OTHERS,'s1',1,costs)
                assert len(calls)==count+(mode=='missing_status')
                assert y.records[0]['outcome']==m.PASSED
                count=len(calls); obj(out).execute(ids,1,m.SCOPE_OTHERS,'s1',1,costs)
                assert len(calls)==count
            else:
                foreign=dataclasses.replace(target,ids=(IDS[3],))
                m._save(x.state,x.revision,foreign,dict(status=m.JOB_DONE,records=rows(IDS[3])))
                before={p.name:p.read_bytes() for p in x.state.iterdir()}
                count=len(calls)
                try: obj(out).execute(ids,1,m.SCOPE_OTHERS,'s1',1,costs)
                except ValueError as e: assert target.key in str(e)
                else: raise AssertionError('foreign status accepted: '+mode)
                assert len(calls)==count
                assert before=={p.name:p.read_bytes() for p in x.state.iterdir()}
            print(mode,'OK')
```

SHA-256 measure.py: `397a7f01a8c676ea84ee1a68690353480f42c1b1d6cb06472cf1274be5a44f70`. Карта регенерирована; git diff --check чист. Полный набор tests/ не запускался.

Итог ANSWER-14: штатный plank-run — **17 passed, 44.09 с**, код 0 (раннер 43.17 с). R7-F1 размечено fixed для подтверждения ревьювером. PLAN ready; merge и публикация не выполнялись.

## Возврат ANSWER-15: план
1. Проверять исходные и производные ключи после ожидания каждого окна, включая карту.
2. В командном слое сохранять завершённые исходы при восстановлении остановленной группы, включая производные задания.
3. Выполнить безопасные опыты с запретом Git/reset, прежние опыты, модульные проверки и планку; регенерировать карту. Тесты и исполнитель не меняются.

## Выполнение ANSWER-15
Исходный HEAD 75da7cf7a4739b009ec77f87950f1ebadad8b536; база сравнения задачи из REVIEW — 890d1cae087a2910ffb4c17349dd2c9a23915ad8. Изменён только командный слой measure.py и регенерирована карта. Блок до разделителя «команда» побайтно равен HEAD. Тесты, SPEC, узлы ТБ1а-2, гейты и лимиты не изменены; новых постоянных проверок нет. Малые опыты ниже разрешены ANSWER-15; дополнительная выписка закрепления для правки тестов не требуется.

1. checked_saved перенесена в метод команды и используется также картой. saved_attempts проверяет исходные и производные retry/rest по определениям штатной очереди. Весь пакет проверяется до описи, затем после ожидания каждого окна до параметров, копий и исполнения. Ошибка после получения окна закрывает его. Отсутствие статуса по-прежнему допускает восстановление; несовместимый существующий статус вызывает отказ с ключом без перезаписи чужих records/status. Нового замка нет.
2. Перед run_queue снимается набор сохранённых попыток. После очереди restore_finished восстанавливает окончательные исходы только у частей с синтетическим STOPPED из этого набора. Незавершённый исходный CUT не считается окончательным; сохранённый отдельный retry учитывается по прежнему договору исполнителя, в том числе окончательный timeout снятого retry. Производные rest/retry читаются в порядке исполнения. Очередь по-прежнему решает остановку и запускает задания; восстановление ничего не исполняет. Результат нового исполнения приоритетен. Детали и исходы для паспорта получают восстановленный результат.

С3.2: исправлены требования 6–7 без смены CLI, отказа роли и печати doc-commit. Инструкции conventions-core/coding-standards из миссии и владельцы AC-8/9 сохранены; модульные проверки подтверждают границы входа. Откат — revert checkpoint шага. Риск: командный читатель производных определений зависит от договора retry/rest исполнителя; при изменении этого договора нужна совместная сверка. Исполнитель сейчас побайтно сохранён.

### Проверки ANSWER-15
Шесть прежних опытов PLAN повторены на итоговой реализации, exit 0; адаптация ANSWER-10 прежняя. Новый опыт ниже: exit 0. Настоящие run_queue/split_job/_save/_saved, подменённые run_job до сброса, окна и копии; Git/reset запрещены. Четыре параллельных варианта: исходный/продолжение, прямой failed/производный retry. Барьер гарантирует старт трёх частей; третий окончательный результат приходит после двух сохранённых timeout. Повтор procs=1 и 3 сохраняет records/details и байты статусов, без заданий и окон. Подмены до выдачи окна проверены для исходной части, продолжения, карты и retry. Дополнительный блок действительно завершает первое окно и подменяет ключ перед вторым: карта, очередь и продолжение отказывают до второго задания, чужие байты сохраняются.

Первый прогон планки: 16 passed, 1 failed, 43.96 с (test_ac5_incomplete_results_and_report). Причина в новой реализации: восстановление читало и результаты текущего вызова, заменяя возвращённый итог управляемой очереди. Исправлено снимком попыток до вызова. Тесты не менялись. Первые ошибки нового дублёра: отсутствие обязательного tests; ожидание запуска retry уже остановленной группы. Исправлены данные и синхронизация опыта: retry начинает работу до двух timeout, заканчивает после них.

### Воспроизводимый безопасный опыт ANSWER-15
Команда: `PYTHONPATH=. python3 /tmp/measure-answer15-probe.py`. Исходник полностью сохранён ниже; это разовый опыт по мандату, не файл tests/ или планки.
```python
from contextlib import ExitStack
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch
from threading import Barrier, Event
import dataclasses
from orchestrator import measure as m
IDS=tuple('tests/test_o.py::'+x for x in 'abc')
def forbidden(*a,**k): raise AssertionError('real Git/reset forbidden')
class Window:
    taken_at=0; deadline=10000
    def clock(self): return 0
    def close(self): pass
def windows(*a):
    while True: yield Window()
def rows(t,value=m.PASSED):
    return [dict(kind='start',id=t),dict(kind='stage',id=t,stage='call',outcome=m.FAILED if value==m.TIMEOUT else value,timeout=value==m.TIMEOUT,duration=1),dict(kind='stage',id=t,stage='teardown',outcome=m.PASSED,duration=0)]
def obj(out,procs=3):
    x=m._Measurement(SimpleNamespace(test_file='tests/test_a.py',wait_lock=0,procs=procs,seeds=['s1'],sample_seed=1,no_declared=True),Path('/unused'),'e'*40,['tests/test_o.py'],out,{'revision':'e'*40},[])
    x.mapping=dict(general_order_files=[],tests={t:dict(cost=300) for t in IDS},outside_tests={},outside_files={})
    return x
with TemporaryDirectory() as tmp, ExitStack() as st:
    root=Path(tmp)
    for target,name,value in [(m,'lock_windows',windows),(m,'make_copies',lambda clone,rev,n:[root/str(i) for i in range(n)]),(m,'reset_copy',forbidden),(m.suite_hold,'limit_bound',lambda:600)]: st.enter_context(patch.object(target,name,value))
    for name in ('read','read_env','in_repo','git'): st.enter_context(patch.object(m.gitcmd,name,forbidden))
    for continuation in (False,True):
      for derived in (False,True):
        out=root/f'parallel-{continuation}-{derived}'; calls=[]; phase=[0 if continuation else 1]; barrier=Barrier(3); saved_two=Event(); retry_started=Event(); saved_count=[0]
        save=m._save
        def saving(state,rev,job,result):
            save(state,rev,job,result)
            if any(r.get('timeout') for r in result['records']):
                saved_count[0]+=1
                if saved_count[0]==2: saved_two.set()
        def run(copy,rev,job,window):
            calls.append(job)
            if phase[0]==0: return dict(status=m.JOB_NO_RECORDS,records=[],tests=dict.fromkeys(job.ids or (),m.NOT_RUN))
            if job.group.endswith('-1') and '~retry' not in job.key:
                barrier.wait(timeout=5)
                if IDS[2] in job.ids:
                    if derived: return dict(status=m.JOB_CUT,records=[dict(kind='start',id=IDS[2])],tests={IDS[2]:m.NOT_RUN})
                    assert saved_two.wait(5)
                if derived and IDS[2] not in job.ids: assert retry_started.wait(5)
                value=m.FAILED if IDS[2] in job.ids else m.TIMEOUT
            else:
                if '~retry' in job.key:
                    retry_started.set()
                    assert saved_two.wait(5)
                value=m.FAILED
            return dict(status=m.JOB_DONE,records=sum((rows(t,value) for t in job.ids),[]),tests=dict.fromkeys(job.ids,value))
        plan=dict(tests={},mutations={1:dict(tests=[],overlay={})},others={1:list(IDS)})
        def execute(procs):
            x=obj(out,procs);x.mutations(plan,[1],m.SCOPE_OTHERS,['s1'],fit=set(IDS));return x
        with patch.object(m,'run_job',run),patch.object(m,'_save',saving):
            if continuation: execute(3);phase[0]=1
            x=execute(3); count=len(calls)
            expected={(t,1,m.TIMEOUT if t!=IDS[2] else m.FAILED) for t in IDS}|{(IDS[2],2,m.FAILED)}
            assert {(r['id'],r['run'],r['outcome']) for r in x.records}==expected
            snapshots={p.name:p.read_bytes() for p in x.state.glob('*.status.json')}
            for procs in (1,3):
                y=execute(procs)
                assert y.records==x.records and y.details==x.details,(continuation,derived,y.details,x.details)
                assert len(calls)==count and y.window_count==0
                assert snapshots=={p.name:p.read_bytes() for p in x.state.glob('*.status.json')}
            print('parallel/repeat',continuation,derived,'OK')
    for kind in ('original','continuation','map','derived'):
      for window_number in (1,2):
        out=root/f'inject-{kind}-{window_number}';calls=[]; injected={}; count=[0]
        x=obj(out,1)
        def run(copy,rev,job,window):
            calls.append(job)
            return dict(status=m.JOB_NO_RECORDS,records=[],tests=dict.fromkeys(job.ids or (),m.NOT_RUN))
        with patch.object(m,'run_job',run):
            if kind=='map':
                jobs=[m.Job(key='map-0',paths=('tests/test_o.py',),select_paths=('tests/test_o.py',),record_map=True,limit=300)]
                x.map_jobs(jobs);target=jobs[0]
            else:
                x.execute(IDS[:1],1,m.SCOPE_OTHERS,'s1',1,{IDS[0]:1});target=calls[0]
                if kind=='continuation': target=dataclasses.replace(target,key=target.key+'~continue-1')
                if kind=='derived':
                    m._save(x.state,x.revision,target,dict(status=m.JOB_CUT,records=[dict(kind='start',id=IDS[0])]))
                    target=dataclasses.replace(target,key=target.key+'~retry',limit=min(m.stack.PER_TEST_TIMEOUT_SEC+m.JOB_LIMIT_PAD_SEC,m.max_job_limit(600)))
            status=x.state/(target.key+'.status.json')
            if kind in ('map','original'): status.unlink()
            def inject(*a):
                while True:
                    count[0]+=1
                    w=Window()
                    if count[0]<window_number: w.deadline=0
                    else:
                        foreign=dataclasses.replace(target,ids=(IDS[2],))
                        m._save(x.state,x.revision,foreign,dict(status=m.JOB_DONE,records=rows(IDS[2])))
                        injected.update({p.name:p.read_bytes() for p in x.state.glob(target.key+'.*')})
                    yield w
            # Для второго окна первое допускает законное начало отдельного задания карты.
            if window_number==2:
                # Проверка границы выдачи следующего окна без настоящего ожидания.
                def inject_later(*a):
                    yield Window()
                    foreign=dataclasses.replace(target,ids=(IDS[2],))
                    m._save(x.state,x.revision,foreign,dict(status=m.JOB_DONE,records=rows(IDS[2])))
                    injected.update({p.name:p.read_bytes() for p in x.state.glob(target.key+'.*')})
                    yield Window()
                # Запрос границы после уже выданного/закрытого окна моделируется итератором.
                gen=inject_later(); next(gen).close()
                source=lambda *a:gen
            else: source=inject
            before=len(calls)
            with patch.object(m,'lock_windows',source):
                y=obj(out,1)
                try:
                    y.map_jobs(jobs) if kind=='map' else y.execute(IDS[:1],1,m.SCOPE_OTHERS,'s1',1,{IDS[0]:1})
                except ValueError as e: assert target.key in str(e)
                else: raise AssertionError('foreign accepted '+kind)
            assert len(calls)==before and injected
            assert all((x.state/name).read_bytes()==data for name,data in injected.items())
            print('window injection',kind,window_number,'OK')
with TemporaryDirectory() as tmp, ExitStack() as st:
    root=Path(tmp)
    for target,name,value in [(m,'lock_windows',windows),(m,'make_copies',lambda *a:[root/'copy']),(m,'reset_copy',forbidden),(m.suite_hold,'limit_bound',lambda:600)]: st.enter_context(patch.object(target,name,value))
    for name in ('read','read_env','in_repo','git'): st.enter_context(patch.object(m.gitcmd,name,forbidden))
    for kind in ('map','queue','continuation'):
        out=root/kind;calls=[];phase=[0];closed=[];injected={}
        class ExpiringWindow(Window):
            now=0
            def clock(self): return self.now
            def close(self): closed.append(1)
        def run(copy,rev,job,window):
            calls.append(job)
            if phase[0]: window.now=10000
            ts=job.ids or (job.paths[0]+'::test',)
            rs=[] if kind=='continuation' and phase[0]==0 else sum((rows(t) for t in ts),[])
            return dict(m.job_status(job.ids,rs,False),records=rs)
        jobs=[m.Job(key='map-'+str(i),paths=(f'tests/test_{i}.py',),limit=300) for i in range(2)]
        def execute():
            x=obj(out,1)
            x.map_jobs(jobs) if kind=='map' else x.execute(IDS[:2],1,m.SCOPE_OTHERS,'s1',1,dict.fromkeys(IDS,300))
            return x
        with patch.object(m,'run_job',run):
            x=execute();target=calls[-1]
            if kind=='continuation': target=dataclasses.replace(target,key=calls[0].key.split('~part')[0]+'~continue-2~part2')
            else:
                for job in calls: (x.state/(job.key+'.status.json')).unlink()
            phase[0]=1;before=len(calls)
            def next_windows(*a):
                yield ExpiringWindow()
                assert closed==[1]
                m._save(x.state,x.revision,dataclasses.replace(target,ids=(IDS[2],)),dict(status=m.JOB_DONE,records=rows(IDS[2])))
                injected.update({p.name:p.read_bytes() for p in x.state.glob(target.key+'.*')})
                yield ExpiringWindow()
            with patch.object(m,'lock_windows',next_windows):
                try: execute()
                except ValueError as e: assert target.key in str(e)
                else: raise AssertionError('second window accepted')
            assert len(calls)==before+1 and closed==[1,1]
            assert all((x.state/name).read_bytes()==data for name,data in injected.items())
            print('actual second window',kind,'OK')

```

SHA-256 measure.py: `9054ff32c00a5518797a622afc9c77a39553b39278d1774e16c5c1e4d06fa919`.

Итог ANSWER-15: 31 passed, 1.32 с — прежние четыре модульных файла, timeout=120. Штатный plank-run: **17 passed, 44.03 с**, код 0 (раннер 43.12 с). Все семь безопасных опытов прошли. Карта регенерирована, git diff --check чист, guard — ок. PLAN ready. Полный набор не запускался, merge/публикация не выполнялись. Живой AC-8 выполняет сессия при Операторе на итоговом SHA.

## Возврат ANSWER-16: план
1. Сверять занятые производные ключи с полной цепочкой подтверждённых статусов; при отсутствии доказуемой связи отказывать до передачи очереди и после ожидания окна. Одни records не препятствуют восстановлению.
2. Проверить retry, rest, вложенные цепочки и подмену перед yield безопасными опытами с запрещёнными Git/reset и подменённым run_job; сохранить исходники и результаты здесь.
3. Повторить прежние опыты, модульные проверки и штатную планку, регенерировать карту и проверить guard. Тесты и исполнитель не меняются.

## Выполнение ANSWER-16
Исходный HEAD 07d671b8b6e13dedd32115c3ec89eacc02adf502, база задачи по REVIEW 890d1cae087a2910ffb4c17349dd2c9a23915ad8. В saved_attempts добавлена сверка всех существующих производных статусов с ключами, подтверждёнными обходом. Ключи retry/rest распознаются с повторными суффиксами и вложенностью, отдельно от ключей продолжений/расширений. Если нет подтверждённой цепочки предков, отказ называет ключ и причину до передачи очереди; тот же путь вызывается после ожидания каждого окна. Одни records не вызывают отказ. При достоверной цепочке существующий результат используется прежней очередью.

Отсутствие статуса предка не позволяет доказать связь даже по старым records: новый запуск может остановиться на другом id. Поэтому при занятом производном ключе такой случай отклоняется, а не восстанавливается из недостоверных записей. Это предусмотренный ANSWER-16 отказ; автоматического удаления чужих файлов нет.

С3.2: изменён внутренний способ защиты состояния требования 7. CLI, отказ роли, печать doc-commit и владельцы AC-8/9 сохранены. Инструкции conventions-core/coding-standards из миссии не требуют изменения; согласованность входов подтверждают модульные проверки. Прежние правила и исполнитель до EXIT_REFUSAL побайтно равны HEAD. SPEC, закреплённые тесты, гейты и лимиты не менялись; дополнительных постоянных проверок нет. Откат — revert штатного checkpoint шага. Риск зависимости от формата производных ключей прежний; живой AC-8 выполняет сессия Оператора на итоговой версии.

### Проверки ANSWER-16
- Прежние четыре модульных файла с timeout=120: 31 passed, 1.49 с.
- Семь прежних Python-блоков PLAN исполнены через python3 -c с timeout=60: все exit 0; адаптация ANSWER-10 прежняя, подготовительная запись через obj.write_json.
- Новый опыт ниже — exit 0: исходный CUT на b (seconds=181), готовый retry(b), удаление только статуса родителя; подготовленный повтор со срезом на a не исполняется, байты всего jobs сохранены. Проверены rest, вложенные ключи, подмена перед yield, код 2 обработчика, восстановление только с records, готовые доверенные цепочки без работы и отсутствие промежуточного статуса настоящей вложенной цепочки. Git/reset запрещены, run_job/копии/окна подменены; очередь, деление и сохранение настоящие. Первая версия опыта содержала неточное выражение assert с условным оператором; исправлено и весь опыт повторён.
- Карта регенерирована, git diff --check чист. Полный набор не запускался.

### Воспроизводимый безопасный опыт ANSWER-16
Команда: PYTHONPATH=. python3 /tmp/measure-answer16-probe.py. Исходник сохранён здесь по прямому мандату ANSWER-16; это разовый опыт, не изменение tests/ или планки.
```python
from contextlib import ExitStack
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch
import dataclasses
from orchestrator import measure as m
IDS=tuple('tests/test_o.py::'+x for x in 'abc')
def forbidden(*a,**k): raise AssertionError('real Git/reset forbidden')
class Window:
    taken_at=0; deadline=600
    def clock(self): return 0
    def close(self): pass
def windows(*a):
    while True: yield Window()
def rows(t):
    return [dict(kind='start',id=t),dict(kind='stage',id=t,stage='call',outcome=m.PASSED,duration=1),dict(kind='stage',id=t,stage='teardown',outcome=m.PASSED,duration=0)]
def obj(out):
    x=m._Measurement(SimpleNamespace(test_file='tests/test_o.py',wait_lock=0,procs=1,seeds=['s1']),Path('/unused'),'e'*40,['tests/test_o.py'],out,{'revision':'e'*40},[])
    x.mapping=dict(general_order_files=[])
    return x
def execute(x): x.execute(IDS[:2],1,m.SCOPE_OTHERS,'s1',1,dict.fromkeys(IDS,1))
def snapshot(state): return {p.name:p.read_bytes() for p in state.iterdir()}
with TemporaryDirectory() as tmp, ExitStack() as st:
    root=Path(tmp)
    for target,name,value in [(m,'lock_windows',windows),(m,'make_copies',lambda *a:[root/'copy']),(m,'reset_copy',forbidden),(m.suite_hold,'limit_bound',lambda:600)]: st.enter_context(patch.object(target,name,value))
    for name in ('read','read_env','in_repo','git'): st.enter_context(patch.object(m.gitcmd,name,forbidden))
    for kind in ('retry','rest','nested_retry','nested_rest','records_only','missing_only','trusted'):
        out=root/kind;calls=[];phase=[0]
        def run(copy,rev,job,window):
            calls.append(job)
            if phase[0]==0 and len(calls)==1:
                rs=rows(IDS[0])+[dict(kind='start',id=IDS[1])]
                return dict(m.job_status(job.ids,rs,True),records=rs,seconds=181)
            if phase[0]==1 and job.ids==IDS[:2]:
                rs=[dict(kind='start',id=IDS[0])]
                return dict(m.job_status(job.ids,rs,True),records=rs,seconds=181)
            rs=sum((rows(t) for t in job.ids),[])
            return dict(m.job_status(job.ids,rs,False),records=rs)
        with patch.object(m,'run_job',run):
            x=obj(out);execute(x);parent=calls[0];child=calls[1]
            assert child.key.endswith('~retry') and child.ids==(IDS[1],)
            if kind!='trusted': (x.state/(parent.key+'.status.json')).unlink()
            if kind in ('rest','nested_retry','nested_rest'):
                key=parent.key+('~rest' if kind=='rest' else '~rest~'+kind.split('_')[1])
                m._save(x.state,x.revision,dataclasses.replace(child,key=key),dict(status=m.JOB_DONE,records=rows(IDS[1])))
                (x.state/(child.key+'.status.json')).unlink()
            if kind in ('records_only','missing_only'):
                (x.state/(child.key+'.status.json')).unlink()
            if kind=='missing_only': (x.state/(child.key+'.records.jsonl')).unlink()
            before=snapshot(x.state);count=len(calls);phase[0]=1
            if kind in ('records_only','missing_only','trusted'):
                y=obj(out);execute(y)
                assert {r['id']:r['outcome'] for r in y.records}==dict.fromkeys(IDS[:2],m.PASSED)
                if kind=='trusted': assert len(calls)==count and snapshot(x.state)==before and y.window_count==0
            else:
                try: execute(obj(out))
                except ValueError as e: assert (key if kind!='retry' else child.key) in str(e)
                else: raise AssertionError('orphan accepted '+kind)
                assert len(calls)==count and snapshot(x.state)==before
            print(kind,'OK')
    for suffix in ('~retry','~rest','~rest~retry','~rest~rest'):
        out=root/('inject'+suffix);calls=[];injected={}
        def run(copy,rev,job,window):
            calls.append(job);rs=sum((rows(t) for t in job.ids),[])
            return dict(m.job_status(job.ids,rs,False),records=rs)
        with patch.object(m,'run_job',run):
            x=obj(out);execute(x);parent=calls[0]
            (x.state/(parent.key+'.status.json')).unlink()
            target=dataclasses.replace(parent,key=parent.key+suffix,ids=(IDS[1],))
            def inject(*a):
                m._save(x.state,x.revision,target,dict(status=m.JOB_DONE,records=rows(IDS[1])))
                injected.update(snapshot(x.state));yield Window()
            with patch.object(m,'lock_windows',inject):
                try: execute(obj(out))
                except ValueError as e: assert target.key in str(e) and 'цепочки' in str(e)
                else: raise AssertionError('injection accepted')
            assert len(calls)==1 and injected==snapshot(x.state)
            print('injection',suffix,'OK')
    # Публичный обработчик переводит тот же отказ в 2, не трогая чужие файлы.
    mapping=dict(revision='e'*40,seed='s1',tests={IDS[0]:dict(cost=1,functions=[],processes=0,python_processes=0,outcome=m.PASSED)},outside_tests={},outside_files={},general_order_files=[])
    map_path=root/'map.json';m._measure_write(map_path,mapping)
    before=snapshot(x.state)
    with patch.object(m.runner,'in_role_environment',lambda:False),patch.object(m.workspace,'repo',lambda *a:root),patch.object(m,'_measure_read',lambda clone,*a,**k:'tests/test_o.py\n' if a[0]=='ls-tree' else 'e'*40+'\n'),patch.object(m._Measurement,'full',lambda self,plan:execute(obj(out))):
        assert m.cmd_measure(['tests/test_o.py','--no-declared','--rev','e'*40,'--map',str(map_path),'--out',str(root/'command')])==2
    assert snapshot(x.state)==before
    print('command refusal 2 OK')
# Настоящая вложенная цепочка: исчезновение промежуточного статуса.
with TemporaryDirectory() as tmp, ExitStack() as st:
    root=Path(tmp);calls=[]
    for target,name,value in [(m,'lock_windows',windows),(m,'make_copies',lambda *a:[root/'copy']),(m,'reset_copy',forbidden),(m.suite_hold,'limit_bound',lambda:600)]: st.enter_context(patch.object(target,name,value))
    for name in ('read','read_env','in_repo','git'): st.enter_context(patch.object(m.gitcmd,name,forbidden))
    def run(copy,rev,job,window):
        calls.append(job)
        cut=len(job.ids)>1
        rs=[dict(kind='start',id=job.ids[0])] if cut else rows(job.ids[0])
        return dict(m.job_status(job.ids,rs,cut),records=rs)
    st.enter_context(patch.object(m,'run_job',run))
    def run_three():
        x=obj(root/'out');x.execute(IDS,1,m.SCOPE_OTHERS,'s1',1,dict.fromkeys(IDS,1));return x
    x=run_three();before=snapshot(x.state);count=len(calls)
    assert any(j.key.endswith('~rest~retry') for j in calls)
    y=run_three()
    assert len(calls)==count and snapshot(x.state)==before and y.records==x.records
    middle=next(j for j in calls if j.key.endswith('~rest'))
    (x.state/(middle.key+'.status.json')).unlink();before=snapshot(x.state)
    try:run_three()
    except ValueError as e:assert middle.key+'~' in str(e)
    else:raise AssertionError('missing intermediate accepted')
    assert len(calls)==count and snapshot(x.state)==before
    print('trusted nested chain and missing intermediate OK')

```
SHA-256 measure.py: `1c10a750b6c576fc4f2d340d1e8436e14989d061bde837cb57d0321faeacce4d`.

Итог ANSWER-16: штатный plank-run — **17 passed, 48.43 с**, код 0 (сводка раннера 46.03 с), включая AC-7 и D9. PLAN ready. Полный набор tests/ не запускался; merge и публикация не выполнялись. Живой AC-8 остаётся Оператору на итоговой версии.

## Возврат ANSWER-17: план
1. Сохранить снимок результатов, по которым очередь подготовила работу; после ожидания окна сверять его с текущей цепочкой до записи параметров и выдачи окна.
2. Между собственными окнами обновлять снимок до ожидания, чтобы учитывать результаты текущего вызова.
3. Проверить смену среза, неизменную цепочку и собственные окна безопасным опытом по ANSWER-17; повторить прежние опыты, модульные проверки и планку. Исполнитель и тесты не меняются.

## Выполнение ANSWER-17
Исходный HEAD 1b49de33a944ec54348d9fe3a88842123c88b9a3; база задачи по REVIEW — 890d1cae087a2910ffb4c17349dd2c9a23915ad8. Изменён только execute_batch командного слоя и регенерирована карта.

Перед очередью сохраняются определения попыток и прочитанные результаты. После ожидания каждого окна проверяется актуальная цепочка, затем совместимость каждого подготовленного задания и неизменность ранее прочитанного результата. При смене среза родителя отказ называет его ключ и причину до записи параметров, получения копий и выдачи окна очереди. Проверка не ограничивается отпечатком родителя: сравнивается сам результат, определяющий retry/rest и судьбы тестов.

После возврата управления из собственного окна снимок обновляется до следующего ожидания: собственные сохранения очереди доступны следующим окнам. Для второй очереди продолжений исходный снимок обновляется отдельно.

С3.2: исправлена сохранность состояния требования 7; входы CLI, отказ роли, этапы и печать doc-commit сохранены. Инструкции conventions-core/coding-standards из миссии и ответственные за AC-8/9 не меняются. Модульные проверки подтверждают границы команды. Блок до EXIT_REFUSAL побайтно совпадает с HEAD; SPEC, тесты, гейты, лимиты и ТБ1а-2 не изменены. Дополнительных постоянных тестов нет; опыт разрешён ANSWER-17. Откат — revert штатного checkpoint. Риск зависимости читателя от договора retry/rest остаётся прежним. Живой AC-8 выполняет Оператор на итоговой версии.

### Проверки ANSWER-17
- 31 passed, 1.36 с: прежние четыре модульных файла, timeout=120.
- Восемь прежних Python-блоков PLAN исполнены через python3 -c с timeout=60: все exit 0. Адаптация ANSWER-10 прежняя: подготовительная запись через obj.write_json.
- Новый безопасный опыт: exit 0. Смена среза start(a) → passed(a), start(b) при одинаковом отпечатке родителя перед yield: отказ до вызовов устаревшей очереди, побайтная сохранность всего jobs, включая records/status retry(b), _saved retry(b) доступен. Проверен также код 2 публичного cmd_measure с ключом и причиной. Третий вызов завершает чтение без работы. Неизменная цепочка исполняет только retry(a)/rest(b). Собственные parent/retry/rest проходят три окна, повтор не исполняет работы.
- Git/reset запрещены дублёрами, run_job/копии/окна подменены; run_queue, деление и сохранение настоящие. Тесты и планка не правились.
- Карта регенерирована; git diff --check чист. SHA-256 measure.py: 0df315dcc1046cda778d68078184af9625b41a1b112827441c9bb315a94ecf1d. Полный набор не запускался.

### Воспроизводимый безопасный опыт ANSWER-17
Команда: PYTHONPATH=. python3 /tmp/measure-answer17-probe.py. Исходник разового опыта сохранён здесь по мандату ANSWER-17.
```python
from contextlib import ExitStack
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch
import dataclasses
from orchestrator import measure as m
IDS=tuple('tests/test_o.py::'+x for x in 'abc')
def forbidden(*a,**k): raise AssertionError('real Git/reset forbidden')
class Window:
    taken_at=0; deadline=600
    def clock(self): return 0
    def close(self): pass
def windows(*a):
    while True: yield Window()
def rows(t):
    return [dict(kind='start',id=t),dict(kind='stage',id=t,stage='call',outcome=m.PASSED,duration=1),dict(kind='stage',id=t,stage='teardown',outcome=m.PASSED,duration=0)]
def obj(out):
    x=m._Measurement(SimpleNamespace(test_file='tests/test_o.py',wait_lock=0,procs=1,seeds=['s1']),Path('/unused'),'e'*40,['tests/test_o.py'],out,{'revision':'e'*40},[])
    x.mapping=dict(general_order_files=[])
    return x
def execute(x): x.execute(IDS[:2],1,m.SCOPE_OTHERS,'s1',1,dict.fromkeys(IDS,1))
def snapshot(state): return {p.name:p.read_bytes() for p in state.iterdir()}

with TemporaryDirectory() as tmp, ExitStack() as st:
    root=Path(tmp)
    for target,name,value in [(m,'lock_windows',windows),(m,'make_copies',lambda *a:[root/'copy']),(m,'reset_copy',forbidden),(m.suite_hold,'limit_bound',lambda:600)]: st.enter_context(patch.object(target,name,value))
    for name in ('read','read_env','in_repo','git'): st.enter_context(patch.object(m.gitcmd,name,forbidden))
    for changed in (False,True):
        out=root/str(changed);calls=[];injected={};phase=[0]
        def run(copy,rev,job,window):
            calls.append(job)
            if phase[0]==0:
                if '~retry' in job.key: raise InterruptedError('before retry save')
                rs=[dict(kind='start',id=IDS[0])]
                return dict(m.job_status(job.ids,rs,True),records=rs,seconds=181)
            rs=sum((rows(t) for t in job.ids),[])
            return dict(m.job_status(job.ids,rs,False),records=rs)
        with patch.object(m,'run_job',run):
            x=obj(out)
            try: execute(x)
            except InterruptedError: pass
            else: raise AssertionError('missing interruption')
            parent=calls[0];phase[0]=1;count=len(calls)
            target=dataclasses.replace(calls[1],ids=(IDS[1],))
            def inject(*a):
                if changed:
                    rs=rows(IDS[0])+[dict(kind='start',id=IDS[1])]
                    m._save(x.state,x.revision,parent,dict(m.job_status(parent.ids,rs,True),records=rs,seconds=181))
                    m._save(x.state,x.revision,target,dict(status=m.JOB_DONE,records=rows(IDS[1])))
                injected.update(snapshot(x.state))
                yield Window()
            with patch.object(m,'lock_windows',inject):
                if changed:
                    try: execute(obj(out))
                    except ValueError as e:
                        assert parent.key in str(e) and 'срезом' in str(e)
                    else: raise AssertionError('stale queue accepted')
                    assert len(calls)==count and snapshot(x.state)==injected
                    assert m._saved(x.state,x.revision,target) is not None
                    # Тот же конфликт проходит через публичный обработчик.
                    for suffix in ('.status.json','.records.jsonl'):
                        (x.state/(target.key+suffix)).unlink()
                    rs=[dict(kind='start',id=IDS[0])]
                    m._save(x.state,x.revision,parent,dict(m.job_status(parent.ids,rs,True),records=rs,seconds=181))
                    mapping=dict(revision='e'*40,seed='s1',tests={IDS[0]:dict(cost=1,functions=[],processes=0,python_processes=0,outcome=m.PASSED)},outside_tests={},outside_files={},general_order_files=[])
                    map_path=root/'map.json';m._measure_write(map_path,mapping)
                    with patch.object(m.runner,'in_role_environment',lambda:False),patch.object(m.workspace,'repo',lambda *a:root),patch.object(m,'_measure_read',lambda clone,*a,**k:'tests/test_o.py\n' if a[0]=='ls-tree' else 'e'*40+'\n'),patch.object(m._Measurement,'full',lambda self,plan:execute(obj(out))):
                        assert m.cmd_measure(['tests/test_o.py','--no-declared','--rev','e'*40,'--map',str(map_path),'--out',str(root/'command')])==2
                    assert len(calls)==count and snapshot(x.state)==injected
                else:
                    y=obj(out);execute(y)
                    assert [j.ids for j in calls[count:]]==[(IDS[0],),(IDS[1],)]
            count=len(calls);z=obj(out);execute(z)
            assert len(calls)==count and z.window_count==0
            assert {r['id']:r['outcome'] for r in z.records}==dict.fromkeys(IDS[:2],m.PASSED)
            print('changed cut' if changed else 'unchanged chain','OK')
    # Собственные производные части переходят в следующие настоящие окна очереди.
    calls=[];closed=[]
    class ExpiringWindow(Window):
        now=0
        def clock(self): return self.now
        def close(self): closed.append(1)
    def own_windows(*a):
        while True: yield ExpiringWindow()
    def run(copy,rev,job,window):
        calls.append(job);window.now=600
        cut=len(job.ids)>1
        rs=[dict(kind='start',id=job.ids[0])] if cut else rows(job.ids[0])
        return dict(m.job_status(job.ids,rs,cut),records=rs,seconds=181)
    with patch.object(m,'lock_windows',own_windows),patch.object(m,'run_job',run):
        x=obj(root/'own');execute(x)
        assert len(calls)==3 and len(closed)==3
        y=obj(root/'own');execute(y)
        assert len(calls)==3 and y.window_count==0 and y.records==x.records
    print('own parent/retry/rest in three windows OK')

```

Итог ANSWER-17: штатный plank-run — **17 passed, 46.31 с**, код 0 (раннер 45.30 с), включая AC-7 и D9. PLAN ready. Полный набор, merge и публикация не выполнялись. Живой AC-8 остаётся Оператору на итоговой версии.

## Возврат ANSWER-18: план
1. Сверять все прочитанные результаты карты, включая основание общего повтора, после каждого ожидания; подхватывать новые совместимые готовые задания.
2. Обновлять доказательства завершённых исходов очереди после ожидания для обеих ветвей execute_batch.
3. Проверить безопасные опыты ANSWER-18 и прежние опыты, модульные тесты, планку, карту и guard. Исполнитель и закреплённые тесты сохраняются.

## Выполнение ANSWER-18
Исходный HEAD 3dfa7937068d39267904f8aeca65c7706d2bafbe; база по REVIEW 890d1cae087a2910ffb4c17349dd2c9a23915ad8. Изменён командный слой measure.py, карта регенерирована. Блок до EXIT_REFUSAL побайтно сохранён. SPEC, тесты, гейты, лимиты и исполнитель ТБ1а-2 не менялись. Новых постоянных проверок нет: безопасные опыты разрешены ANSWER-18.

Общий reconcile_attempts сверяет ранее использованные результаты. Карта хранит снимок исходных заданий между вызовами map_jobs, поэтому основание map-repeat также проверяется после ожидания. Появившиеся совместимые результаты включаются в карту и исключаются из pending; полностью готовая карта заканчивается без QueueStalled и без копий. Собственные сохранения обновляют снимок. Смена/исчезновение прочитанного результата вызывает отказ с ключом и причиной до записи.

Обе очереди execute_batch обновляют attempts после ожидания, до выдачи окна исполнителю. restore_finished получает подтверждённые новые результаты и сохраняет завершённый failed вместо синтетического timeout. Результаты текущей очереди по-прежнему приоритетны; восстановление применяется только к STOPPED. Сверка прежнего среза ANSWER-17 сохранена.

С3.2: CLI, отказ роли, порядок стадий, печать doc-commit и владельцы AC-8/9 сохранены. Изменён внутренний алгоритм исполнения требований 3, 6, 7; инструкции conventions-core/coding-standards из миссии не требуют смены. Модульные проверки подтверждают прежние входы. Откат — revert checkpoint этого шага. Живой AC-8 выполняет сессия Оператора на итоговой версии.

### Проверки ANSWER-18
31 модульный тест прошёл (1.36 с), прежняя команда четырёх модульных файлов с timeout=120. Девять прежних Python-блоков PLAN исполнены через python3 -c с timeout=60, все exit 0; адаптация ANSWER-10 прежняя — подготовительная запись через obj.write_json. Полный набор tests/ не запускался.

Новый опыт ниже: exit 0. Подменены git, make_copies, lock_windows, run_job; reset запрещён. Настоящие очередь, split_job, _save/_saved. Публичный map-only: обрыв 143, появление готового map-0 перед yield, итог 0/passed/цена 1 без повторного запуска и изменения файлов. Частичная карта запускает только map-0/map-2; готовые map-1 и map-repeat сохраняются. Смена passed → failed, исчезновение status и смена collect-error → passed перед общим повтором дают отказ с ключом до записи/исполнения.

Четыре варианта очереди (исходная/продолжения × все три результата появились/два уже были) сохраняют timeout, timeout, failed и исполняют только недостающее из второй группы. Повтор без работы даёт те же records и details по ключам; второй прогон failed сохранён. В первой версии опыта сравнивался порядок details разных групп: он меняется после сохранения описи продолжений; сравнение исправлено на полное равенство записей по ключу, без изменения кода. Прежние опыты проверяют собственные окна, производные цепочки и приоритет реального исхода.

### Воспроизводимый безопасный опыт ANSWER-18
Команда: PYTHONPATH=. python3 /tmp/measure-answer18-probe.py. Разовый опыт сохранён целиком, tests/ и планка не расширяются.
```python
from contextlib import ExitStack
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch
from orchestrator import measure as m
import dataclasses
REV='e'*40
IDS=tuple('tests/test_o.py::'+x for x in 'abcd')
def forbidden(*a,**k): raise AssertionError('real Git/reset forbidden')
class Window:
 taken_at=0; deadline=600
 def clock(self): return 0
 def close(self): pass
def windows(*a):
 while True: yield Window()
def rows(t,value=m.PASSED,cost=1):
 return [dict(kind='start',id=t),dict(kind='stage',id=t,stage='call',outcome=m.FAILED if value==m.TIMEOUT else value,timeout=value==m.TIMEOUT,duration=cost),dict(kind='stage',id=t,stage='teardown',outcome=m.PASSED,duration=0)]
def result(ids,value=m.PASSED,cost=1):
 rs=sum((rows(t,value,cost) for t in ids),[])
 return dict(m.job_status(ids,rs,False),records=rs,seconds=cost)
def snap(state):return {p.name:p.read_bytes() for p in state.iterdir() if p.suffix!='tmp'}
def obj(out):
 x=m._Measurement(SimpleNamespace(test_file='tests/test_o.py',wait_lock=0,procs=1,seeds=['s1']),Path('/unused'),REV,['tests/test_o.py'],out,{'revision':REV},[])
 x.mapping=dict(general_order_files=[]);return x
with TemporaryDirectory() as tmp,ExitStack() as st:
 root=Path(tmp)
 for target,name,value in [(m,'lock_windows',windows),(m,'make_copies',lambda *a:[root/'copy']),(m,'reset_copy',forbidden),(m.suite_hold,'limit_bound',lambda:600),(m.runner,'in_role_environment',lambda:False),(m.workspace,'repo',lambda *a:root)]:st.enter_context(patch.object(target,name,value))
 for name in ('read','read_env','in_repo','git'):st.enter_context(patch.object(m.gitcmd,name,forbidden))
 # Команда: обрыв карты и появление готового результата до yield.
 out=root/'command';calls=[]
 def interrupted(copy,rev,job,window):calls.append(job);raise m.Interrupted(15)
 argv=['--map-only','--rev',REV,'--procs','1','--out',str(out)]
 with patch.object(m,'_measure_read',lambda clone,*a,**k:'tests/test_o.py\n' if a[0]=='ls-tree' else REV+'\n'):
  with patch.object(m,'run_job',interrupted):assert m.cmd_measure(argv)==143
  job=calls[0];saved={}
  def inject(*a):
   m._save(out/'jobs',REV,job,result([IDS[0]]));assert m._saved(out/'jobs',REV,job)
   saved.update(snap(out/'jobs'));yield Window()
  def wrong(*a):calls.append(a[2]);return result([IDS[0]],m.FAILED,2)
  with patch.object(m,'lock_windows',inject),patch.object(m,'run_job',wrong):assert m.cmd_measure(argv)==0
  assert len(calls)==1 and snap(out/'jobs')==saved
  mapping=m._measure_json(out/'map.json');assert mapping['tests'][IDS[0]]['cost']==1 and mapping['tests'][IDS[0]]['outcome']==m.PASSED
 print('command interrupted -> completed during wait: passed/cost 1, no overwrite OK')
 # Все исходные задания и основание общего повтора.
 for mode in ('partial','repeat','changed','missing','basis'):
  x=obj(root/mode);x.paths=[f'tests/test_{c}.py' for c in 'abc'];x.save_parameters()
  jobs=[m.Job(key=f'map-{i}',paths=(p,),select_paths=(p,),record_map=True,seed='s1',limit=300) for i,p in enumerate(x.paths)]
  b=jobs[1];calls=[];saved={};n=[0]
  if mode!='partial':
   for j in jobs:
    value=dict(status=m.JOB_COLLECT_ERROR,records=[dict(kind='collect-error',path=j.paths[0])]) if j==b and mode in ('repeat','basis') else result([j.paths[0]+'::t'])
    m._save(x.state,REV,j,value)
  if mode in ('changed','missing'):(x.state/(jobs[2].key+'.status.json')).unlink()
  def inject(*a):
   n[0]+=1
   if mode=='repeat':target=m.Job(key='map-repeat',paths=tuple(x.paths),select_paths=(b.paths[0],),record_map=True,seed='s1',limit=m.max_job_limit(600))
   else:target=b
   if mode=='missing':(x.state/(b.key+'.status.json')).unlink()
   else:m._save(x.state,REV,target,result([b.paths[0]+'::t'],m.FAILED if mode=='changed' else m.PASSED))
   saved.update(snap(x.state));yield Window()
  def run(copy,rev,job,window):calls.append(job.key);return result([job.paths[0]+'::t'])
  with patch.object(m,'lock_windows',inject),patch.object(m,'run_job',run):
   # Объект создаёт итератор окон в __init__.
   x.windows=inject()
   if mode in ('changed','missing','basis'):
    try:x.collect_map()
    except ValueError as e:assert b.key in str(e) and 'срезом' in str(e)
    else:raise AssertionError(mode)
    assert not calls and snap(x.state)==saved
   else:
    mapping=x.collect_map();assert mapping['tests'][b.paths[0]+'::t']['outcome']==m.PASSED
    assert calls==(['map-0','map-2'] if mode=='partial' else [])
    for name,data in saved.items():assert (x.state/name).read_bytes()==data
  print('map',mode,'OK')
 # Исходные и продолжения: завершённый failed после двух timeout.
 for continuation in (False,True):
  for preset in (False,True):
   out=root/f'queue-{continuation}-{preset}';x=obj(out);x.save_parameters();calls=[];captured=[]
   requests=[(IDS[:3],1,m.SCOPE_OTHERS,'s1',1,dict.fromkeys(IDS,300),None,False),(IDS[3:],2,m.SCOPE_OTHERS,'s1',1,dict.fromkeys(IDS,300),None,False)]
   real_queue=m.run_queue
   def capture(jobs,*a):captured[:]=jobs;return real_queue(jobs,*a)
   def run(copy,rev,job,window):calls.append(job);return dict(status=m.JOB_NO_RECORDS,records=[],tests=dict.fromkeys(job.ids,m.NOT_RUN))
   if continuation:
    with patch.object(m,'run_job',run),patch.object(m,'run_queue',capture):x.execute_batch(requests)
    original=list(captured)
   else:
    # Получить настоящие определения, прервав очередь до исполнения.
    def stop(jobs,*a):captured[:]=jobs;raise m.Interrupted(15)
    with patch.object(m,'run_queue',stop):
     try:x.execute_batch(requests)
     except m.Interrupted:pass
    original=list(captured)
   targets=[j for j in original if j.group=='others-1-s1-1']
   if continuation:
    targets=[dataclasses.replace(j,key=original[0].key.split('~part')[0]+'~continue-3'+f'~part{i+1}') for i,j in enumerate(targets)]
   def save_target(j):m._save(x.state,REV,j,result(j.ids,m.FAILED if IDS[2] in j.ids else m.TIMEOUT))
   if preset:
    for j in targets[:2]:save_target(j)
   def inject(*a):
    for j in targets[2:] if preset else targets:save_target(j)
    yield Window()
   calls.clear()
   with patch.object(m,'lock_windows',inject),patch.object(m,'run_job',lambda copy,rev,j,w:calls.append(j) or result(j.ids)):
    y=obj(out);y.execute_batch(requests)
   values={r['id']:r['outcome'] for r in y.records};assert values[IDS[2]]==m.FAILED,values
   assert all(IDS[2] not in j.ids for j in calls)
   with patch.object(m,'run_job',forbidden):
    z=obj(out);z.execute_batch(requests)
   assert z.records==y.records and {d['key']:d for d in z.details}=={d['key']:d for d in y.details} and z.window_count==0
   with patch.object(m,'run_job',lambda copy,rev,j,w:calls.append(j) or result(j.ids,m.FAILED)):
    z.execute([IDS[2]],1,m.SCOPE_OTHERS,'s1',2,{IDS[2]:300})
   assert z.records[-1]['run']==2 and z.records[-1]['outcome']==m.FAILED
   print('queue',continuation,preset,'same records/details, second failed OK')

```

После итогового уточнения снимка (сохраняется результат первого чтения карты) модульные проверки: 31 passed, 1.47 с; опыт ANSWER-18 повторён, exit 0. Первый штатный plank-run: 17 passed, 46.63 с, код 0.
SHA-256 итогового measure.py: fc86e7090aade46ce3942a8a1cc726d8969a43342ee331a25d43684fe529cff3.

Итог ANSWER-18: повтор девяти прежних опытов на итоговом коде — все exit 0; итоговая штатная планка — **17 passed, 46.68 с**, код 0 (раннер 45.70 с), включая D9 и AC-7. PLAN ready, guard — ок; git diff --check чист. Слияний и публикации нет. Живой AC-8 остаётся Оператору.

## Возврат ANSWER-19: план
1. Хранить основания завершённых пакетов на время вызова; сверять их перед следующим пакетом, после ожидания каждого окна и перед публикацией. Собственные результаты текущей очереди принимать после её завершения, сохраняя проверки её среза.
2. Выполнить целевой опыт смены/исчезновения основания и согласованный контроль, прежние десять опытов, модульные тесты и планку (D9, AC-7).
3. Регенерировать карту, проверить неизменность исполнителя и тестов, guard; AC-8 остаётся Оператору.

## Выполнение ANSWER-19
Исходный HEAD ccd0ee74d56fb33db98846c6f4c934fbc6ffe736, база 890d1cae087a2910ffb4c17349dd2c9a23915ad8. В командном слое `_Measurement` добавлен снимок завершённых пакетов. Общий `check_out` сверяет его и основания карты; execute_batch вызывает проверку даже для пустого пакета. После завершения очереди собственные результаты добавляются в снимок до формирования records/details. Проверка после ожидания окна идёт существующим save_parameters; записи параметров, плана и паспорта также проходят check_out. Смена или исчезновение основания вызывает ValueError с ключом и причиной, cmd_measure возвращает 2. Текущая очередь сохраняет свою прежнюю сверку и принятие новых собственных результатов.

С3.2: исправлено исполнение §6–7, интерфейс команды Оператора и инструкции ролей из миссии остаются согласованы: роль получает прежний отказ, публикация лишь печатает doc-commit, AC-8 исполняет Оператор. Гейты, тесты, SPEC, лимиты и узлы ТБ1а-2 не менялись. AST всех прежних функций и классов measure.py совпадает с базой. Дополнительных постоянных тестов нет; разрешённый ANSWER-19 разовый опыт сохранён ниже. Откат — revert штатного checkpoint.

### Проверки ANSWER-19
- Целевой опыт: девять вариантов (файл/прочие/контроль × без смены/смена/исчезновение). Настоящие очередь, split_job, _save/_saved; подменены окна, run_job, копии и чтение Git, настоящий Git/reset запрещён. При вмешательстве — код 2, ключ основания в stderr, устаревший повтор/зависимый пакет не исполнен, успешный паспорт не опубликован. Контроль без вмешательства — код 0; повтор без заданий и окон даёт равные TSV и результат JSON.
- Мутационная проверка опыта: временно удалены две сверки снимков из check_out; опыт падает на смене file-1-s1-1: получен ошибочный код 0 вместо 2. Исходник восстановлен в finally; SHA-256 восстановленного measure.py: 622fd5b6d11f2eb073629f0c0b7df799e40d53d51c94a1feabfc5cb7f1654466.
- Десять прежних Python-блоков PLAN: exit 0 каждый, python3 -c, timeout=60. Первый запуск старого ANSWER-10 без ранее объявленной адаптации записи карты отказал check_out; повтор с заменой подготовительного m._measure_write на obj.write_json прошёл. Реализация ради опыта не менялась.
- Модульная команда четырёх файлов из прежнего раздела с timeout=120: 31 passed, 1.45 с.
- Штатный plank-run всей планки: 17 passed, 48.35 с (раннер 47.41 с), код 0; D9 и AC-7 включены. Выкладка убрана штатно.
- Карта регенерирована. Полный набор не запускался. Живой AC-8 на итоговой версии остаётся Оператору.

### Воспроизводимый безопасный опыт ANSWER-19
Команда: PYTHONPATH=. python3 /tmp/measure-answer19-probe.py, timeout=60. Это разовое свидетельство по ANSWER-19, не новый постоянный тест.
```python
from contextlib import ExitStack
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch
from orchestrator import measure as m
import dataclasses
REV='e'*40
IDS=tuple('tests/test_o.py::'+x for x in 'abcd')
def forbidden(*a,**k): raise AssertionError('real Git/reset forbidden')
class Window:
 taken_at=0; deadline=600
 def clock(self): return 0
 def close(self): pass
def windows(*a):
 while True: yield Window()
def rows(t,value=m.PASSED,cost=1):
 return [dict(kind='start',id=t),dict(kind='stage',id=t,stage='call',outcome=m.FAILED if value==m.TIMEOUT else value,timeout=value==m.TIMEOUT,duration=cost),dict(kind='stage',id=t,stage='teardown',outcome=m.PASSED,duration=0)]
def result(ids,value=m.PASSED,cost=1):
 rs=sum((rows(t,value,cost) for t in ids),[])
 return dict(m.job_status(ids,rs,False),records=rs,seconds=cost)
def snap(state):return {p.name:p.read_bytes() for p in state.iterdir() if p.suffix!='tmp'}
def obj(out):
 x=m._Measurement(SimpleNamespace(test_file='tests/test_o.py',wait_lock=0,procs=1,seeds=['s1']),Path('/unused'),REV,['tests/test_o.py'],out,{'revision':REV},[])
 x.mapping=dict(general_order_files=[]);return x

import json, io
from contextlib import redirect_stderr, redirect_stdout
def forbidden_windows(*a):
 yield forbidden()
with TemporaryDirectory() as tmp, ExitStack() as st:
 root=Path(tmp)
 for target,name,value in [(m,'make_copies',lambda *a:[root/'copy']),(m,'reset_copy',forbidden),(m.suite_hold,'limit_bound',lambda:600),(m.runner,'in_role_environment',lambda:False),(m.workspace,'repo',lambda *a:root)]:st.enter_context(patch.object(target,name,value))
 for name in ('read','read_env','in_repo','git'):st.enter_context(patch.object(m.gitcmd,name,forbidden))
 def read(clone,*a,**k):
  if a[0]=='ls-tree':return 'tests/test_o.py\ntests/test_other.py\n'
  if a[0]=='show':return 'def F(n):\n    return n > 1\n'
  return REV+'\n'
 st.enter_context(patch.object(m,'_measure_read',read))
 tid=IDS[0]; other='tests/test_other.py::test_b'
 row=dict(outcome=m.PASSED,cost=1,processes=0,python_processes=0,functions=[['orchestrator/a.py','F']])
 mapping=dict(revision=REV,seed='s1',tests={tid:row,other:row},outside_tests={},outside_files={},general_order_files=[])
 mp=root/'map.json';mp.write_text(json.dumps(mapping))
 for scope in ('file','others','control'):
  for change in ('unchanged','changed','missing'):
   out=root/(scope+'-'+change);calls=[];basis=[];injected=[]
   target={'file':'file-1-s1-1','others':'others-1-s1-1','control':'file-'+m.CONTROL+'-s1-1'}[scope]
   def run(copy,rev,job,window):
    calls.append(job.group)
    if job.group==target:basis[:]=[job]
    failed=job.group in (target,target[:-1]+'2') and scope!='control'
    return result(job.ids,m.FAILED if failed else m.PASSED)
   def windows(*a):
    while True:
     if basis and not injected:
      j=basis[0];injected.append(j.key)
      if change=='changed':m._save(out/'jobs',REV,j,result(j.ids,m.PASSED if scope!='control' else m.FAILED))
      if change=='missing':(out/'jobs'/(j.key+'.status.json')).unlink()
     yield Window()
   argv=['tests/test_o.py','--map',str(mp),'--rev',REV,'--no-declared','--procs','1','--out',str(out)]
   err=io.StringIO()
   with patch.object(m,'run_job',run),patch.object(m,'lock_windows',windows),redirect_stdout(io.StringIO()),redirect_stderr(err):code=m.cmd_measure(argv)
   assert injected,(scope,change,calls)
   if change!='unchanged':
    assert code==2 and basis[0].key in err.getvalue(),(code,err.getvalue())
    assert not (out/'passport.json').exists()
    assert (target[:-1]+'2' not in calls) if scope!='control' else not any(c.startswith('file-1-') for c in calls)
   else:
    assert code==0,err.getvalue()
    expected=(out/'outcomes.tsv').read_bytes(),json.loads((out/'passport.json').read_text())['result']
    with patch.object(m,'run_job',forbidden),patch.object(m,'lock_windows',forbidden_windows),redirect_stdout(io.StringIO()):
     assert m.cmd_measure(argv)==0
    assert expected==((out/'outcomes.tsv').read_bytes(),json.loads((out/'passport.json').read_text())['result'])
   print(scope,change,'OK')

```

## Возврат ANSWER-20: план
1. Снимать основание текущей очереди перед освобождением каждого окна, сверять после close и перед возвратом результата, включая очередь без окон. Сохранить настоящий close и обработку исключений.
2. Отбирать из описи только актуальные неисполненные задания; готовую историю сохранять ради результатов и правила двух timeout. Изменённый состав получает отдельный ключ без перезаписи старого.
3. Повторить управляемые опыты, D9, AC-7, модульные проверки, регенерировать карту и проверить guard. Тесты и исполнитель не меняются.

### Опыт ANSWER-20: освобождение последнего окна
Настоящие очередь и сохранение; подмена в close, до возврата очереди.
```python
from contextlib import ExitStack
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch
from orchestrator import measure as m
import dataclasses
REV='e'*40
IDS=tuple('tests/test_o.py::'+x for x in 'abcd')
def forbidden(*a,**k): raise AssertionError('real Git/reset forbidden')
class Window:
 taken_at=0; deadline=600
 def clock(self): return 0
 def close(self): pass
def windows(*a):
 while True: yield Window()
def rows(t,value=m.PASSED,cost=1):
 return [dict(kind='start',id=t),dict(kind='stage',id=t,stage='call',outcome=m.FAILED if value==m.TIMEOUT else value,timeout=value==m.TIMEOUT,duration=cost),dict(kind='stage',id=t,stage='teardown',outcome=m.PASSED,duration=0)]
def result(ids,value=m.PASSED,cost=1):
 rs=sum((rows(t,value,cost) for t in ids),[])
 return dict(m.job_status(ids,rs,False),records=rs,seconds=cost)
def snap(state):return {p.name:p.read_bytes() for p in state.iterdir() if p.suffix!='tmp'}
def obj(out):
 x=m._Measurement(SimpleNamespace(test_file='tests/test_o.py',wait_lock=0,procs=1,seeds=['s1']),Path('/unused'),REV,['tests/test_o.py'],out,{'revision':REV},[])
 x.mapping=dict(general_order_files=[]);return x

import json, io
from contextlib import redirect_stderr, redirect_stdout
def forbidden_windows(*a):
 yield forbidden()
with TemporaryDirectory() as tmp, ExitStack() as st:
 root=Path(tmp)
 for target,name,value in [(m,'make_copies',lambda *a:[root/'copy']),(m,'reset_copy',forbidden),(m.suite_hold,'limit_bound',lambda:600),(m.runner,'in_role_environment',lambda:False),(m.workspace,'repo',lambda *a:root)]:st.enter_context(patch.object(target,name,value))
 for name in ('read','read_env','in_repo','git'):st.enter_context(patch.object(m.gitcmd,name,forbidden))
 def read(clone,*a,**k):
  if a[0]=='ls-tree':return 'tests/test_o.py\ntests/test_other.py\n'
  if a[0]=='show':return 'def F(n):\n    return n > 1\n'
  return REV+'\n'
 st.enter_context(patch.object(m,'_measure_read',read))
 tid=IDS[0]; other='tests/test_other.py::test_b'
 row=dict(outcome=m.PASSED,cost=1,processes=0,python_processes=0,functions=[['orchestrator/a.py','F']])
 mapping=dict(revision=REV,seed='s1',tests={tid:row,other:row},outside_tests={},outside_files={},general_order_files=[])
 mp=root/'map.json';mp.write_text(json.dumps(mapping))
 for scope in ('file','others','control'):
  for change in ('unchanged','changed','missing'):
   out=root/(scope+'-'+change);calls=[];basis=[];injected=[]
   target={'file':'file-1-s1-1','others':'others-1-s1-1','control':'file-'+m.CONTROL+'-s1-1'}[scope]
   def run(copy,rev,job,window):
    calls.append(job.group)
    if job.group==target:basis[:]=[job]
    failed=job.group in (target,target[:-1]+'2') and scope!='control'
    return result(job.ids,m.FAILED if failed else m.PASSED)
   class ClosingWindow(Window):
    def close(self):
     if basis and not injected:
      j=basis[0];injected.append(j.key)
      assert m._saved(out/'jobs',REV,j) is not None
      if change=='changed':m._save(out/'jobs',REV,j,result(j.ids,m.PASSED if scope!='control' else m.FAILED))
      if change=='missing':(out/'jobs'/(j.key+'.status.json')).unlink()
   def windows(*a):
    while True: yield ClosingWindow()
   argv=['tests/test_o.py','--map',str(mp),'--rev',REV,'--no-declared','--procs','1','--out',str(out)]
   err=io.StringIO()
   with patch.object(m,'run_job',run),patch.object(m,'lock_windows',windows),redirect_stdout(io.StringIO()),redirect_stderr(err):code=m.cmd_measure(argv)
   assert injected,(scope,change,calls)
   if change!='unchanged':
    assert code==2 and basis[0].key in err.getvalue(),(code,err.getvalue())
    assert not (out/'passport.json').exists()
    assert (target[:-1]+'2' not in calls) if scope!='control' else not any(c.startswith('file-1-') for c in calls)
   else:
    assert code==0,err.getvalue()
    expected=(out/'outcomes.tsv').read_bytes(),json.loads((out/'passport.json').read_text())['result']
    with patch.object(m,'run_job',forbidden),patch.object(m,'lock_windows',forbidden_windows),redirect_stdout(io.StringIO()):
     assert m.cmd_measure(argv)==0
    assert expected==((out/'outcomes.tsv').read_bytes(),json.loads((out/'passport.json').read_text())['result'])
   print(scope,change,'OK')

```

### Опыт ANSWER-20: состав и внутренняя граница
```python
from contextlib import ExitStack
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch
from orchestrator import measure as m
import dataclasses
REV='e'*40
IDS=tuple('tests/test_o.py::'+x for x in 'abcd')
def forbidden(*a,**k): raise AssertionError('real Git/reset forbidden')
class Window:
 taken_at=0; deadline=600
 def clock(self): return 0
 def close(self): pass
def windows(*a):
 while True: yield Window()
def rows(t,value=m.PASSED,cost=1):
 return [dict(kind='start',id=t),dict(kind='stage',id=t,stage='call',outcome=m.FAILED if value==m.TIMEOUT else value,timeout=value==m.TIMEOUT,duration=cost),dict(kind='stage',id=t,stage='teardown',outcome=m.PASSED,duration=0)]
def result(ids,value=m.PASSED,cost=1):
 rs=sum((rows(t,value,cost) for t in ids),[])
 return dict(m.job_status(ids,rs,False),records=rs,seconds=cost)
def snap(state):return {p.name:p.read_bytes() for p in state.iterdir() if p.suffix!='tmp'}
def obj(out):
 x=m._Measurement(SimpleNamespace(test_file='tests/test_o.py',wait_lock=0,procs=1,seeds=['s1']),Path('/unused'),REV,['tests/test_o.py'],out,{'revision':REV},[])
 x.mapping=dict(general_order_files=[]);return x


with TemporaryDirectory() as tmp, ExitStack() as st:
 root=Path(tmp)
 for target,name,value in [(m,'lock_windows',windows),(m,'make_copies',lambda *a:[root/'copy']),(m,'reset_copy',forbidden),(m.suite_hold,'limit_bound',lambda:600)]:st.enter_context(patch.object(target,name,value))
 for name in ('read','read_env','in_repo','git'):st.enter_context(patch.object(m.gitcmd,name,forbidden))
 for scope,mutation,run_number in [('file',1,2),('others',1,2),('others',1,1),('others',m.CONTROL,1)]:
  for old,new in [(IDS[:2],IDS[1:2]),(IDS[:1],IDS[1:2]),(IDS[:1],IDS[:2]),(IDS[:2],IDS[:2])]:
   for keep in (False,True):
    out=root/str(len(list(root.iterdir())));calls=[]
    def run(copy,rev,job,window):
     calls.append(job);return result(job.ids)
    def execute(ids):
     x=obj(out);x.execute(ids,mutation,scope,'s1',run_number,dict.fromkeys(IDS,1));return x
    with patch.object(m,'run_job',run):
     x=execute(old); original=list(calls)
     if not keep:
      for j in original:(x.state/(j.key+'.status.json')).unlink()
     saved={p:p.read_bytes() for p in x.state.glob('*.status.json')}
     calls.clear();y=execute(new)
     actual=[t for j in calls for t in j.ids]
     assert actual==[t for t in new if not keep or t not in old],(scope,old,new,keep,actual)
     assert all(p.read_bytes()==v for p,v in saved.items())
     calls.clear();execute(new);assert not calls
     execute(IDS[:2]);assert all(t in IDS[:2] for j in calls for t in j.ids)
 print('32 selection/resume cases OK')
 # Изменение родителя и готового retry сразу после освобождения первого окна.
 out=root/'internal';calls=[];injected={};closed=[]
 class CuttingWindow(Window):
  now=0
  def clock(self):return self.now
  def close(self):
   closed.append(1)
   if injected or not calls:return
   j=calls[0];rs=rows(IDS[0])+[dict(kind='start',id=IDS[1])]
   m._save(out/'jobs',REV,j,dict(m.job_status(j.ids,rs,True),records=rs))
   retry=dataclasses.replace(j,key=j.key+'~retry',ids=(IDS[1],),limit=108)
   m._save(out/'jobs',REV,retry,result(retry.ids))
   assert m._saved(out/'jobs',REV,retry)['tests'][IDS[1]]==m.PASSED
   injected.update({p:p.read_bytes() for p in (out/'jobs').glob('*.json*')})
 def cut_windows(*a):
  while True:yield CuttingWindow()
 def cut(copy,rev,job,window):
  calls.append(job);window.now=599
  rs=[dict(kind='start',id=IDS[0])]
  return dict(m.job_status(job.ids,rs,True),records=rs)
 with patch.object(m,'lock_windows',cut_windows),patch.object(m,'run_job',cut):
  try:obj(out).execute(IDS[:2],1,'others','s1',1,dict.fromkeys(IDS,1))
  except ValueError as e:assert calls[0].key in str(e)
  else:raise AssertionError('changed chain accepted')
 assert len(calls)==1 and len(closed)==1
 assert all(p.read_bytes()==v for p,v in injected.items())
 print('internal close: refusal before retry/rest; bytes intact')
```

### Опыт ANSWER-20: четыре зависимости через cmd_measure
```python
from contextlib import ExitStack
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch
from orchestrator import measure as m
import dataclasses
REV='e'*40
IDS=tuple('tests/test_o.py::'+x for x in 'abcd')
def forbidden(*a,**k): raise AssertionError('real Git/reset forbidden')
class Window:
 taken_at=0; deadline=600
 def clock(self): return 0
 def close(self): pass
def windows(*a):
 while True: yield Window()
def rows(t,value=m.PASSED,cost=1):
 return [dict(kind='start',id=t),dict(kind='stage',id=t,stage='call',outcome=m.FAILED if value==m.TIMEOUT else value,timeout=value==m.TIMEOUT,duration=cost),dict(kind='stage',id=t,stage='teardown',outcome=m.PASSED,duration=0)]
def result(ids,value=m.PASSED,cost=1):
 rs=sum((rows(t,value,cost) for t in ids),[])
 return dict(m.job_status(ids,rs,False),records=rs,seconds=cost)
def snap(state):return {p.name:p.read_bytes() for p in state.iterdir() if p.suffix!='tmp'}
def obj(out):
 x=m._Measurement(SimpleNamespace(test_file='tests/test_o.py',wait_lock=0,procs=1,seeds=['s1']),Path('/unused'),REV,['tests/test_o.py'],out,{'revision':REV},[])
 x.mapping=dict(general_order_files=[]);return x


import json,io
from contextlib import redirect_stdout,redirect_stderr
with TemporaryDirectory() as tmp,ExitStack() as st:
 root=Path(tmp)
 for target,name,value in [(m,'lock_windows',windows),(m,'make_copies',lambda *a:[root/'copy']),(m,'reset_copy',forbidden),(m.suite_hold,'limit_bound',lambda:600),(m.runner,'in_role_environment',lambda:False),(m.workspace,'repo',lambda *a:root)]:st.enter_context(patch.object(target,name,value))
 for name in ('read','read_env','in_repo','git'):st.enter_context(patch.object(m.gitcmd,name,forbidden))
 def read(clone,*a,**k):
  if a[0]=='ls-tree':return 'tests/test_o.py\ntests/test_other.py\n'
  if a[0]=='show':return 'def F(n):\n    return n\ndef G(n):\n    return n\n'
  return REV+'\n'
 st.enter_context(patch.object(m,'_measure_read',read))
 own=IDS[:2];other=tuple('tests/test_other.py::'+x for x in 'ab')
 for mode in ('file_repeat','others_repeat','fit','notcaught'):
  for old in ('ab','a'):
   for keep in (False,True):
    out=root/(mode+old+str(keep));calls=[];phase=[0]
    def row(fs):return dict(outcome=m.PASSED,cost=1,processes=0,python_processes=0,functions=[['orchestrator/a.py',f] for f in fs])
    mapping=dict(revision=REV,seed='s1',tests={own[0]:row('FG' if mode=='notcaught' else 'F'),own[1]:row('F'),other[0]:row('F'),other[1]:row('G' if mode=='notcaught' else 'F')},outside_tests={},outside_files={},general_order_files=[])
    mp=root/'map.json';mp.write_text(json.dumps(mapping))
    def run(copy,rev,j,w):
     calls.append(j);rs=[]
     selected='b' if phase[0] else old
     for t in j.ids:
      value=m.PASSED
      control=m.CONTROL in j.group
      if mode=='file_repeat' and not control and j.group.startswith('file-1-s1-'):
       value=m.FAILED if ('a' if t==own[0] else 'b') in selected else m.PASSED
      if mode=='others_repeat' and j.group.startswith('others-1-s1-'):
       value=m.FAILED if ('a' if t==other[0] else 'b') in selected else m.PASSED
      if mode=='fit' and control and j.group.startswith('others-'):
       value=m.PASSED if ('a' if t==other[0] else 'b') in selected else m.FAILED
      if mode=='notcaught' and not control and j.group.startswith('file-'):
       value=m.PASSED if ('a' if j.group.startswith('file-1-') else 'b') in selected else m.FAILED
      rs+=rows(t,value)
     return dict(m.job_status(j.ids,rs,False),records=rs)
    def dependent(j):
     if mode=='file_repeat':return j.group=='file-1-s1-2'
     if mode=='others_repeat':return j.group=='others-1-s1-2'
     if mode=='fit':return j.group=='others-1-s1-1'
     return j.group.startswith('others-'+m.CONTROL+'-')
    argv=['tests/test_o.py','--map',str(mp),'--rev',REV,'--no-declared','--procs','1','--out',str(out)]
    with patch.object(m,'run_job',run),redirect_stdout(io.StringIO()),redirect_stderr(io.StringIO()):
     assert m.cmd_measure(argv)==0
     saved={}
     for j in calls:
      if m.CONTROL in j.group and j.group.startswith('file-'):continue
      if keep and dependent(j):
       for ext in ('.status.json','.records.jsonl'):
        q=out/'jobs'/(j.key+ext);saved[q]=q.read_bytes()
      else:(out/'jobs'/(j.key+'.status.json')).unlink(missing_ok=True)
     calls.clear();phase[0]=1
     assert m.cmd_measure(argv)==0
    actual=[t for j in calls if dependent(j) for t in j.ids]
    expected_id=own[1] if mode=='file_repeat' else other[1]
    expected=[] if keep and old=='ab' else [expected_id]
    assert actual==expected,(mode,old,keep,actual,expected)
    assert all(q.read_bytes()==v for q,v in saved.items())
 print('16 cmd_measure dependency cases OK')
```

## Выполнение ANSWER-20
Исходный код 9be2a80c29142a3b9bfae98cbb70b0803a2bc8f2, база 890d1cae087a2910ffb4c17349dd2c9a23915ad8. Изменён только командный слой measure.py и регенерированная карта.

- Обёртка окна делегирует чтение и запись свойств настоящему окну. Перед close она снимает сохранённые попытки, обязательно освобождает окно и сверяет снимок после освобождения. При активном исключении выполняет штатный close без подмены исходной ошибки. Проверка повторяется после возврата очереди; прежние основания сохраняются между окнами. Сырые статусы не сравниваются с агрегатом retry/rest/STOPPED. Карта сверяет свои использованные результаты после close и перед возвратом.
- Опись остаётся полной. В очередь идут сохранённые части в историческом порядке и только актуальные неисполненные части; для нового состава создаются отдельные части расширения. Завершённые исходы защищены от повтора, отсутствие исходов не сбрасывает историю остановки группы. Повторное расширение сохраняет доступ к прежним определениям и результатам.
- Новые постоянные тесты не добавлялись, закрепление не менялось. Разовые опыты по прямому мандату ANSWER-20 сохранены выше в PLAN; Git/reset/pytest в них не исполняются. Команда воспроизведения — python3 -c с текстом соответствующего Python-блока, timeout=60.

Проверки итогового кода:
1. Девять вариантов освобождения последнего окна (файл/прочие/контроль, обычный/смена/исчезновение) — exit 0. Конфликт даёт код 2 с ключом; зависимое задание и успешный паспорт отсутствуют. Обычный повтор без окон сохраняет TSV и result JSON.
2. Внутреннее окно: подмена родителя CUT и готового retry в close — отказ до второго run_job; оба сохранённых файла неизменны побайтно.
3. 32 варианта состава на границе execute: четыре этапа × сужение/замена/расширение/неизменность × наличие/отсутствие статуса. Проверены фактические id, продолжение без новых работ, повторное расширение и сохранность статусов.
4. 16 вариантов через cmd_measure: file failed→повтор, others failed→повтор, others control→первый прогон, not_caught_by_file→контроль прочих; ab→b и a→b, зависимые статусы сохранены либо удалены. Проверены фактические вызовы и байты сохранённых records/status.
5. Все 11 прежних Python-блоков PLAN прошли. Для ANSWER-10 применена уже документированная адаптация собственной записи карты через obj.write_json. На промежуточном коде опыт ANSWER-13 выявил потерю снятых частей истории; исправлен отбор по завершённым исходам. ANSWER-15 выявил неделегируемую запись часов окна; исправлена обёртка. Оба опыта и последующие повторены успешно.
6. Модульные четыре файла прежней команды: 31 passed, 1.49 с. Штатный plank-run: 17 passed, 48.56 с (раннер 47.55 с), exit 0, включая D9/AC-7. Полный набор не запускался.
7. AST прежних функций/классов measure.py и трёх test_measure*.py совпадает с базой. git diff --check чист; карта регенерирована.

С3.2: интерфейс и маршрут команды Оператора, отказ роли и печать doc-commit сохранены. Инструкции ролей из миссии согласованы с реализацией; владельцы проверок не меняются. Гейты, SPEC, тесты, лимиты и тела узлов ТБ1а-2 не изменены. Откат — revert штатного checkpoint. Живой AC-8 итоговой версии остаётся Оператору; результаты старой версии ему не приписываются.

SHA-256 measure.py: 6a1060360c42c008fc663b54c10002b2d5c0794396b895580e12fccdf0d1d4f6.

## Возврат ANSWER-21: план проверки R14-F1
1. Воспроизвести матрицу четырёх зависимостей × пяти состояний с настоящими execute/run_queue/_save и подменой run_job до Git/reset.
2. Проверить возможность ограничения retry/rest без потери завершённых результатов, семантики отдельного retry и истории остановки группы. Исполнитель и тесты не менять.
3. При доказанной безопасности исправления выполнить прежние опыты, модульные проверки, планку и guard; иначе передать конкретный блокер через эскалацию по принципу целостности.

### Диагностический опыт ANSWER-21 (до исправления)
```python
from contextlib import ExitStack
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch
from orchestrator import measure as m
import dataclasses
REV='e'*40
IDS=tuple('tests/test_o.py::'+x for x in 'abcd')
def forbidden(*a,**k): raise AssertionError('real Git/reset forbidden')
class Window:
 taken_at=0; deadline=600
 def clock(self): return 0
 def close(self): pass
def windows(*a):
 while True: yield Window()
def rows(t,value=m.PASSED,cost=1):
 return [dict(kind='start',id=t),dict(kind='stage',id=t,stage='call',outcome=m.FAILED if value==m.TIMEOUT else value,timeout=value==m.TIMEOUT,duration=cost),dict(kind='stage',id=t,stage='teardown',outcome=m.PASSED,duration=0)]
def result(ids,value=m.PASSED,cost=1):
 rs=sum((rows(t,value,cost) for t in ids),[])
 return dict(m.job_status(ids,rs,False),records=rs,seconds=cost)
def snap(state):return {p.name:p.read_bytes() for p in state.iterdir() if p.suffix!='tmp'}
def obj(out):
 x=m._Measurement(SimpleNamespace(test_file='tests/test_o.py',wait_lock=0,procs=1,seeds=['s1']),Path('/unused'),REV,['tests/test_o.py'],out,{'revision':REV},[])
 x.mapping=dict(general_order_files=[]);return x


with TemporaryDirectory() as tmp, ExitStack() as st:
 root=Path(tmp)
 for target,name,value in [(m,'lock_windows',windows),(m,'make_copies',lambda *a:[root/'copy']),(m,'reset_copy',forbidden),(m.suite_hold,'limit_bound',lambda:600)]:
  st.enter_context(patch.object(target,name,value))
 for name in ('read','read_env','in_repo','git'):st.enter_context(patch.object(m.gitcmd,name,forbidden))
 for scope,mutation,rn in [('file',1,2),('others',1,2),('others',1,1),('others',m.CONTROL,1)]:
  for n,(old,new,done) in enumerate([(IDS[:2],IDS[1:2],False),(IDS[:3],IDS[::2][:2],False),(IDS[:3],IDS[::2][:2],True),(IDS[:2],IDS[2:3],False),(IDS[:2],IDS[:2],False)]):
   out=root/(scope+str(mutation)+str(rn)+str(n));calls=[]
   def cut(copy,rev,job,window):
    calls.append(job)
    if len(calls)>1:raise m.Interrupted(15)
    rs=(rows(IDS[0]) if done else [])+[dict(kind='start',id=IDS[1] if done else IDS[0])]
    return dict(m.job_status(job.ids,rs,True),records=rs)
   with patch.object(m,'run_job',cut):
    try:obj(out).execute(old,mutation,scope,'s1',rn,dict.fromkeys(IDS,1))
    except m.Interrupted:pass
   calls.clear()
   def run(copy,rev,job,window):
    calls.append(job);return result(job.ids)
   with patch.object(m,'run_job',run):
    obj(out).execute(new,mutation,scope,'s1',rn,dict.fromkeys(IDS,1))
   actual=[t.rsplit('::',1)[1] for j in calls for t in j.ids]
   print(scope,mutation,rn,n+1,actual)
   assert actual==[['a','b'],['a','b','c'],['b','c'],['a','b','c'],['a','b']][n]
```

## Результат шага ANSWER-21
Код HEAD 29bbdef6358020ee8e74b48644bc5e5007c2ea52; measure.py SHA-256 6a1060360c42c008fc663b54c10002b2d5c0794396b895580e12fccdf0d1d4f6. Перед записью документов штатный status подтвердил in_dev. Код, тесты и закрепление не менялись. Дополнительные тестовые функции не создавались; диагностический опыт выше разрешён ANSWER-21.

Опыт выполнен через python3 -c с timeout=60, exit 0. Утверждения в нём намеренно подтверждают наличие дефекта, а не успешную реализацию. На каждой из четырёх зависимостей фактические наборы: ab, abc, bc, abc, ab. Ожидаемые по ANSWER-21: b, ac, c, c, ab. Таким образом 16 случаев нарушают требование, четыре случая неизменного состава проходят. Исправление не выполнено; R14-F1 остаётся open. Это диагностический шаг, не закрытие причины возврата.

Технический блокер: selected в execute_batch:2067 допускает сохранённый CUT целиком; run_queue.apply:1308–1326 восстанавливает потомков по исходным id. Исключение родителя не является достаточной правкой: из входа очереди исчезнут подтверждённые исходы и последовательность группы. Передача потомков как самостоятельных обычных Job также не эквивалентна: run_queue.apply различает entry.retry; CUT отдельного retry окончателен и не входит в счётчик остановки группы. В интерфейсе Job этот признак не задаётся. Это не доказательство невозможности решения в командном слое, а конкретная причина, почему простая фильтрация небезопасна. Проекция сохранённой цепочки требует отдельно доказать происхождение результатов, сохранность отпечатков, прерывание и повторную смену состава. Такая реализация и доказательство в этом шаге не подготовлены.

Прежние успешные прогоны в истории PLAN относятся к своим версиям; новых прогонов модульных тестов и планки в этом шаге нет. Полный набор не запускался. Карта не регенерируется, поскольку Python-файлы не менялись. Новых прав, ослабления проверок или изменения ответственного за AC-8 не предлагается.

## Историческая эскалация ANSWER-21 (отвечена ANSWER-22)
- **Вопросы** — Продолжить устранение R14-F1 отдельным шагом разработчика в прежних границах ANSWER-21? Вариант А: продолжить разработку ограничения незавершённой цепочки с доказательством сохранности истории, без изменения исполнителя и тестов. Вариант Б: оставить задачу остановленной для разбора решения Оператором. Дефолт при молчании: Б, задача не готова. Нового мандата на изменение исполнителя не запрашиваю.
- **Контекст** — Диагностический опыт и конкретный технический блокер приведены выше; текущий код остаётся дефектным. Основание остановки — принцип целостности AGENTS.md: при отсутствии уверенности в безопасности изменения эскалировать. Это ограничение результата данного шага, не неоднозначность SPEC и не заявленная невозможность выполнить ANSWER-21.
- **Блокирует** — Сдачу ready и закрытие R14-F1: безопасная реализация ещё отсутствует. Замечание REVIEW не размечено fixed/rejected, поскольку возврата в review этим артефактом не заявляется.

## Работа по ANSWER-22
План: разделить сохранённую цепочку CUT на подтверждённую историю и производные задания незавершённой работы; отдельный retry восстанавливать через сохранённый CUT родителя. Привязку к исходным записям хранить вместе с описью и сверять на границах окон. Проверить смену состава, повтор и возврат id, timeout и прерывание; затем модульные файлы, планку и guard. Тесты и исполнитель не меняются.

### Опыт ANSWER-22: состав, повтор и возврат id
```python
from contextlib import ExitStack
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch
from orchestrator import measure as m
import dataclasses
REV='e'*40
IDS=tuple('tests/test_o.py::'+x for x in 'abcd')
def forbidden(*a,**k): raise AssertionError('real Git/reset forbidden')
class Window:
 taken_at=0; deadline=600
 def clock(self): return 0
 def close(self): pass
def windows(*a):
 while True: yield Window()
def rows(t,value=m.PASSED,cost=1):
 return [dict(kind='start',id=t),dict(kind='stage',id=t,stage='call',outcome=m.FAILED if value==m.TIMEOUT else value,timeout=value==m.TIMEOUT,duration=cost),dict(kind='stage',id=t,stage='teardown',outcome=m.PASSED,duration=0)]
def result(ids,value=m.PASSED,cost=1):
 rs=sum((rows(t,value,cost) for t in ids),[])
 return dict(m.job_status(ids,rs,False),records=rs,seconds=cost)
def snap(state):return {p.name:p.read_bytes() for p in state.iterdir() if p.suffix!='tmp'}
def obj(out):
 x=m._Measurement(SimpleNamespace(test_file='tests/test_o.py',wait_lock=0,procs=1,seeds=['s1']),Path('/unused'),REV,['tests/test_o.py'],out,{'revision':REV},[])
 x.mapping=dict(general_order_files=[]);return x


with TemporaryDirectory() as tmp, ExitStack() as st:
 root=Path(tmp)
 for target,name,value in [(m,'lock_windows',windows),(m,'make_copies',lambda *a:[root/'copy']),(m,'reset_copy',forbidden),(m.suite_hold,'limit_bound',lambda:600)]:
  st.enter_context(patch.object(target,name,value))
 for name in ('read','read_env','in_repo','git'):st.enter_context(patch.object(m.gitcmd,name,forbidden))
 for scope,mutation,rn in [('file',1,2),('others',1,2),('others',1,1),('others',m.CONTROL,1)]:
  for n,(old,new,done) in enumerate([(IDS[:2],IDS[1:2],False),(IDS[:3],IDS[::2][:2],False),(IDS[:3],IDS[::2][:2],True),(IDS[:2],IDS[2:3],False),(IDS[:2],IDS[:2],False)]):
   out=root/(scope+str(mutation)+str(rn)+str(n));calls=[]
   def cut(copy,rev,job,window):
    calls.append(job)
    if len(calls)>1:raise m.Interrupted(15)
    rs=(rows(IDS[0]) if done else [])+[dict(kind='start',id=IDS[1] if done else IDS[0])]
    return dict(m.job_status(job.ids,rs,True),records=rs)
   with patch.object(m,'run_job',cut):
    try:obj(out).execute(old,mutation,scope,'s1',rn,dict.fromkeys(IDS,1))
    except m.Interrupted:pass
   original={p:p.read_bytes() for p in (out/'jobs').glob('*') if p.name.endswith(('.status.json','.records.jsonl'))}
   calls.clear()
   def run(copy,rev,job,window):
    calls.append(job);return result(job.ids)
   with patch.object(m,'run_job',run):
    obj(out).execute(new,mutation,scope,'s1',rn,dict.fromkeys(IDS,1))
   actual=[t.rsplit('::',1)[1] for j in calls for t in j.ids]
   print(scope,mutation,rn,n+1,actual)
   assert actual==[['b'],['a','c'],['c'],['c'],['a','b']][n]

   with patch.object(m,'run_job',run):
    calls.clear()
    obj(out).execute(new,mutation,scope,'s1',rn,dict.fromkeys(IDS,1))
    assert not calls
    obj(out).execute(tuple(dict.fromkeys(old+new)),mutation,scope,'s1',rn,dict.fromkeys(IDS,1))
    actual=[t for j in calls for t in j.ids]
    assert actual==[t for t in old if t not in new and not (done and t==IDS[0])],actual
    calls.clear()
    obj(out).execute(tuple(dict.fromkeys(old+new)),mutation,scope,'s1',rn,dict.fromkeys(IDS,1))
    assert not calls
   assert all(p.read_bytes()==v for p,v in original.items())
```

### Опыт ANSWER-22: история timeout и отдельный retry
```python
from contextlib import ExitStack
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch
from orchestrator import measure as m
import dataclasses
REV='e'*40
IDS=tuple('tests/test_o.py::'+x for x in 'abcd')
def forbidden(*a,**k): raise AssertionError('real Git/reset forbidden')
class Window:
 taken_at=0; deadline=600
 def clock(self): return 0
 def close(self): pass
def windows(*a):
 while True: yield Window()
def rows(t,value=m.PASSED,cost=1):
 return [dict(kind='start',id=t),dict(kind='stage',id=t,stage='call',outcome=m.FAILED if value==m.TIMEOUT else value,timeout=value==m.TIMEOUT,duration=cost),dict(kind='stage',id=t,stage='teardown',outcome=m.PASSED,duration=0)]
def result(ids,value=m.PASSED,cost=1):
 rs=sum((rows(t,value,cost) for t in ids),[])
 return dict(m.job_status(ids,rs,False),records=rs,seconds=cost)
def snap(state):return {p.name:p.read_bytes() for p in state.iterdir() if p.suffix!='tmp'}
def obj(out):
 x=m._Measurement(SimpleNamespace(test_file='tests/test_o.py',wait_lock=0,procs=1,seeds=['s1']),Path('/unused'),REV,['tests/test_o.py'],out,{'revision':REV},[])
 x.mapping=dict(general_order_files=[]);return x



with TemporaryDirectory() as tmp, ExitStack() as st:
 root=Path(tmp)
 for target,name,value in [(m,'lock_windows',windows),(m,'make_copies',lambda *a:[root/'copy']),(m,'reset_copy',forbidden),(m.suite_hold,'limit_bound',lambda:600)]:
  st.enter_context(patch.object(target,name,value))
 for name in ('read','read_env','in_repo','git'):st.enter_context(patch.object(m.gitcmd,name,forbidden))
 for retry_cut in (False,True):
  out=root/str(retry_cut);calls=[]
  def initial(copy,rev,job,window):
   calls.append(job)
   if len(calls)>1:raise m.Interrupted(15)
   rs=rows(IDS[0],m.TIMEOUT)+[dict(kind='start',id=IDS[1])]
   return dict(m.job_status(job.ids,rs,True),records=rs)
  with patch.object(m,'run_job',initial):
   try:obj(out).execute(IDS,1,'file','s1',2,dict.fromkeys(IDS,1))
   except m.Interrupted:pass
  calls.clear()
  def run(copy,rev,job,window):
   calls.append(job)
   if job.ids==(IDS[1],):
    if retry_cut:
     rs=[dict(kind='start',id=IDS[1])]
     return dict(m.job_status(job.ids,rs,True),records=rs)
    return result(job.ids,m.TIMEOUT)
   return result(job.ids)
  with patch.object(m,'run_job',run):
   x=obj(out);x.execute((IDS[0],IDS[1],IDS[3]),1,'file','s1',2,dict.fromkeys(IDS,1))
   actual=[t for j in calls for t in j.ids]
   assert actual==([IDS[1],IDS[3]] if retry_cut else [IDS[1]]),actual
   calls.clear();obj(out).execute((IDS[0],IDS[1],IDS[3]),1,'file','s1',2,dict.fromkeys(IDS,1))
   assert not calls
  print('retry CUT / completed timeout',retry_cut,'OK')
```

### Опыт ANSWER-22: прерывание, готовый потомок и эталон очереди
```python
from contextlib import ExitStack
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch
from orchestrator import measure as m
import dataclasses
REV='e'*40
IDS=tuple('tests/test_o.py::'+x for x in 'abcd')
def forbidden(*a,**k): raise AssertionError('real Git/reset forbidden')
class Window:
 taken_at=0; deadline=600
 def clock(self): return 0
 def close(self): pass
def windows(*a):
 while True: yield Window()
def rows(t,value=m.PASSED,cost=1):
 return [dict(kind='start',id=t),dict(kind='stage',id=t,stage='call',outcome=m.FAILED if value==m.TIMEOUT else value,timeout=value==m.TIMEOUT,duration=cost),dict(kind='stage',id=t,stage='teardown',outcome=m.PASSED,duration=0)]
def result(ids,value=m.PASSED,cost=1):
 rs=sum((rows(t,value,cost) for t in ids),[])
 return dict(m.job_status(ids,rs,False),records=rs,seconds=cost)
def snap(state):return {p.name:p.read_bytes() for p in state.iterdir() if p.suffix!='tmp'}
def obj(out):
 x=m._Measurement(SimpleNamespace(test_file='tests/test_o.py',wait_lock=0,procs=1,seeds=['s1']),Path('/unused'),REV,['tests/test_o.py'],out,{'revision':REV},[])
 x.mapping=dict(general_order_files=[]);return x



with TemporaryDirectory() as tmp, ExitStack() as st:
 root=Path(tmp)
 for target,name,value in [(m,'lock_windows',windows),(m,'make_copies',lambda *a:[root/'copy']),(m,'reset_copy',forbidden),(m.suite_hold,'limit_bound',lambda:600)]:
  st.enter_context(patch.object(target,name,value))
 for name in ('read','read_env','in_repo','git'):st.enter_context(patch.object(m.gitcmd,name,forbidden))
 for completed_child in (False,True):
  out=root/str(completed_child);calls=[]
  def initial(copy,rev,job,window):
   calls.append(job)
   if len(calls)==1:
    rs=[dict(kind='start',id=IDS[0])]
    return dict(m.job_status(job.ids,rs,True),records=rs)
   if completed_child and len(calls)==2:return result(job.ids)
   raise m.Interrupted(15)
  with patch.object(m,'run_job',initial):
   try:obj(out).execute(IDS,1,'file','s1',2,dict.fromkeys(IDS,1))
   except m.Interrupted:pass
  original={p:p.read_bytes() for p in (out/'jobs').glob('*') if p.name.endswith(('.status.json','.records.jsonl'))}
  def interrupt(*a):raise m.Interrupted(15)
  selected=(IDS[0],IDS[2])
  with patch.object(m,'run_job',interrupt):
   try:obj(out).execute(selected,1,'file','s1',2,dict.fromkeys(IDS,1))
   except m.Interrupted:pass
  calls.clear()
  def run(copy,rev,job,window):calls.append(job);return result(job.ids)
  with patch.object(m,'run_job',run):
   obj(out).execute(selected,1,'file','s1',2,dict.fromkeys(IDS,1))
   assert [t for j in calls for t in j.ids]==([IDS[2]] if completed_child else list(selected))
   calls.clear();obj(out).execute(selected,1,'file','s1',2,dict.fromkeys(IDS,1));assert not calls
  assert all(p.read_bytes()==v for p,v in original.items())
 print('interruption / completed child OK')
 # Независимый эталон — штатная очередь с тем же CUT и всеми id.
 for retry_cut in (False,True):
  state=root/('reference'+str(retry_cut));state.mkdir();calls=[]
  job=m.Job(key='reference',paths=('tests/test_o.py',),ids=IDS,group='g',seed='s1',test_costs=dict.fromkeys(IDS,1))
  rs=rows(IDS[0],m.TIMEOUT)+[dict(kind='start',id=IDS[1])]
  m._save(state,REV,job,dict(m.job_status(IDS,rs,True),records=rs))
  def run(copy,rev,job,window):
   calls.append(job)
   if job.ids==(IDS[1],):
    if retry_cut:
     rs=[dict(kind='start',id=IDS[1])];return dict(m.job_status(job.ids,rs,True),records=rs)
    return result(job.ids,m.TIMEOUT)
   return result(job.ids)
  with patch.object(m,'run_job',run):
   batch=m.run_queue([job],[root/'copy'],REV,state,windows())
  assert [t for j in calls for t in j.ids]==([IDS[1],IDS[2],IDS[3]] if retry_cut else [IDS[1]])
  assert batch['results'][job.key]['tests'][IDS[1]]==m.TIMEOUT
 print('unchanged queue reference OK')
```

### Опыт ANSWER-22: происхождение на границах окна
```python
from contextlib import ExitStack
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch
from orchestrator import measure as m
import dataclasses
REV='e'*40
IDS=tuple('tests/test_o.py::'+x for x in 'abcd')
def forbidden(*a,**k): raise AssertionError('real Git/reset forbidden')
class Window:
 taken_at=0; deadline=600
 def clock(self): return 0
 def close(self): pass
def windows(*a):
 while True: yield Window()
def rows(t,value=m.PASSED,cost=1):
 return [dict(kind='start',id=t),dict(kind='stage',id=t,stage='call',outcome=m.FAILED if value==m.TIMEOUT else value,timeout=value==m.TIMEOUT,duration=cost),dict(kind='stage',id=t,stage='teardown',outcome=m.PASSED,duration=0)]
def result(ids,value=m.PASSED,cost=1):
 rs=sum((rows(t,value,cost) for t in ids),[])
 return dict(m.job_status(ids,rs,False),records=rs,seconds=cost)
def snap(state):return {p.name:p.read_bytes() for p in state.iterdir() if p.suffix!='tmp'}
def obj(out):
 x=m._Measurement(SimpleNamespace(test_file='tests/test_o.py',wait_lock=0,procs=1,seeds=['s1']),Path('/unused'),REV,['tests/test_o.py'],out,{'revision':REV},[])
 x.mapping=dict(general_order_files=[]);return x



with TemporaryDirectory() as tmp, ExitStack() as st:
 root=Path(tmp)
 for target,name,value in [(m,'lock_windows',windows),(m,'make_copies',lambda *a:[root/'copy']),(m,'reset_copy',forbidden),(m.suite_hold,'limit_bound',lambda:600)]:
  st.enter_context(patch.object(target,name,value))
 for name in ('read','read_env','in_repo','git'):st.enter_context(patch.object(m.gitcmd,name,forbidden))
 for boundary in ('open','close'):
  out=root/boundary;calls=[]
  def initial(copy,rev,job,window):
   calls.append(job)
   if len(calls)>1:raise m.Interrupted(15)
   rs=[dict(kind='start',id=IDS[0])];return dict(m.job_status(job.ids,rs,True),records=rs)
  with patch.object(m,'run_job',initial):
   try:obj(out).execute(IDS[:2],1,'file','s1',2,dict.fromkeys(IDS,1))
   except m.Interrupted:pass
  original=out/'jobs'/(calls[0].key+'.records.jsonl');calls.clear()
  def corrupt():original.write_text('{}\n')
  class ChangedWindow(Window):
   def close(self):
    if boundary=='close':corrupt()
  def changed_windows(*a):
   while True:
    if boundary=='open':corrupt()
    yield ChangedWindow()
  def run(copy,rev,job,window):calls.append(job);return result(job.ids)
  with patch.object(m,'lock_windows',changed_windows),patch.object(m,'run_job',run):
   try:obj(out).execute(IDS[1:2],1,'file','s1',2,dict.fromkeys(IDS,1))
   except ValueError as e:assert 'изменён результат' in str(e),str(e)
   else:raise AssertionError('changed source accepted')
  assert len(calls)==(0 if boundary=='open' else 1)
  assert original.read_text()=='{}\n'
 print('source reconciliation at open/close OK')
```

## Результат исправления ANSWER-22

R14-F1 исправлен в командном слое `_Measurement.project_history` и `execute_batch`. Исходный HEAD — 29bbdef6358020ee8e74b48644bc5e5007c2ea52, база — 890d1cae087a2910ffb4c17349dd2c9a23915ad8. Изменены только orchestrator/measure.py и генерируемая docs/codebase-map.md.

Сохранённая цепочка, содержащая исключённую незавершённую работу, разделяется в порядке исходной очереди на подтверждённые завершения, отдельный retry и остаток. Retry получает отдельную оболочку CUT с настоящими записями его start; штатная очередь сама восстанавливает признак retry. Готовые дочерние результаты учитываются до выбора работы. Неактуальные незавершённые части остаются в описи для возвращения id, но не поступают на исполнение. Завершённые исходы всей группы остаются в её историческом порядке.

Опись совместима со старым списком заданий при чтении. После проекции она содержит jobs, sources и seeds: определения исходных заданий с подтверждёнными результатами и начальные результаты производных заданий. Исходные status/records и отпечатки не изменяются. Синтетический успешный исход не создаётся: завершённая часть содержит реальные записи завершений, оболочка — реальную запись начала. Собственные ключи связаны с исходной цепочкой и единственным id повторной попытки. Все исходные основания и уже существующие проекции проверяются до записи пакета; затем они участвуют в проверках владения на границах окон и до выдачи результата. Начальные статусы проекций записываются до атомарного сохранения описи; прерывание до описи позволяет повторно построить те же определения, после описи — продолжить штатную очередь.

### Доказательства текущей реализации

Четыре самостоятельных блока ANSWER-22 выше выполнены через `python3 -c`, timeout=60, exit 0. Они используют временные каталоги, настоящий run_queue/_save/_saved; run_job подменён, Git/reset запрещены, настоящих pytest-процессов и копий нет.

- 20 переходов (четыре зависимости × пять вариантов) дают ожидаемые b/ac/c/c/ab. Повтор того же набора не вызывает run_job; возвращённые id исполняются однократно, затем снова ноль вызовов. Исходные status/records побайтно прежние.
- Повторный CUT отдельного retry даёт окончательный timeout, не увеличивающий счётчик остановки. Два завершённых timeout останавливают дальнейшую часть. Отдельный опыт неизменённой run_queue даёт те же решения; исключённый id в проекции не исполняется.
- Прерывание после построения проекции до retry безопасно возобновляется. Уже завершённый дочерний retry не исполняется второй раз. Проверены оба варианта, исходные байты сохранены.
- Изменение исходных записей при открытии окна вызывает отказ до run_job; при закрытии — до выдачи результата. Чужие изменённые байты не перезаписываются.
- Все 14 прежних блоков PLAN (ANSWER-10–20) прошли. Только в первом блоке применена ранее описанная адаптация собственной записи карты через obj.write_json. Диагностический блок ANSWER-21 с утверждением дефекта не засчитывается за зелёную проверку исправления. При пакетном повторе адаптация ошибочно затронула также блок 1; исходный блок 1 отдельно повторён без адаптации, exit 0 — это ошибка команды проверки, не дефект реализации.
- Модульные файлы: `python3 -m pytest tests/test_measure.py tests/test_measure_executor.py tests/test_measure_plug.py tests/test_01m5m0kqpv0fj9nsmdcq3xb76w_help_registry.py -p no:cacheprovider -p timeout -o timeout=120`: 31 passed, 1.45 с, exit 0 на итоговом коде.
- AST прежних функций/классов measure.py и трёх test_measure*.py совпадает с базой. Исполнитель, гейты, лимиты, SPEC, закреплённые тесты не менялись. Новых постоянных функций тестов нет: опыты разрешены ANSWER-22; выписка лока для дополнительных правок тестов не требуется.
- Карта регенерирована `python3 scripts/codebase_map.py`; `git diff --check` чист. Полный набор не запускался.

С3.2: прежнее ошибочное действие запускало старые незавершённые id; новое ограничивает запуск актуальным запросом по §6–7 SPEC. Интерфейс команды Оператора, отказ процессу роли, публикация только печатью doc-commit и ответственность за проверки сохранены (миссия, coding-standards «Тесты», SPEC AC-8/9). Инструкции ролей менять не требуется. Живой AC-8 итогового SHA остаётся сессии Оператора. Откат кода — revert checkpoint; каталоги с новой описью проекции следует продолжать этой версией, старый код формат объекта не читает. Данные исходных заданий сохраняются.

SHA-256 итогового measure.py: a473c97b43fb4eb7744a919812e4857e0ef2d5c59b3045ea51e2ddaec5f7d4fb.

Итоговая штатная планка после последних правок: `python3 /Users/al.sidorenko/projects/artel/orchestrator/artel.py plank-run 01MA7GDBPHA5AFBXNKGEHQ4E18` — 17 passed, 49.99 с (раннер 48.95 с), код 0. Выкладка штатно убрана. `python3 scripts/guard.py <абсолютный PLAN.md> <абсолютный REVIEW.md>` — GUARD: ок (2 файлов). R14-F1 размечен fixed; accepted оставлен ревьюверу. PLAN ready.

## Возврат ANSWER-23: план исправления
1. Проверить всю цепочку CUT при пересечении исторических частей, включая ещё не исполненные производные задания.
2. Считать занятыми как подтверждённые исходы потомков, так и работу, уже назначенную очереди; дополнения создавать только для незанятых id.
3. Выполнить пять воспроизведений через cmd_measure, четыре зависимости, прежние опыты, модульные файлы и планку. Сверить вызовы, исходы, ключи и байты.
Тесты и исполнитель не изменяются; новые постоянные проверки не добавляются по ANSWER-23.

## Опыт ANSWER-23: повторная смена состава через cmd_measure
```python
from contextlib import ExitStack
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch
from orchestrator import measure as m
import dataclasses
REV='e'*40
IDS=tuple('tests/test_o.py::'+x for x in 'abcd')
def forbidden(*a,**k): raise AssertionError('real Git/reset forbidden')
class Window:
 taken_at=0; deadline=600
 def clock(self): return 0
 def close(self): pass
def windows(*a):
 while True: yield Window()
def rows(t,value=m.PASSED,cost=1):
 return [dict(kind='start',id=t),dict(kind='stage',id=t,stage='call',outcome=m.FAILED if value==m.TIMEOUT else value,timeout=value==m.TIMEOUT,duration=cost),dict(kind='stage',id=t,stage='teardown',outcome=m.PASSED,duration=0)]
def result(ids,value=m.PASSED,cost=1):
 rs=sum((rows(t,value,cost) for t in ids),[])
 return dict(m.job_status(ids,rs,False),records=rs,seconds=cost)
def snap(state):return {p.name:p.read_bytes() for p in state.iterdir() if p.suffix!='tmp'}
def obj(out):
 x=m._Measurement(SimpleNamespace(test_file='tests/test_o.py',wait_lock=0,procs=1,seeds=['s1']),Path('/unused'),REV,['tests/test_o.py'],out,{'revision':REV},[])
 x.mapping=dict(general_order_files=[]);return x


import json, io
from contextlib import redirect_stdout, redirect_stderr
with TemporaryDirectory() as tmp, ExitStack() as st:
 root=Path(tmp)
 for target,name,value in [(m,'lock_windows',windows),(m,'make_copies',lambda *a:[root/'copy']),(m,'reset_copy',forbidden),(m.suite_hold,'limit_bound',lambda:600),(m.runner,'in_role_environment',lambda:False),(m.workspace,'repo',lambda *a:root)]:st.enter_context(patch.object(target,name,value))
 for name in ('read','read_env','in_repo','git'):st.enter_context(patch.object(m.gitcmd,name,forbidden))
 def read(clone,*a,**k):
  if a[0]=='ls-tree':return 'tests/test_o.py\n'
  if a[0]=='show':return 'def F(n):\n    return n\n'
  return REV+'\n'
 st.enter_context(patch.object(m,'_measure_read',read))
 for mode in ('main','passed','interrupted','timeout','nested'):
  ids=IDS[:3] if mode in ('main','nested') else IDS[:2]
  out=root/mode;phase=[0];calls=[];first=[]
  row=dict(outcome=m.PASSED,cost=1,processes=0,python_processes=0,functions=[['orchestrator/a.py','F']])
  mp=root/'map.json';mp.write_text(json.dumps(dict(revision=REV,seed='s1',tests=dict.fromkeys(ids,row),outside_tests={},outside_files={},general_order_files=[])))
  def run(copy,rev,j,w):
   calls.append(j)
   if j.group=='file-1-s1-1':
    first.append(j)
    failed=ids if phase[0]!=1 else (ids[1:] if mode=='nested' else ids[1:2])
    rs=sum((rows(t,m.FAILED if t in failed else m.PASSED) for t in j.ids),[])
    return dict(m.job_status(j.ids,rs,False),records=rs)
   if j.group=='file-1-s1-2':
    if phase[0]==0:
     if mode!='main' or '~retry' in j.key:raise m.Interrupted(15)
     rs=[dict(kind='start',id=ids[0])]
     return dict(m.job_status(j.ids,rs,True),records=rs)
    if phase[0]==1:
     if '~retry' not in j.key or mode=='timeout':
      rs=[dict(kind='start',id=j.ids[0])]
      return dict(m.job_status(j.ids,rs,True),records=rs)
     if mode=='interrupted':raise m.Interrupted(15)
    if phase[0]==2 and ids[1] in j.ids and mode!='interrupted':
     return result(j.ids,m.FAILED)
   return result(j.ids)
  argv=['tests/test_o.py','--map',str(mp),'--rev',REV,'--no-declared','--procs','1','--out',str(out)]
  with patch.object(m,'run_job',run),redirect_stdout(io.StringIO()),redirect_stderr(io.StringIO()):
   assert m.cmd_measure(argv)==143
   (out/'jobs'/(first[-1].key+'.status.json')).unlink()
   phase[0]=1;calls.clear()
   assert m.cmd_measure(argv)==(143 if mode=='interrupted' else 0)
   original={p:p.read_bytes() for p in (out/'jobs').iterdir() if p.name.endswith(('.status.json','.records.jsonl')) and not p.name.startswith(first[-1].key)}
   (out/'jobs'/(first[-1].key+'.status.json')).unlink()
   phase[0]=2;calls.clear()
   assert m.cmd_measure(argv)==0
   actual=[t for j in calls if j.group=='file-1-s1-2' for t in j.ids]
   expected=([ids[0],ids[2]] if mode=='main' else list(ids) if mode=='interrupted' else [ids[0]])
   assert sorted(actual)==sorted(expected) and len(actual)==len(set(actual)),(mode,actual,expected)
   assert all(p.read_bytes()==v for p,v in original.items())
   lines=(out/'outcomes.tsv').read_text().splitlines()
   names={line.split('\t')[0][2:]:line.split('\t')[1] for line in lines if line.startswith('# ')}
   outcomes=[line.split('\t') for line in lines if not line.startswith('# ')]
   actual_rows=[(names[r[4]],r[5]) for r in outcomes if r[:4]==['1','file','s1','2']]
   expected_rows=[(t,m.TIMEOUT if mode=='timeout' and t==ids[1] else m.PASSED) for t in ids]
   assert sorted(actual_rows)==sorted(expected_rows),(mode,actual_rows)
   report=(out/'outcomes.tsv').read_bytes();snapshot=snap(out/'jobs');keys=[j.key for j in calls if j.group=='file-1-s1-2']
   calls.clear();phase[0]=3
   assert m.cmd_measure(argv)==0 and not calls
   assert report==(out/'outcomes.tsv').read_bytes() and snapshot==snap(out/'jobs')
  print(mode,actual,keys,'OK')
```

## Опыт ANSWER-23: четыре зависимости × пять вариантов
```python
from contextlib import ExitStack
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch
from orchestrator import measure as m
import dataclasses
REV='e'*40
IDS=tuple('tests/test_o.py::'+x for x in 'abcd')
def forbidden(*a,**k): raise AssertionError('real Git/reset forbidden')
class Window:
 taken_at=0; deadline=600
 def clock(self): return 0
 def close(self): pass
def windows(*a):
 while True: yield Window()
def rows(t,value=m.PASSED,cost=1):
 return [dict(kind='start',id=t),dict(kind='stage',id=t,stage='call',outcome=m.FAILED if value==m.TIMEOUT else value,timeout=value==m.TIMEOUT,duration=cost),dict(kind='stage',id=t,stage='teardown',outcome=m.PASSED,duration=0)]
def result(ids,value=m.PASSED,cost=1):
 rs=sum((rows(t,value,cost) for t in ids),[])
 return dict(m.job_status(ids,rs,False),records=rs,seconds=cost)
def snap(state):return {p.name:p.read_bytes() for p in state.iterdir() if p.suffix!='tmp'}
def obj(out):
 x=m._Measurement(SimpleNamespace(test_file='tests/test_o.py',wait_lock=0,procs=1,seeds=['s1']),Path('/unused'),REV,['tests/test_o.py'],out,{'revision':REV},[])
 x.mapping=dict(general_order_files=[]);return x


with TemporaryDirectory() as tmp, ExitStack() as st:
 root=Path(tmp)
 for target,name,value in [(m,'lock_windows',windows),(m,'make_copies',lambda *a:[root/'copy']),(m,'reset_copy',forbidden),(m.suite_hold,'limit_bound',lambda:600)]:st.enter_context(patch.object(target,name,value))
 for name in ('read','read_env','in_repo','git'):st.enter_context(patch.object(m.gitcmd,name,forbidden))
 for scope,mutation,rn in [('file',1,2),('others',1,2),('others',1,1),('others',m.CONTROL,1)]:
  for mode in ('main','passed','interrupted','timeout','nested'):
   ids=IDS[:3] if mode in ('main','nested') else IDS[:2]
   out=root/(scope+str(mutation)+str(rn)+mode);phase=[0];calls=[]
   def run(copy,rev,j,w):
    calls.append(j)
    if phase[0]==0:
     if mode!='main' or '~retry' in j.key:raise m.Interrupted(15)
     rs=[dict(kind='start',id=ids[0])];return dict(m.job_status(j.ids,rs,True),records=rs)
    if phase[0]==1:
     if '~retry' not in j.key or mode=='timeout':
      rs=[dict(kind='start',id=j.ids[0])];return dict(m.job_status(j.ids,rs,True),records=rs)
     if mode=='interrupted':raise m.Interrupted(15)
    return result(j.ids)
   def execute(selected):return obj(out).execute(selected,mutation,scope,'s1',rn,dict.fromkeys(ids,1))
   with patch.object(m,'run_job',run):
    try:execute(ids)
    except m.Interrupted:pass
    else:raise AssertionError('initial interruption missing')
    phase[0]=1
    try:execute(ids[1:] if mode=='nested' else ids[1:2])
    except m.Interrupted:assert mode=='interrupted'
    original={p:p.read_bytes() for p in (out/'jobs').iterdir() if p.name.endswith(('.status.json','.records.jsonl'))}
    phase[0]=2;calls.clear();execute(ids)
    actual=[t for j in calls for t in j.ids]
    expected=[ids[0],ids[2]] if mode=='main' else list(ids) if mode=='interrupted' else [ids[0]]
    assert sorted(actual)==sorted(expected) and len(actual)==len(set(actual)),(scope,mode,actual)
    assert all(p.read_bytes()==v for p,v in original.items())
    calls.clear();execute(ids);assert not calls
   print(scope,mutation,rn,mode,'OK')
```

## Результат исправления ANSWER-23

Исполнитель — developer. Исходный HEAD 66b1f1c30c3f075a48856446b889e6d8c80bffbd, база 890d1cae087a2910ffb4c17349dd2c9a23915ad8. Итоговый SHA-256 orchestrator/measure.py: 54ae66b558c5740cb52d79e1745ce876a64d14cca41f858289d99fe1a64928ae. Изменены командный слой measure.py и регенерируемая карта; тесты, исполнитель ТБ1а-2, лимиты и гейты не менялись.

В execute_batch CUT резервирует все id, которые очередь восстановит из цепочки: завершённые результаты потомков и ещё не запущенную работу. Поэтому старые части не перекрывают retry/rest нового состава. project_history проверяет пересечение незавершённой части с подтверждённой другой частью и отделяет её до исполнения. Результат без записей не считается занятой работой: его законные продолжения и история остановки сохраняются. Исходные отпечатки, записи и проверки происхождения на границах окон остаются прежними.

Доказательства (через python3 -c, каждый блок с timeout=60):

- Новый блок cmd_measure: все пять вариантов exit 0; на третьем вызове main исполняет a,c; passed — a; interrupted — b,a по одному разу; timeout — a; nested — a. В TSV ровно один исход на актуальный id, passed либо окончательный timeout для b; готовый b не вызывается. Статусы и records предыдущих повторов побайтно сохранены. Четвёртый вызов без работ, TSV и весь каталог jobs неизменны. Ключи исполненных частей печатает воспроизводимый блок выше.
- Матрица четырёх зависимостей × пять вариантов: 20 случаев проходят, старые байты сохранены, повтор без работы. Настоящие очередь и сохранение, подменённый run_job, Git/reset запрещены, настоящего pytest внутри опытов нет.
- Все 18 прежних исполняемых блоков PLAN прошли: 0–13 и 15–18 в порядке Python-блоков документа (нумерация от нуля). Блок 14 — историческая демонстрация дефекта ANSWER-21, не положительная проверка. Только блок 0 адаптирован ранее описанной заменой m._measure_write(out/'map.json', на obj.write_json(out/'map.json', для учёта собственной записи карты. Сохранены JOB_NO_RECORDS, отдельный retry CUT, история остановки, возврат состава, четыре зависимости, прежние форматы описи и проверки границ окон.
- Проверка различимости: в отдельном процессе методы project_history/execute_batch восстановлены в памяти из HEAD через AST; новый блок cmd_measure падает на основном варианте с фактическими a,b,c вместо a,c. Рабочий файл не менялся.
- Первый вариант исправления чрезмерно резервировал id JOB_NO_RECORDS и менял историю продолжений: блоки 3/4 выявили это. Итоговый вариант проверен повтором всех указанных блоков, оба проходят; падения не скрыты правкой ожиданий.
- Модули: python3 -m pytest tests/test_measure.py tests/test_measure_executor.py tests/test_measure_plug.py tests/test_01m5m0kqpv0fj9nsmdcq3xb76w_help_registry.py -p no:cacheprovider -p timeout -o timeout=120 — 31 passed, 1.51 с.
- Штатный plank-run 01MA7GDBPHA5AFBXNKGEHQ4E18 — 17 passed, 48.08 с (раннер 47.19 с), exit 0, выкладка убрана штатно.
- AST всех прежних функций и классов measure.py и трёх test_measure*.py совпадает с базой. Карта регенерирована; git diff --check чист. Полный набор не запускался.

С3.2: меняется внутренний отбор работы, сохраняя интерфейс команды Оператора и прежние маршруты роли. Ошибочное повторное исполнение готового id заменено зачётом сохранённого исхода, как требует SPEC §6–7. Ответственность из миссии/coding-standards «Тесты» и SPEC AC-8/9 сохранена; инструкции менять не требуется. Новых постоянных тестов нет по ANSWER-23; отдельная выписка лока не требуется без правок проверок. Откат — revert автокоммита; формат описи не меняется этим инкрементом. Живой AC-8 итоговой версии выполняет сессия Оператора; прежние результаты за него не выдаются.
