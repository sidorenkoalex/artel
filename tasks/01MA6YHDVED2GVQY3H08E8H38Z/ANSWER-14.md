---
task: 01MA6YHDVED2GVQY3H08E8H38Z
type: answer
author_role: operator
status: ready
schema_version: 2
---

# ANSWER-14: ответ Оператора

## Ответы

С2.1 выполнен. Вердикт по 18c278ca отрицательный. Ready преждевременен. Устранить воспроизведённое зависание обработки сигнала в рабочей _drive_in_clone в разрешённых зонах подготовки П1, без правки тестов и лимитов. Обязательные остановка, уборка и однократный учёт недостижимы в этом случае. Обновить соответствующую карту. Штатно запросить свежую проверку С2.1 после исправления, включая два различающих опыта ниже и весь комплект текущей версии. Решения по AC-8 не подменять. Зоны, бюджеты, PLAN и мандаты не расширяются.

Итог общего запуска на НОВОМ комплекте 95 passed, 1 failed, 11 subtests passed. Только test_ac1_sigterm_cleans_clone_origin_and_both_process_groups, зерно 1057193716, на строке 165 истёк child.communicate(timeout=20) после действительного SIGTERM. Четыре plank-run прошли 21/11/1/1, AC-3 и AC-7 исправны. Стек первого зависания не сохранён. Не приписываем ему конкретную причину по одному симптому. Отдельный управляемый опыт, однако, доказывает воспроизводимый дефект рабочего пути на той же версии.

Изолированная копия 18c278ca без внешнего origin, временный HOME, Python 3.13.12 macOS, внешняя группа и 180 с, запуск python3 -u wait-probe.py 18c278ca151e59a779ed605324618ac9c6f09f12. Только в памяти своего стенда синхронизировали доставку одного настоящего SIGTERM со строкой ожидания владельца. Длительность ожидания и проверки исходного теста сохранены. Код 0 самой диагностики означает завершение двух опытов, внутри один успешный контроль и один TimeoutExpired. При сигнале после освобождения блокировки на subprocess.py:2075 проверка проходит. При сигнале между захватом и защищённой секцией на :2065 спустя 12 с владелец завис в повторном proc.wait на canary.py:2637 → subprocess.py:2082. По ps владелец 86664 и suite 86676 ещё живы, drive 86678 в состоянии Z при своём PGID. После уборки ни одного из этих процессов и групп не осталось. Источник опыта прилагаю. Предыдущая наладка опыта не дошла до сигнала из-за подмены Popen стендом, в зачёт не идёт.

Решение выбирать разработчику. Не использовать внутренности Popen в рабочем коде, не переносить готовность имитатора, не менять тестовую задержку или условия живости. Проверить возможность откладывать прерывание только на ограниченный отрезок ожидания с доставкой снаружи критической секции, сохраняя общий абсолютный срок, wait(0), обработку игнорируемых сигналов, отсутствие pid у прежних имитаторов, все обязательства SPEC и ограничения тестов. Не откладывать сигнал на весь срок ведения. Различающий опыт — только диагностика конкретной версии Python, не новая постоянная зависимость тестов от строк stdlib.

~~~text
code 18c278ca151e59a779ed605324618ac9c6f09f12 3.13.12 (main, Apr  8 2026, 16:40:13) [Clang 16.0.0 (clang-1600.0.26.6)]
зерно: 171139008
sending 15 86500
line 2075 ok True errors [] failures 0
signal point 2075 locked False pid 86500 drive 86514

зерно: 996420276
sending 15 86664
line 2065 ok False errors [True] failures 0
subprocess.TimeoutExpired: Command '['/Users/al.sidorenko/projects/artel/.artel/venv/bin/python3', '-c', '\nimport json, os, select, signal, subprocess, sys\nfrom pathlib
signal point 2065 locked True pid 86664 drive 86678
Timeout (0:00:12)!
Thread 0x00000001edd521c0 (most recent call first):
  File "/Users/al.sidorenko/.pyenv/versions/3.13.12/lib/python3.13/subprocess.py", line 2082 in _wait
  File "/Users/al.sidorenko/.pyenv/versions/3.13.12/lib/python3.13/subprocess.py", line 1280 in wait
  File "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/manual-gate-kbj3n3w0/tree/orchestrator/canary.py", line 2637 in _drive_in_clone
  File "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/manual-gate-kbj3n3w0/tree/orchestrator/canary.py", line 2487 in _run_task_in_ephemeral_clone
  File "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/manual-gate-kbj3n3w0/tree/orchestrator/canary.py", line 2905 in _run_one_task
  File "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/manual-gate-kbj3n3w0/tree/orchestrator/canary.py", line 3625 in cmd_canary
  File "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/manual-gate-kbj3n3w0/tree/orchestrator/artel.py", line 1879 in _cmd_canary
  File "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/manual-gate-kbj3n3w0/tree/orchestrator/artel.py", line 2924 in <lambda>
  File "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/manual-gate-kbj3n3w0/tree/orchestrator/artel.py", line 3001 in _run_without_role_git
  File "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/manual-gate-kbj3n3w0/tree/orchestrator/artel.py", line 2989 in main
  File "<string>", line 72 in <module>

~~~
~~~python
"""Два момента отправки SIGTERM тестовому владельцу, однократный опыт на каждом."""
import os,sys,signal,time,subprocess as sp,unittest,inspect
from pathlib import Path
sys.path.insert(0,os.getcwd())
from tests import test_01m4axpy1py4ps1yafamd47vby_canary_lifecycle as m
assert sp.check_output(['git','rev-parse','HEAD'],text=True).strip()==sys.argv[1]
assert sys.version_info[:3]==(3,13,12)
assert not sp.check_output(['git','status','--porcelain'])
print('code',sys.argv[1],sys.version,flush=True)
injection="""
import faulthandler, time
_probe_file = open(os.environ['TRACE_FILE'], 'w')
faulthandler.dump_traceback_later(12, file=_probe_file)
def _probe(frame, event, value):
    if frame.f_code.co_filename != subprocess.__file__ or frame.f_code.co_name != '_wait':
        return None
    if event=='line' and frame.f_lineno==int(os.environ['PROBE_LINE']) and (frame.f_locals.get('timeout') or 0)>7200:
        sys.settrace(None)
        proc=frame.f_locals['self']
        print('signal point',frame.f_lineno, 'locked',proc._waitpid_lock.locked(),'pid',os.getpid(),'drive',proc.pid,file=_probe_file,flush=True)
        Path(os.environ['TRACE_READY']).write_text(str(os.getpid()))
        time.sleep(3)
    return _probe
sys.settrace(_probe)
"""
m._CHILD=m._CHILD.replace('    artel.main()',injection.replace('\n','\n    ')+'artel.main()')
original=os.kill
for line in (2075,2065):
 stem=Path(os.environ['HOME'])/str(line)
 ready=stem.with_suffix('.ready'); record=stem.with_suffix('.txt')
 os.environ.update(PROBE_LINE=str(line),TRACE_READY=str(ready),TRACE_FILE=str(record))
 def deliver(pid,sig):
  if sig==signal.SIGTERM:
   end=time.monotonic()+5
   while not ready.exists() and time.monotonic()<end:time.sleep(.005)
   assert ready.read_text()==str(pid)
   print('sending',sig,pid,flush=True)
  return original(pid,sig)
 os.kill=deliver
 case=m.CanaryLifecycleTest('test_ac1_sigterm_cleans_clone_origin_and_both_process_groups')
 res=unittest.TestResult()
 try:case.run(res)
 finally:os.kill=original
 print('line',line,'ok',res.wasSuccessful(),'errors',[('TimeoutExpired' in t) for _,t in res.errors], 'failures',len(res.failures),flush=True)
 if res.failures:print(res.failures[0][1][-650:])
 if res.errors:print(res.errors[0][1].splitlines()[-1][:170])
 print(record.read_text()[:1600] if record.exists() else 'no stack',flush=True)
 assert ready.exists()
 assert not sp.check_output(['git','status','--porcelain'])
~~~

Вариант А. Уполномоченная сессия выполнила С2.1. Актуальный код 18c278ca151e59a779ed605324618ac9c6f09f12, дерево e9394b2a719bb59ab91626f2fbe22acb72596c42, документы и новый лок ca0c078bbe5712e462c88398f071e332e692c7b7, пин 533f26e604cbcb618f385f0c410ecb98dd14c4ce. Использовать новый комплект при подготовке PLAN и фактической сверке REVIEW.

Первый прогон на 8c54b7dcccf32d09e2435a8debc5370e8961b0e9, дерево eb12216c6a55551eab99adef9916ef3a3c0552dc, документы cd42855dd629687dd26e9046d68c6623257707a8, лок 50b621c4c3deff58233f44fde90075c788a4be6e. На том срезе совпали 47 из 47 сумм developer-answer13-sha256.txt, SHA256 c5fbc739b0d1f6cd4a275d641292aa8ba2d7979d28c678ef4bbd3b2881192209. Исходный дифф от 6f0f70914037608e6159abc1a5074303c2bcad5e соответствует developer-answer13-code.diff. Именно на том комплекте были два отказа. В общем запуске 95 passed, 1 failed, 11 subtests passed. На test_signal_row_matrix.py через plank-run 10 passed, 1 failed. В обоих случаях один стенд AC-3. Дочерний doctor до поиска F3 завершился с SIGSEGV при закрытии унаследованного SQLite, _doctor_process → doctor/cli.py:318 → store.py:407,399. TimeoutError барьера был следствием. Точную внутреннюю причину падения библиотеки стек не устанавливает. Остальные три файла прошли 21/1/1. Уборка завершилась, копия удалена. Результаты первого прогона не использованы для зачёта.

По отдельному разрешению Оператора через обычный amend-tests на этом же коде исправлен только стенд AC-3. Два свежих процесса получают пути одной тестовой копии и БД. Независимая проверка сохранила все 47 прежних assert, добавлены три на принадлежность путей. Сохранены AC-7, команды, барьеры, группы, ограничения времени, полная уборка и все рабочие модули. Пометка AC-8 продублирована дословно из markers.py:10 в test_ac8_manual.py с единственным обязательным заголовком группы. В тестовой копии попытка без пометки отвергнута на трассируемости, без заголовка отвергнута на группе. Никаких исключений из проверок, AC-8 подтверждать содержательно и независимо по review-evidence.txt.

Из старых 47 хешей в итоговом комплекте остаются 44. Изменения только tests/test_canary_cleanup_contract.py и две автоматически пересчитанные строки в двух перечнях — AC-3 и код стенда вне методов. Добавлен test_ac8_manual.py. Список из 48 записей SHA256 ced93e74adabffa035d94994691c35d39b0a9d1babab600ee0142d04209cc91e. Сверен полностью. Не переносить доказательства на изменённый комплект без сверки.

~~~text
4787b8176ad9d0a0d54279fa1d97a4d8424171b0afd9df4dda20600acaed5092  code/orchestrator/canary.py
86c5bc573aa9c556341c136ba5666373eefdea854de11ce53c347dcee4d7a938  code/orchestrator/doctor/orphans.py
110d23586c658cea4bb761db3b35a3f268a079ae7ca3fe87dfbbfedbd833dbf4  code/docs/codebase-map.md
27627f412b727e007acc1c66bab182a36be209875f62ba0655d515f573942912  code/tests/test_canary_cleanup_contract.py
27ca0a02e819a5555593127fdb3d369c073fc0c40490afbf14882dffc31d9b88  code/tests/test_01m583rm59dhdrdh877aeravmd_early_signal.py
2760c26a73ed1ca6e5b985eb106dd49bbbe5fdd3ed09b6c3a6a58c75d136d390  code/tests/test_01m4axpy1py4ps1yafamd47vby_canary_lifecycle.py
8d39b3fcde61d2a107dfdd7cfae774291ff4bc379d1d36dff38394f8b119b431  code/tests/test_01m3v4zpb6hfdj36mtdaqg5vnt_canary_profile.py
641ac03fb6affc8246b45a0715bafff2289b87916ac06b7cf24dd1865ccf458e  code/tests/test_canary_drive.py
eb00cc7a1da43548e6e984902a77648ccfa3e4cfa27be55d4ab55e940b6c3b17  code/tests/test_canary_parallel.py
0b62d4e19d08b866230e87c73c32098bd58e47c3a7e1b9e07345717059692311  code/tests/test_01m4beg0003ch0qa1gy0pxat03_clone_marker.py
45212127c46adfb045a8d331185721176d440ee790fb470a4f72af162b7a60db  code/tests/test_canary_doctor_owner.py
9d2569dfc535ba58fc796913e88d5dbb0e28d0184754f35295dd1e33eacecad4  code/tests/test_01m4axpy1py4ps1yafamd47vby_canary_doctor.py
ebad56f99854104552412787d5031405f7ec819458d65589db8a3a63c1e08bc8  code/tests/test_01m4g8mnepecnx1tcedw4t4rpx_origin_sweep.py
da002c8fc44734914c7b2ed1c90d72501ebd9dcfbc39e74d3737bc54a2bd3795  acceptance_tests/_history.py
8102c49b0a7fd7975d5bb810df927150d59d3df40459d0cd0048e46c522ad742  acceptance_tests/_legacy_entry.py
a50c0cb00670a02476e1a84681e768fd724ebba26e38ea503cf67fa9ff149bee  acceptance_tests/_preserved.py
6714baebdb36a708baa86dec354718409ea2793f1527b6001d29c848c21e3011  acceptance_tests/completion-answer8.txt
f26fdc63a5c7d508a5a923c59933725072d5010612dac8afcec8827949368772  acceptance_tests/handoff-sha256.txt
43e4b0d9b3060bab5ecc6329ed8b4ec2d2f51e5cf3a8f9920448257c034880af  acceptance_tests/handoff.txt
e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855  acceptance_tests/long_lived.sha256.txt
7831aa6a51257314c9ac4f92066c04debce2d5d1cf08d989b6379e97763b6a31  acceptance_tests/long_lived_functions.sha256.txt
e1cb5cc37c72c0358edce23c5c04acc6712fd8f0bcbf11e37f2b8d73f9bea6a9  acceptance_tests/long_lived_module_code.sha256.txt
f3a5cd5162938db48fca7aaedaa9cc38f58e9a300ac13eea4f67edcf182d70df  acceptance_tests/markers.py
013cfeb16c0a4cd2f4d9363f854974514c17a1757f56b5412ea5fa63c6286c4a  acceptance_tests/preflight-answer8.txt
c87938f5b26b24a43b487dcceb7586f61d174193381733307ecccbff5098822e  acceptance_tests/preflight.txt
948662563ebb8ab798c66296e206f9d138e6a3642158df2e1adf1a877827b1db  acceptance_tests/red-ac5.txt
7e9204b2d32eba41715421065dbad1e77a6d20a5a6180782bc1c935cd9a63006  acceptance_tests/red-answer7-ac5.txt
fe0cbc73e5652f68dfb4c67e68538ec9d546594343abf030e8e46085f2611a83  acceptance_tests/red-answer7-ac6.txt
3e6c4e4dee1be89fedc2335f98618223eb2865181495c910a3cb543e282e4004  acceptance_tests/red-answer8-ac5.txt
30e8fed1fec51215aa605b7847dd564346190a5e371dab105aa8eee7f6b944ac  acceptance_tests/red-answer8-ac6.txt
40c9e4e6ac159e6831f324f6f710f5c89b075ad6ae79f7497823a25680c48e95  acceptance_tests/red-results.txt
9e12dff6c245d339dd7807142787d4623848df0ce7493da1abf456fb11fd89ba  acceptance_tests/review-evidence.txt
eec4174d9cc158316883d3ab95ce558c54a5d186fe176550cb21176b0146e5d2  acceptance_tests/test_historical_adaptation.py
fb59b5f8f5e17da87de634c200c8a889b209778af4cccabd9d4c0051840a16c8  acceptance_tests/test_legacy_compatibility.py
d1f85161b0bb60d1c5576b7627d0f866bde6fd92f12b7bf55ed5e0099a8b5e4b  acceptance_tests/test_signal_row_matrix.py
6f856d8bf060a136d1051223876278e40d5c902cc1228bda7f04ed5e58a589ec  acceptance_tests/test_timeout_expectation.py
b990d4695e5f61646d747fe3ef1635c40eaf80c5fb3632a1f4ceeffdb95d0e2a  acceptance_tests/validation-ac4.txt
4dd2f5afd4861f97b600a516b883013a142f397c18f6e33430028f7b49a9016b  acceptance_tests/validation-answer7-static.txt
f9e5dbfafe576b78e38b4b0c7df84866552412894da57230ab4b4773e6e6f075  acceptance_tests/validation-evidence.txt
308559c11be13eabd2d09c8a455d9ede9ec6bb490c5d6d16cfc75f1b1989a397  acceptance_tests/validation-stub.txt
bd7c2d1ed5ba0897927f9108c977be37ee0936dc89ec8450cd340875bd574c0b  docs/developer-answer13-code.diff
79e84d86886bbe4dd3664bb33f9c83e98fd817f50203a4401d01e92781741948  docs/developer-answer13-probes.txt
79f422302ba53c1cfd0dd99f6fc02a629b00448ca66a78ff08b1ea45d2c17804  docs/developer-review-probes.txt
89ffb21453b952476b9075eb542ec025ec0ad86440ac238eaa8ecd0b382af12f  docs/developer-answer13-probes-output.txt
a85f67a7ed818f2fe8d29b8d52f3626f770baa0b87aff58f62ebc0c69cf9df8a  docs/developer-answer13-regression-output.txt
97d452c6c61e2e4e1656e39fe43ab9b19829edb6ef9b733eb551ff25f38cabde  docs/developer-answer13-lock-check.txt
404337bf9f30552f62aa85bab990a9f1962ed57186a0c4a0d5d4a3216ea0ccc3  docs/developer-answer13-checks.txt
7a410e809033f8d903b4a731a2cf1f14adc43a5a6949a720a3b6e9475b07a89e  acceptance_tests/test_ac8_manual.py
~~~

## Матрица неослабления

Подготовка П1, 19.12.2026. Независимая проверка по коду 8c54b7dcccf32d09e2435a8debc5370e8961b0e9, документам cd42855dd629687dd26e9046d68c6623257707a8, SHA‑256 кандидата 27627f412b727e007acc1c66bab182a36be209875f62ba0655d515f573942912. T означает tests/test_canary_cleanup_contract.py, M означает acceptance_tests/test_signal_row_matrix.py, S означает tests/sandbox.py.

| Что меняется | Какое свойство сейчас держит | Остаётся ли свойство после изменения | Чем покрыто после | Решение |
|---|---|---|---|---|
| Запуск | Отдельные процессы и два канала T:454–456,471–480 | Да, spawn без унаследованной SQLite | T:490–493,508–517 | ок |
| Передача настроек | Общий корень real_git T:421–426 | Да, проверяется каждый путь | T:226–232,450–455,488–490 | ок |
| Путь к БД | Учёт в одной БД S:2256, T:392–398 | Да, отдельные соединения | T:227–231,421–427, M:138–146 | ок |
| Карта моделей | Тестовые ROLES и MODELS_LOCAL T:422 | Да | T:231,451,488–490 | ок |
| Секреты и роль | Подмена токена, изоляция роли и GitLab S:694–722 | Да | T:233–235,273,411 | ок |
| Домашний каталог | Временный пул и Path.home T:243,381,425–430 | Дополнительно изолированы HOME, XDG и настройки Git | T:272,410,454–468 | ок |
| Внешние команды | Пустые TARGETS у doctor T:241–245 | Дополнительно ограничен PATH процесса doctor | T:258–275 | ок |
| Временный каталог | Общий поиск и изоляция prune T:244,382,448 S:2243 | Да | T:232,235,273,411,480 | ок |
| Команда | Два задания в очереди T:394,412,429–436 | Да | T:423,441,461–468 | ок |
| Адреса | Настоящие клонирование и регистрация T:275–281,437–447 | Да | T:304–310,469–479,523–524 | ок |
| Поиск F3 | Три каталога до старта T:227–236,471–479 | Да | T:246–255,508–516 | ок |
| Канал A | Новый идентификатор, адреса, дескриптор T:326–333,450–453,483 | Да | T:355–362,482–485,520 | ок |
| Канал B | Изоляция от A, полное сообщение T:338–365,484–485 | Да | T:367–394,521–522 | ок |
| Решение F2 | Отсутствие подтверждения T:283–288,498–507 | Да | T:312–317,416,535–544 | ок |
| Таймаут | Два живых процесса и настоящий wait(0) T:388–394,482,488 | Да | T:417–423,519,525 | ок |
| Завершение | SystemExit(1) T:494 | Да | T:531 | ок |
| Очередь | Один запуск T:495 | Да | T:532 | ок |
| Учёт | Одна строка T:496 | Да | T:533 | ок |
| Вердикт | Запрет green T:497 | Да | T:534 | ок |
| Владелец | Оба PID и реальная смерть T:486–493 | Да | T:523–530 | ок |
| Ведущий | Остановлен до уборки T:509 | Да | T:546 | ок |
| Набор | Остановлен до уборки T:510 | Да | T:547 | ок |
| Возможная роль | Жива до и после T:511,530 | Да | T:548,567 | ок |
| Соседняя группа | Жива до и после T:511,530 | Да | T:548,567 | ок |
| Сохранение пары | После смерти и починки T:512,527 | Да | T:549,564 | ок |
| Диагностика | Два адреса, причина и журнал T:514–521 | Да | T:551–558 | ок |
| Старая выдача F3 | Реальная починка после смерти T:249,491–493,522–527 | Да | T:278,528–530,559–564 | ок |
| Каталог C | Удаление ложной регистрации T:443–447,528 | Да | T:475–479,565 | ок |
| Свежий поиск | Исключение пары T:254,529 | Да | T:283,566 | ок |
| Пределы | Барьер 25, команды 20, ожидания 10 и 5 с T:194–217,291,318,360,491,524,540 | Да | T:194–217,320,347,389,528,561,577 | ок |
| Группы | setsid и start_new_session T:222,266,292,296,303,357,465 | Да | T:241,295,321,325,332,386,502 | ок |
| Уборка | Снятие барьеров, killpg и закрытие T:204–217,372–377,406–409,531–543 | Да | T:204–217,401–406,435–438,568–580 | ок |
| AC-7 | Старые строки и одна новая M:126–146 | Да, вызов тот же | M:126–146 T:441,531–534 | ок |
| Остальные сигналы | Ранние сигналы и lifecycle M:20–123 | Без изменений | M:20–123 | ок |
| AC-1, AC-2 | Все входы T:27–191 | Без изменений | T:27–191 | ок |
| Рабочая логика | canary.py:1132–1178,1370–1408,3547–3610, doctor/orphans.py:145–227,257–268 | Без изменений | T:246–255,278,283,312–317,417–423,535–566 | ок |

Независимая сверка статическая. Сохранены 47 исходных assert, добавлены три на пути. В одноразовой копии итоговый AC-3 прошёл за 8,85 с. Этот опыт не измеряет частоту нестабильности.

Система macOS, Python 3.13.12, pytest 9.1.1. Изолированные временные копии Пульта и кода без внешнего origin, отдельные HOME и TMPDIR. Реальный ps; без модели или замены проверок. Только для чтения stdout готовых отчётов временный обработчик pytest_runtest_logreport в отдельном окружении. Внешний предел 600 с, штатный предел 120 с на тест, каждая команда в своей группе. После каждой команды ps без оставшихся участников, проверены чистота, ссылка и отсутствие выкладки. Копии с окружением удалены.
Ниже точные команды с абсолютными временными путями, группы и исходы. Отдельный запуск developer-review-probes.txt с проверенной суммой на том же коде в собственной копии без внешнего origin, отдельные HOME и TMPDIR, лимит 30 с. Его вывод ниже. Сохранены A и origin при ошибках и ином ROOT, реально удалена C, неоднозначные сообщения не разрешили удаление. Положительный контроль и ранняя уборка пройдены. Первый поиск в опытах с подменой rmtree фиксирует выбор, только строка real cleanup подтверждает удаление C. Условия AC-8 и независимое решение ревью остаются обязательными.

~~~text
LOCK ca0c078bbe5712e462c88398f071e332e692c7b7 ca0c078bbe5712e462c88398f071e332e692c7b7 18c278ca151e59a779ed605324618ac9c6f09f12 533f26e604cbcb618f385f0c410ecb98dd14c4ce
Verified 48 ced93e74adabffa035d94994691c35d39b0a9d1babab600ee0142d04209cc91e
CAPTURE sha256 7a16f3172548c3a8531cad0226e891eb6ba35a7b9859e36e53f8f3ad8dbc5aac
b"/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/ctrl/.artel/venv/bin/python3 ['artel_capture', 'xdist', 'xdist.looponfail', 'timeout']\n"
RUN /private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/ctrl/.artel/venv/bin/python3 -m pytest tests/test_canary_cleanup_contract.py tests/test_01m583rm59dhdrdh877aeravmd_early_signal.py tests/test_01m4axpy1py4ps1yafamd47vby_canary_lifecycle.py tests/test_01m3v4zpb6hfdj36mtdaqg5vnt_canary_profile.py -p no:cacheprovider -p timeout -o timeout=120 -q --tb=short
COMMAND PGID 75792 remaining []
RESULT 5-test_canary_cleanup_contract.py.log 1 
=========================== short test summary info ============================
FAILED tests/test_01m4axpy1py4ps1yafamd47vby_canary_lifecycle.py::CanaryLifecycleTest::test_ac1_sigterm_cleans_clone_origin_and_both_process_groups
1 failed, 95 passed, 11 subtests passed in 81.44s (0:01:21)

Related processes after test_canary_cleanup_contract.py []
RUN /private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/ctrl/.artel/venv/bin/python3 orchestrator/artel.py plank-run 01MA6YHDVED2GVQY3H08E8H38Z test_historical_adaptation.py
COMMAND PGID 80127 remaining []
RESULT 5-test_historical_adaptation.py.log 0 ============== 21 passed in 38.54s ==============================
==================== short test summary info ====================
==================== 21 passed in 37.95s ====================

[01MA6YHDVED2GVQY3H08E8H38Z] plank-run: итог pytest: 21 passed in 37.95s; код выхода pytest: 0

Related processes after test_historical_adaptation.py []
RUN /private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/ctrl/.artel/venv/bin/python3 orchestrator/artel.py plank-run 01MA6YHDVED2GVQY3H08E8H38Z test_signal_row_matrix.py
COMMAND PGID 82571 remaining []
RESULT 5-test_signal_row_matrix.py.log 0 ============== 11 passed in 34.96s ==============================
==================== short test summary info ====================
==================== 11 passed in 34.41s ====================

[01MA6YHDVED2GVQY3H08E8H38Z] plank-run: итог pytest: 11 passed in 34.41s; код выхода pytest: 0

Related processes after test_signal_row_matrix.py []
RUN /private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/ctrl/.artel/venv/bin/python3 orchestrator/artel.py plank-run 01MA6YHDVED2GVQY3H08E8H38Z test_legacy_compatibility.py
COMMAND PGID 84846 remaining []
RESULT 5-test_legacy_compatibility.py.log 0 =================== 1 passed in 1.52s ===============================
==================== short test summary info ====================
==================== 1 passed in 0.96s ====================

[01MA6YHDVED2GVQY3H08E8H38Z] plank-run: итог pytest: 1 passed in 0.96s; код выхода pytest: 0

Related processes after test_legacy_compatibility.py []
RUN /private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/ctrl/.artel/venv/bin/python3 orchestrator/artel.py plank-run 01MA6YHDVED2GVQY3H08E8H38Z test_timeout_expectation.py
COMMAND PGID 84919 remaining []
RESULT 5-test_timeout_expectation.py.log 0 ================= 1 passed in 13.64s ==============================
==================== short test summary info ====================
==================== 1 passed in 13.11s ====================

[01MA6YHDVED2GVQY3H08E8H38Z] plank-run: итог pytest: 1 passed in 13.11s; код выхода pytest: 0

Related processes after test_timeout_expectation.py []
DONE 5 1
Removed isolated copy True

python3 developer-review-probes.txt
verified 18c278ca151e59a779ed605324618ac9c6f09f12 /var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/manual-gate-9wp7_ref
  [FIX] временный каталог-сирота удалён: /private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/manual-gate-9wp7_ref/temp/developer-review-xctdupoa/tmp/artel-canary-C
{"case": "registered", "run_id": "681f7af655284257b866550230d1f8e8", "search": ["/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/manual-gate-9wp7_ref/temp/developer-review-xctdupoa/tmp/artel-canary-C"], "delete": ["/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/manual-gate-9wp7_ref/temp/developer-review-xctdupoa/tmp/artel-canary-C"]}
  [FIX] временный каталог-сирота удалён: /private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/manual-gate-9wp7_ref/temp/developer-review-xctdupoa/tmp/artel-canary-C
{"case": "other_ROOT", "run_id": "681f7af655284257b866550230d1f8e8", "search": ["/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/manual-gate-9wp7_ref/temp/developer-review-xctdupoa/tmp/artel-canary-C"], "delete": ["/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/manual-gate-9wp7_ref/temp/developer-review-xctdupoa/tmp/artel-canary-C"]}
  [FIX] временный каталог-сирота удалён: /private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/manual-gate-9wp7_ref/temp/developer-review-xctdupoa/tmp/artel-canary-C
{"case": "chmod:pult-A/.artel/canary-cleanup/681f7af655284257b866550230d1f8e8.json", "run_id": "681f7af655284257b866550230d1f8e8", "search": ["/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/manual-gate-9wp7_ref/temp/developer-review-xctdupoa/tmp/artel-canary-C"], "delete": ["/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/manual-gate-9wp7_ref/temp/developer-review-xctdupoa/tmp/artel-canary-C"]}
  [FIX] временный каталог-сирота удалён: /private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/manual-gate-9wp7_ref/temp/developer-review-xctdupoa/tmp/artel-canary-C
{"case": "chmod:pult-A/.artel/canary-cleanup", "run_id": "681f7af655284257b866550230d1f8e8", "search": ["/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/manual-gate-9wp7_ref/temp/developer-review-xctdupoa/tmp/artel-canary-C"], "delete": ["/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/manual-gate-9wp7_ref/temp/developer-review-xctdupoa/tmp/artel-canary-C"]}
  [WARN] регистрация безопасной уборки недостоверна: /private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/manual-gate-9wp7_ref/temp/developer-review-xctdupoa/tmp/.artel-cleanup-artel-canary-A.json; удаление запрещено: /private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/manual-gate-9wp7_ref/temp/developer-review-xctdupoa/tmp/artel-canary-A
  [WARN] регистрация безопасной уборки недостоверна: /private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/manual-gate-9wp7_ref/temp/developer-review-xctdupoa/tmp/.artel-cleanup-artel-canary-A.json; удаление запрещено: /private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/manual-gate-9wp7_ref/temp/developer-review-xctdupoa/tmp/artel-canary-A
  [FIX] временный каталог-сирота удалён: /private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/manual-gate-9wp7_ref/temp/developer-review-xctdupoa/tmp/artel-canary-C
{"case": "chmod:tmp/.artel-cleanup-artel-canary-A.json", "run_id": "681f7af655284257b866550230d1f8e8", "search": ["/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/manual-gate-9wp7_ref/temp/developer-review-xctdupoa/tmp/artel-canary-C"], "delete": ["/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/manual-gate-9wp7_ref/temp/developer-review-xctdupoa/tmp/artel-canary-C"]}
  [WARN] регистрация безопасной уборки недостоверна: /private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/manual-gate-9wp7_ref/temp/developer-review-xctdupoa/tmp/.artel-cleanup-artel-canary-A.json; удаление запрещено: /private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/manual-gate-9wp7_ref/temp/developer-review-xctdupoa/tmp/artel-canary-A
  [WARN] регистрация безопасной уборки недостоверна: /private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/manual-gate-9wp7_ref/temp/developer-review-xctdupoa/tmp/.artel-cleanup-artel-canary-A.json; удаление запрещено: /private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/manual-gate-9wp7_ref/temp/developer-review-xctdupoa/tmp/artel-canary-A
  [FIX] временный каталог-сирота удалён: /private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/manual-gate-9wp7_ref/temp/developer-review-xctdupoa/tmp/artel-canary-C
{"case": "malformed:.artel-cleanup-artel-canary-A.json:{", "run_id": "681f7af655284257b866550230d1f8e8", "search": ["/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/manual-gate-9wp7_ref/temp/developer-review-xctdupoa/tmp/artel-canary-C"], "delete": ["/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/manual-gate-9wp7_ref/temp/developer-review-xctdupoa/tmp/artel-canary-C"]}
  [WARN] регистрация безопасной уборки недостоверна: /private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/manual-gate-9wp7_ref/temp/developer-review-xctdupoa/tmp/.artel-cleanup-artel-canary-A.json; удаление запрещено: /private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/manual-gate-9wp7_ref/temp/developer-review-xctdupoa/tmp/artel-canary-A
  [WARN] регистрация безопасной уборки недостоверна: /private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/manual-gate-9wp7_ref/temp/developer-review-xctdupoa/tmp/.artel-cleanup-artel-canary-A.json; удаление запрещено: /private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/manual-gate-9wp7_ref/temp/developer-review-xctdupoa/tmp/artel-canary-A
  [FIX] временный каталог-сирота удалён: /private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/manual-gate-9wp7_ref/temp/developer-review-xctdupoa/tmp/artel-canary-C
{"case": "malformed:.artel-cleanup-artel-canary-A.json:{}", "run_id": "681f7af655284257b866550230d1f8e8", "search": ["/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/manual-gate-9wp7_ref/temp/developer-review-xctdupoa/tmp/artel-canary-C"], "delete": ["/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/manual-gate-9wp7_ref/temp/developer-review-xctdupoa/tmp/artel-canary-C"]}
  [WARN] регистрация безопасной уборки недостоверна: /private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/manual-gate-9wp7_ref/temp/developer-review-xctdupoa/tmp/.artel-cleanup-artel-canary-A.json; удаление запрещено: /private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/manual-gate-9wp7_ref/temp/developer-review-xctdupoa/tmp/artel-canary-A
  [WARN] регистрация безопасной уборки недостоверна: /private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/manual-gate-9wp7_ref/temp/developer-review-xctdupoa/tmp/.artel-cleanup-artel-canary-A.json; удаление запрещено: /private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/manual-gate-9wp7_ref/temp/developer-review-xctdupoa/tmp/artel-canary-A
  [FIX] временный каталог-сирота удалён: /private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/manual-gate-9wp7_ref/temp/developer-review-xctdupoa/tmp/artel-canary-C
{"case": "malformed:.artel-cleanup-artel-canary-A.json:{\"registered_run\":null,\"registered_run\":{}}", "run_id": "681f7af655284257b866550230d1f8e8", "search": ["/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/manual-gate-9wp7_ref/temp/developer-review-xctdupoa/tmp/artel-canary-C"], "delete": ["/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/manual-gate-9wp7_ref/temp/developer-review-xctdupoa/tmp/artel-canary-C"]}
  [WARN] регистрация безопасной уборки недостоверна: /private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/manual-gate-9wp7_ref/temp/developer-review-xctdupoa/tmp/.artel-cleanup-artel-canary-origin-A.json; удаление запрещено: /private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/manual-gate-9wp7_ref/temp/developer-review-xctdupoa/tmp/artel-canary-origin-A
  [WARN] регистрация безопасной уборки недостоверна: /private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/manual-gate-9wp7_ref/temp/developer-review-xctdupoa/tmp/.artel-cleanup-artel-canary-origin-A.json; удаление запрещено: /private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/manual-gate-9wp7_ref/temp/developer-review-xctdupoa/tmp/artel-canary-origin-A
  [FIX] временный каталог-сирота удалён: /private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/manual-gate-9wp7_ref/temp/developer-review-xctdupoa/tmp/artel-canary-C
{"case": "chmod:tmp/.artel-cleanup-artel-canary-origin-A.json", "run_id": "681f7af655284257b866550230d1f8e8", "search": ["/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/manual-gate-9wp7_ref/temp/developer-review-xctdupoa/tmp/artel-canary-C"], "delete": ["/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/manual-gate-9wp7_ref/temp/developer-review-xctdupoa/tmp/artel-canary-C"]}
  [WARN] регистрация безопасной уборки недостоверна: /private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/manual-gate-9wp7_ref/temp/developer-review-xctdupoa/tmp/.artel-cleanup-artel-canary-origin-A.json; удаление запрещено: /private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/manual-gate-9wp7_ref/temp/developer-review-xctdupoa/tmp/artel-canary-origin-A
  [WARN] регистрация безопасной уборки недостоверна: /private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/manual-gate-9wp7_ref/temp/developer-review-xctdupoa/tmp/.artel-cleanup-artel-canary-origin-A.json; удаление запрещено: /private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/manual-gate-9wp7_ref/temp/developer-review-xctdupoa/tmp/artel-canary-origin-A
  [FIX] временный каталог-сирота удалён: /private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/manual-gate-9wp7_ref/temp/developer-review-xctdupoa/tmp/artel-canary-C
{"case": "malformed:.artel-cleanup-artel-canary-origin-A.json:{", "run_id": "681f7af655284257b866550230d1f8e8", "search": ["/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/manual-gate-9wp7_ref/temp/developer-review-xctdupoa/tmp/artel-canary-C"], "delete": ["/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/manual-gate-9wp7_ref/temp/developer-review-xctdupoa/tmp/artel-canary-C"]}
  [WARN] регистрация безопасной уборки недостоверна: /private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/manual-gate-9wp7_ref/temp/developer-review-xctdupoa/tmp/.artel-cleanup-artel-canary-origin-A.json; удаление запрещено: /private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/manual-gate-9wp7_ref/temp/developer-review-xctdupoa/tmp/artel-canary-origin-A
  [WARN] регистрация безопасной уборки недостоверна: /private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/manual-gate-9wp7_ref/temp/developer-review-xctdupoa/tmp/.artel-cleanup-artel-canary-origin-A.json; удаление запрещено: /private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/manual-gate-9wp7_ref/temp/developer-review-xctdupoa/tmp/artel-canary-origin-A
  [FIX] временный каталог-сирота удалён: /private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/manual-gate-9wp7_ref/temp/developer-review-xctdupoa/tmp/artel-canary-C
{"case": "malformed:.artel-cleanup-artel-canary-origin-A.json:{}", "run_id": "681f7af655284257b866550230d1f8e8", "search": ["/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/manual-gate-9wp7_ref/temp/developer-review-xctdupoa/tmp/artel-canary-C"], "delete": ["/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/manual-gate-9wp7_ref/temp/developer-review-xctdupoa/tmp/artel-canary-C"]}
  [WARN] регистрация безопасной уборки недостоверна: /private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/manual-gate-9wp7_ref/temp/developer-review-xctdupoa/tmp/.artel-cleanup-artel-canary-origin-A.json; удаление запрещено: /private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/manual-gate-9wp7_ref/temp/developer-review-xctdupoa/tmp/artel-canary-origin-A
  [WARN] регистрация безопасной уборки недостоверна: /private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/manual-gate-9wp7_ref/temp/developer-review-xctdupoa/tmp/.artel-cleanup-artel-canary-origin-A.json; удаление запрещено: /private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/manual-gate-9wp7_ref/temp/developer-review-xctdupoa/tmp/artel-canary-origin-A
  [FIX] временный каталог-сирота удалён: /private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/manual-gate-9wp7_ref/temp/developer-review-xctdupoa/tmp/artel-canary-C
{"case": "malformed:.artel-cleanup-artel-canary-origin-A.json:{\"registered_run\":null,\"registered_run\":{}}", "run_id": "681f7af655284257b866550230d1f8e8", "search": ["/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/manual-gate-9wp7_ref/temp/developer-review-xctdupoa/tmp/artel-canary-C"], "delete": ["/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/manual-gate-9wp7_ref/temp/developer-review-xctdupoa/tmp/artel-canary-C"]}
  [FIX] временный каталог-сирота удалён: /private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/manual-gate-9wp7_ref/temp/developer-review-xctdupoa/tmp/artel-canary-C
{"case": "restored", "run_id": "681f7af655284257b866550230d1f8e8", "search": ["/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/manual-gate-9wp7_ref/temp/developer-review-xctdupoa/tmp/artel-canary-C"], "delete": ["/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/manual-gate-9wp7_ref/temp/developer-review-xctdupoa/tmp/artel-canary-C"]}
  [FIX] временный каталог-сирота удалён: /private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/manual-gate-9wp7_ref/temp/developer-review-xctdupoa/tmp/artel-canary-C
real cleanup: A/origin retained; C removed
{"case": "pipe:None", "decision": {"remove": true, "reason": "confirmed"}}
{"case": "pipe:final", "decision": {"remove": false, "reason": "unconfirmed"}}
{"case": "pipe:role_state", "decision": {"remove": false, "reason": "unconfirmed"}}
{"case": "pipe:source_run_id", "decision": {"remove": false, "reason": "unconfirmed"}}
{"case": "pipe:run_id", "decision": {"remove": false, "reason": "unconfirmed"}}
{"case": "pipe:clone", "decision": {"remove": false, "reason": "unconfirmed"}}
{"case": "pipe:origin", "decision": {"remove": false, "reason": "unconfirmed"}}
{"case": "pipe:same_final", "decision": {"remove": false, "reason": "unconfirmed"}}
not_started: pair, diagnostic record and address slots removed
PASS: isolated review probes; temporary data removed; no processes created
rc 0 PGID 76734 no survivors
~~~
Вторая изолированная копия без внешнего origin, HOME и TMPDIR временные, 30 с, код и сумма опыта проверены. Сохранены оба адреса при частичной утрате, копия у постороннего кандидата не распространила защиту, чужие записи при коллизии не удалены. Отдельно проверены частичная регистрация и отказ удаления. Участников групп обоих опытов и временных копий не осталось.
~~~text
python3 developer-answer13-probes.txt
verified 18c278ca151e59a779ed605324618ac9c6f09f12 /var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/manual-gate-idhjbk88
  [FIX] временный каталог-сирота удалён: /private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/manual-gate-idhjbk88/temp/developer-answer13-2romhegb/tmp/artel-canary-C
{"case": "registered", "ROOT": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/manual-gate-idhjbk88/temp/developer-answer13-2romhegb/pult-A", "run_id": "1d764a662638486b977a4e42e7fe7096", "search": ["/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/manual-gate-idhjbk88/temp/developer-answer13-2romhegb/tmp/artel-canary-C"], "delete": ["/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/manual-gate-idhjbk88/temp/developer-answer13-2romhegb/tmp/artel-canary-C"]}
  [FIX] временный каталог-сирота удалён: /private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/manual-gate-idhjbk88/temp/developer-answer13-2romhegb/tmp/artel-canary-C
{"case": "registered", "ROOT": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/manual-gate-idhjbk88/temp/developer-answer13-2romhegb/pult-B", "run_id": "1d764a662638486b977a4e42e7fe7096", "search": ["/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/manual-gate-idhjbk88/temp/developer-answer13-2romhegb/tmp/artel-canary-C"], "delete": ["/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/manual-gate-idhjbk88/temp/developer-answer13-2romhegb/tmp/artel-canary-C"]}
  [FIX] временный каталог-сирота удалён: /private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/manual-gate-idhjbk88/temp/developer-answer13-2romhegb/tmp/artel-canary-C
{"case": "missing:.artel-cleanup-artel-canary-A.json", "ROOT": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/manual-gate-idhjbk88/temp/developer-answer13-2romhegb/pult-A", "run_id": "1d764a662638486b977a4e42e7fe7096", "search": ["/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/manual-gate-idhjbk88/temp/developer-answer13-2romhegb/tmp/artel-canary-C"], "delete": ["/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/manual-gate-idhjbk88/temp/developer-answer13-2romhegb/tmp/artel-canary-C"]}
  [FIX] временный каталог-сирота удалён: /private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/manual-gate-idhjbk88/temp/developer-answer13-2romhegb/tmp/artel-canary-C
{"case": "missing:.artel-cleanup-artel-canary-A.json", "ROOT": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/manual-gate-idhjbk88/temp/developer-answer13-2romhegb/pult-B", "run_id": "1d764a662638486b977a4e42e7fe7096", "search": ["/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/manual-gate-idhjbk88/temp/developer-answer13-2romhegb/tmp/artel-canary-C"], "delete": ["/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/manual-gate-idhjbk88/temp/developer-answer13-2romhegb/tmp/artel-canary-C"]}
  [FIX] временный каталог-сирота удалён: /private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/manual-gate-idhjbk88/temp/developer-answer13-2romhegb/tmp/artel-canary-C
{"case": "missing:.artel-cleanup-artel-canary-origin-A.json", "ROOT": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/manual-gate-idhjbk88/temp/developer-answer13-2romhegb/pult-A", "run_id": "1d764a662638486b977a4e42e7fe7096", "search": ["/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/manual-gate-idhjbk88/temp/developer-answer13-2romhegb/tmp/artel-canary-C"], "delete": ["/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/manual-gate-idhjbk88/temp/developer-answer13-2romhegb/tmp/artel-canary-C"]}
  [FIX] временный каталог-сирота удалён: /private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/manual-gate-idhjbk88/temp/developer-answer13-2romhegb/tmp/artel-canary-C
{"case": "missing:.artel-cleanup-artel-canary-origin-A.json", "ROOT": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/manual-gate-idhjbk88/temp/developer-answer13-2romhegb/pult-B", "run_id": "1d764a662638486b977a4e42e7fe7096", "search": ["/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/manual-gate-idhjbk88/temp/developer-answer13-2romhegb/tmp/artel-canary-C"], "delete": ["/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/manual-gate-idhjbk88/temp/developer-answer13-2romhegb/tmp/artel-canary-C"]}
  [FIX] временный каталог-сирота удалён: /private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/manual-gate-idhjbk88/temp/developer-answer13-2romhegb/tmp/artel-canary-C
{"case": "copied-A-at-C", "ROOT": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/manual-gate-idhjbk88/temp/developer-answer13-2romhegb/pult-A", "run_id": "1d764a662638486b977a4e42e7fe7096", "search": ["/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/manual-gate-idhjbk88/temp/developer-answer13-2romhegb/tmp/artel-canary-C"], "delete": ["/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/manual-gate-idhjbk88/temp/developer-answer13-2romhegb/tmp/artel-canary-C"]}
  [FIX] временный каталог-сирота удалён: /private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/manual-gate-idhjbk88/temp/developer-answer13-2romhegb/tmp/artel-canary-C
{"case": "copied-A-at-C", "ROOT": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/manual-gate-idhjbk88/temp/developer-answer13-2romhegb/pult-B", "run_id": "1d764a662638486b977a4e42e7fe7096", "search": ["/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/manual-gate-idhjbk88/temp/developer-answer13-2romhegb/tmp/artel-canary-C"], "delete": ["/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/manual-gate-idhjbk88/temp/developer-answer13-2romhegb/tmp/artel-canary-C"]}
copied-A-at-C is not a source of registration
  [WARN] регистрация безопасной уборки недостоверна: /private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/manual-gate-idhjbk88/temp/developer-answer13-2romhegb/tmp/.artel-cleanup-artel-canary-C.json; удаление запрещено: /private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/manual-gate-idhjbk88/temp/developer-answer13-2romhegb/tmp/artel-canary-C
  [WARN] регистрация безопасной уборки недостоверна: /private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/manual-gate-idhjbk88/temp/developer-answer13-2romhegb/tmp/.artel-cleanup-artel-canary-C.json; удаление запрещено: /private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/manual-gate-idhjbk88/temp/developer-answer13-2romhegb/tmp/artel-canary-C
  [WARN] регистрация безопасной уборки недостоверна: /private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/manual-gate-idhjbk88/temp/developer-answer13-2romhegb/tmp/.artel-cleanup-artel-canary-C.json; удаление запрещено: /private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/manual-gate-idhjbk88/temp/developer-answer13-2romhegb/tmp/artel-canary-C
  [FIX] временный каталог-сирота удалён: /private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/manual-gate-idhjbk88/temp/developer-answer13-2romhegb/tmp/artel-canary-C
real cleanup ROOT B: A/origin retained; C with copied record removed
{"case": "collision", "foreign_slots": [0], "foreign_unchanged": true, "own_data_removed": true}
{"case": "collision", "foreign_slots": [1], "foreign_unchanged": true, "own_data_removed": true}
{"case": "collision", "foreign_slots": [0, 1], "foreign_unchanged": true, "own_data_removed": true}
diagnostic collision: foreign record unchanged; own pair removed
identical preexisting slots not acquired or removed
{"case": "replaced-registration", "new_inode": false, "foreign_unchanged": true}
{"case": "replaced-registration", "new_inode": true, "foreign_unchanged": true}
failed rmtree retained registrations; subsequent own cleanup removed them
PASS: ANSWER-13 probes; temporary data removed; no processes created
rc 0 PGID 76678 no survivors
~~~
Сверка /bin/ps -axo pid=,pgid= после удаления копии. Участников групп по напечатанным PGID не осталось. Проверены [76418, 76419, 76526, 76527, 76657, 76658, 76747, 76748, 76913, 76914, 77074, 77075, 77218, 77219, 80289, 80290, 80648, 80649, 81013, 81014, 81469, 81470, 81604, 81605, 81687, 81688, 81707, 81708, 82723, 82724, 82982, 82983, 83164, 83165, 83357, 83358, 83709, 83710, 83892, 83893, 83996, 83997]

### Свидетельства test_historical_adaptation.py

tasks/01MA6YHDVED2GVQY3H08E8H38Z/acceptance_tests/test_historical_adaptation.py::test_ac5_adapted_consumers_keep_old_assertions_and_receive_own_confirmation[early-test_ac1_sigterm_sighup_in_early_window_stop_drive_and_record_signal-True] passed
~~~text
зерно: 31787324
наблюдение: {"clone": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmpu_wl2a7b/.artel/canary-test-tmp/artel-canary-15gb8c_8", "origin": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmpu_wl2a7b/.artel/canary-test-tmp/artel-canary-origin-x3tzfldq", "suite_pid": 80289, "suite_pgid": 80289, "drive_pid": 80290, "drive_pgid": 80290, "drive_ignored": {"SIGTERM": false, "SIGHUP": false}, "alive_before_signal": {"suite": true, "drive": true}, "sigint_ignored_at_delivery": false, "delivered": true}
наблюдение: {"clone": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmpu_wl2a7b/.artel/canary-test-tmp/artel-canary-dsg83wi5", "origin": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmpu_wl2a7b/.artel/canary-test-tmp/artel-canary-origin-433ymk1b", "suite_pid": 80648, "suite_pgid": 80648, "drive_pid": 80649, "drive_pgid": 80649, "drive_ignored": {"SIGTERM": false, "SIGHUP": false}, "alive_before_signal": {"suite": true, "drive": true}, "sigint_ignored_at_delivery": false, "delivered": true}

{"case": "early:test_ac1_sigterm_sighup_in_early_window_stop_drive_and_record_signal", "decisions": [{"run": {"run_id": "50372a6d58a34f0aad9c0cb2ec4b64a2", "clone": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmpu_wl2a7b/.artel/canary-test-tmp/artel-canary-15gb8c_8", "origin": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmpu_wl2a7b/.artel/canary-test-tmp/artel-canary-origin-x3tzfldq", "process_state": "started"}, "confirmation": {"run_id": "50372a6d58a34f0aad9c0cb2ec4b64a2", "clone": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmpu_wl2a7b/.artel/canary-test-tmp/artel-canary-15gb8c_8", "origin": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmpu_wl2a7b/.artel/canary-test-tmp/artel-canary-origin-x3tzfldq", "source_run_id": "50372a6d58a34f0aad9c0cb2ec4b64a2", "final": true, "role_state": "never_started"}, "result": {"remove": true, "reason": "confirmed"}}, {"run": {"run_id": "c69200f4055d457887e06d019e94872e", "clone": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmpu_wl2a7b/.artel/canary-test-tmp/artel-canary-dsg83wi5", "origin": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmpu_wl2a7b/.artel/canary-test-tmp/artel-canary-origin-433ymk1b", "process_state": "started"}, "confirmation": {"run_id": "c69200f4055d457887e06d019e94872e", "clone": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmpu_wl2a7b/.artel/canary-test-tmp/artel-canary-dsg83wi5", "origin": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmpu_wl2a7b/.artel/canary-test-tmp/artel-canary-origin-433ymk1b", "source_run_id": "c69200f4055d457887e06d019e94872e", "final": true, "role_state": "never_started"}, "result": {"remove": true, "reason": "confirmed"}}]}
~~~

tasks/01MA6YHDVED2GVQY3H08E8H38Z/acceptance_tests/test_historical_adaptation.py::test_ac5_adapted_consumers_keep_old_assertions_and_receive_own_confirmation[early-test_ac2_sigint_in_early_window_stops_drive_without_run_row-True] passed
~~~text
зерно: 704656504
наблюдение: {"clone": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmpk1pyuyo5/.artel/canary-test-tmp/artel-canary-x5pd58p1", "origin": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmpk1pyuyo5/.artel/canary-test-tmp/artel-canary-origin-pq0ws74t", "suite_pid": 81013, "suite_pgid": 81013, "drive_pid": 81014, "drive_pgid": 81014, "drive_ignored": {"SIGTERM": false, "SIGHUP": false}, "alive_before_signal": {"suite": true, "drive": true}, "sigint_ignored_at_delivery": false, "delivered": true}

{"case": "early:test_ac2_sigint_in_early_window_stops_drive_without_run_row", "decisions": [{"run": {"run_id": "1fe965d0a46b46498adaa28d6821cd9f", "clone": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmpk1pyuyo5/.artel/canary-test-tmp/artel-canary-x5pd58p1", "origin": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmpk1pyuyo5/.artel/canary-test-tmp/artel-canary-origin-pq0ws74t", "process_state": "started"}, "confirmation": {"run_id": "1fe965d0a46b46498adaa28d6821cd9f", "clone": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmpk1pyuyo5/.artel/canary-test-tmp/artel-canary-x5pd58p1", "origin": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmpk1pyuyo5/.artel/canary-test-tmp/artel-canary-origin-pq0ws74t", "source_run_id": "1fe965d0a46b46498adaa28d6821cd9f", "final": true, "role_state": "never_started"}, "result": {"remove": true, "reason": "confirmed"}}]}
~~~

tasks/01MA6YHDVED2GVQY3H08E8H38Z/acceptance_tests/test_historical_adaptation.py::test_ac5_adapted_consumers_keep_old_assertions_and_receive_own_confirmation[early-test_ac3_signal_before_drive_creation_does_not_leave_ignored_signals-True] passed
~~~text
зерно: 254063385
наблюдение: {"clone": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmp4yoalok0/.artel/canary-test-tmp/artel-canary-sg_za8gn", "origin": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmp4yoalok0/.artel/canary-test-tmp/artel-canary-origin-844dzw_b", "suite_pid": 81469, "suite_pgid": 81469, "sigint_ignored_at_delivery": false, "delivered": true, "drive_pid": 81470, "drive_pgid": 81470, "drive_ignored": {"SIGTERM": false, "SIGHUP": false}}

{"case": "early:test_ac3_signal_before_drive_creation_does_not_leave_ignored_signals", "decisions": [{"run": {"run_id": "5ed4d65a6bfa4cb281a30a281a433d59", "clone": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmp4yoalok0/.artel/canary-test-tmp/artel-canary-sg_za8gn", "origin": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmp4yoalok0/.artel/canary-test-tmp/artel-canary-origin-844dzw_b", "process_state": "started"}, "confirmation": {"run_id": "5ed4d65a6bfa4cb281a30a281a433d59", "clone": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmp4yoalok0/.artel/canary-test-tmp/artel-canary-sg_za8gn", "origin": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmp4yoalok0/.artel/canary-test-tmp/artel-canary-origin-844dzw_b", "source_run_id": "5ed4d65a6bfa4cb281a30a281a433d59", "final": true, "role_state": "never_started"}, "result": {"remove": true, "reason": "confirmed"}}]}
~~~

tasks/01MA6YHDVED2GVQY3H08E8H38Z/acceptance_tests/test_historical_adaptation.py::test_ac5_adapted_consumers_keep_old_assertions_and_receive_own_confirmation[early-test_ac4_signal_wins_over_exception_from_popen-False] passed
~~~text
зерно: 354629824
наблюдение: {"clone": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmp68n2_otj/.artel/canary-test-tmp/artel-canary-9bayu35p", "origin": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmp68n2_otj/.artel/canary-test-tmp/artel-canary-origin-jj9trzki", "sigint_ignored_at_delivery": false, "delivered": true}
наблюдение: {"clone": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmp68n2_otj/.artel/canary-test-tmp/artel-canary-47vpbrey", "origin": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmp68n2_otj/.artel/canary-test-tmp/artel-canary-origin-8yglbalg", "sigint_ignored_at_delivery": false, "delivered": true}

{"case": "early:test_ac4_signal_wins_over_exception_from_popen", "decisions": [{"run": {"run_id": "c67a04c972d741bfaff24bfa63ffd9cc", "clone": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmp68n2_otj/.artel/canary-test-tmp/artel-canary-9bayu35p", "origin": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmp68n2_otj/.artel/canary-test-tmp/artel-canary-origin-jj9trzki", "process_state": "not_started"}, "confirmation": null, "result": {"remove": true, "reason": "not_started"}}, {"run": {"run_id": "b97484f991db4beb9397e8e41038710e", "clone": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmp68n2_otj/.artel/canary-test-tmp/artel-canary-47vpbrey", "origin": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmp68n2_otj/.artel/canary-test-tmp/artel-canary-origin-8yglbalg", "process_state": "not_started"}, "confirmation": null, "result": {"remove": true, "reason": "not_started"}}]}
~~~

tasks/01MA6YHDVED2GVQY3H08E8H38Z/acceptance_tests/test_historical_adaptation.py::test_ac5_adapted_consumers_keep_old_assertions_and_receive_own_confirmation[early-test_ac5_popen_exception_without_signal_keeps_old_outcome-False] passed
~~~text
зерно: 283622017

{"case": "early:test_ac5_popen_exception_without_signal_keeps_old_outcome", "decisions": [{"run": {"run_id": "794fbda9c62140efb6b909949bf3fd17", "clone": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmpw9wio6sz/.artel/canary-test-tmp/artel-canary-tkhakl3s", "origin": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmpw9wio6sz/.artel/canary-test-tmp/artel-canary-origin-aqrhmi61", "process_state": "not_started"}, "confirmation": null, "result": {"remove": true, "reason": "not_started"}}, {"run": {"run_id": "aa6efd049b824db781b94d639fb7c5e9", "clone": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmpw9wio6sz/.artel/canary-test-tmp/artel-canary-3rxycjhm", "origin": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmpw9wio6sz/.artel/canary-test-tmp/artel-canary-origin-o8n1xsle", "process_state": "not_started"}, "confirmation": null, "result": {"remove": true, "reason": "not_started"}}]}
~~~

tasks/01MA6YHDVED2GVQY3H08E8H38Z/acceptance_tests/test_historical_adaptation.py::test_ac5_adapted_consumers_keep_old_assertions_and_receive_own_confirmation[early-test_ac8_test_cleanup_leaves_no_living_recorded_groups-False] passed
~~~text
зерно: 322717580
наблюдение: {"clone": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmp8dzi2tpe/.artel/canary-test-tmp/artel-canary-zyq_v83f", "origin": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmp8dzi2tpe/.artel/canary-test-tmp/artel-canary-origin-gu9i9ygb", "suite_pid": 81604, "suite_pgid": 81604, "drive_pid": 81605, "drive_pgid": 81605, "drive_ignored": {"SIGTERM": false, "SIGHUP": false}}

{"case": "early:test_ac8_test_cleanup_leaves_no_living_recorded_groups", "decisions": [{"run": {"run_id": "4f41c3cd67a946ba98831b8e26c7ff9f", "clone": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmp8dzi2tpe/.artel/canary-test-tmp/artel-canary-zyq_v83f", "origin": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmp8dzi2tpe/.artel/canary-test-tmp/artel-canary-origin-gu9i9ygb", "process_state": "unknown"}, "confirmation": {"run_id": "4f41c3cd67a946ba98831b8e26c7ff9f", "clone": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmp8dzi2tpe/.artel/canary-test-tmp/artel-canary-zyq_v83f", "origin": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmp8dzi2tpe/.artel/canary-test-tmp/artel-canary-origin-gu9i9ygb", "source_run_id": "4f41c3cd67a946ba98831b8e26c7ff9f", "final": true, "role_state": "never_started"}, "result": {"remove": true, "reason": "confirmed"}}]}
~~~

tasks/01MA6YHDVED2GVQY3H08E8H38Z/acceptance_tests/test_historical_adaptation.py::test_ac5_adapted_consumers_keep_old_assertions_and_receive_own_confirmation[early-test_ac11_ignored_sigint_does_not_interrupt_run-True] passed
~~~text
зерно: 1068750904
наблюдение: {"clone": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmp7qacn4_n/.artel/canary-test-tmp/artel-canary-vvje4kiz", "origin": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmp7qacn4_n/.artel/canary-test-tmp/artel-canary-origin-jr5wyln1", "suite_pid": 81687, "suite_pgid": 81687, "drive_pid": 81688, "drive_pgid": 81688, "drive_ignored": {"SIGTERM": false, "SIGHUP": false}, "alive_before_signal": {"suite": true, "drive": true}}
наблюдение: {"clone": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmp7qacn4_n/.artel/canary-test-tmp/artel-canary-cykfn701", "origin": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmp7qacn4_n/.artel/canary-test-tmp/artel-canary-origin-xux_e9zc", "suite_pid": 81707, "suite_pgid": 81707, "drive_pid": 81708, "drive_pgid": 81708, "drive_ignored": {"SIGTERM": false, "SIGHUP": false}, "alive_before_signal": {"suite": true, "drive": true}, "sigint_ignored_at_delivery": true, "delivered": true}

{"case": "early:test_ac11_ignored_sigint_does_not_interrupt_run", "decisions": [{"run": {"run_id": "1a1e4a0445fd4506913048c08da3858c", "clone": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmp7qacn4_n/.artel/canary-test-tmp/artel-canary-vvje4kiz", "origin": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmp7qacn4_n/.artel/canary-test-tmp/artel-canary-origin-jr5wyln1", "process_state": "started"}, "confirmation": {"run_id": "1a1e4a0445fd4506913048c08da3858c", "clone": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmp7qacn4_n/.artel/canary-test-tmp/artel-canary-vvje4kiz", "origin": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmp7qacn4_n/.artel/canary-test-tmp/artel-canary-origin-jr5wyln1", "source_run_id": "1a1e4a0445fd4506913048c08da3858c", "final": true, "role_state": "never_started"}, "result": {"remove": true, "reason": "confirmed"}}, {"run": {"run_id": "947fd260ab8c45ebb309699fbd3581d1", "clone": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmp7qacn4_n/.artel/canary-test-tmp/artel-canary-cykfn701", "origin": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmp7qacn4_n/.artel/canary-test-tmp/artel-canary-origin-xux_e9zc", "process_state": "started"}, "confirmation": {"run_id": "947fd260ab8c45ebb309699fbd3581d1", "clone": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmp7qacn4_n/.artel/canary-test-tmp/artel-canary-cykfn701", "origin": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmp7qacn4_n/.artel/canary-test-tmp/artel-canary-origin-xux_e9zc", "source_run_id": "947fd260ab8c45ebb309699fbd3581d1", "final": true, "role_state": "never_started"}, "result": {"remove": true, "reason": "confirmed"}}]}
~~~

tasks/01MA6YHDVED2GVQY3H08E8H38Z/acceptance_tests/test_historical_adaptation.py::test_ac5_adapted_consumers_keep_old_assertions_and_receive_own_confirmation[lifecycle-test_ac1_sigterm_cleans_clone_origin_and_both_process_groups-True] passed
~~~text
зерно: 274508581

{"case": "lifecycle:test_ac1_sigterm_cleans_clone_origin_and_both_process_groups", "decisions": [{"run": {"run_id": "afe0851683ee4a49b33fed3651d3f14b", "clone": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmpadwfby5v/.artel/canary-test-tmp/artel-canary-nphsfbqo", "origin": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmpadwfby5v/.artel/canary-test-tmp/artel-canary-origin-_y0w22u7", "process_state": "started"}, "confirmation": {"run_id": "afe0851683ee4a49b33fed3651d3f14b", "clone": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmpadwfby5v/.artel/canary-test-tmp/artel-canary-nphsfbqo", "origin": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmpadwfby5v/.artel/canary-test-tmp/artel-canary-origin-_y0w22u7", "source_run_id": "afe0851683ee4a49b33fed3651d3f14b", "final": true, "role_state": "never_started"}, "result": {"remove": true, "reason": "confirmed"}}]}
~~~

tasks/01MA6YHDVED2GVQY3H08E8H38Z/acceptance_tests/test_historical_adaptation.py::test_ac5_adapted_consumers_keep_old_assertions_and_receive_own_confirmation[lifecycle-test_ac2_sighup_cleans_clone_origin_and_both_process_groups-True] passed
~~~text
зерно: 989543519

{"case": "lifecycle:test_ac2_sighup_cleans_clone_origin_and_both_process_groups", "decisions": [{"run": {"run_id": "c0f7627b7815458bbb34de18045d84f2", "clone": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmp4s7635sf/.artel/canary-test-tmp/artel-canary-0pm80hr3", "origin": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmp4s7635sf/.artel/canary-test-tmp/artel-canary-origin-gul48904", "process_state": "started"}, "confirmation": {"run_id": "c0f7627b7815458bbb34de18045d84f2", "clone": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmp4s7635sf/.artel/canary-test-tmp/artel-canary-0pm80hr3", "origin": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmp4s7635sf/.artel/canary-test-tmp/artel-canary-origin-gul48904", "source_run_id": "c0f7627b7815458bbb34de18045d84f2", "final": true, "role_state": "never_started"}, "result": {"remove": true, "reason": "confirmed"}}]}
~~~

tasks/01MA6YHDVED2GVQY3H08E8H38Z/acceptance_tests/test_historical_adaptation.py::test_ac5_adapted_consumers_keep_old_assertions_and_receive_own_confirmation[lifecycle-test_ac3_signal_records_non_green_existing_verdict-True] passed
~~~text
зерно: 337333119

{"case": "lifecycle:test_ac3_signal_records_non_green_existing_verdict", "decisions": [{"run": {"run_id": "a4ae52044a484e409ea57ae9c3e85fc7", "clone": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmp_40bcjyk/.artel/canary-test-tmp/artel-canary-jxqcwohn", "origin": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmp_40bcjyk/.artel/canary-test-tmp/artel-canary-origin-cucdh_jw", "process_state": "started"}, "confirmation": {"run_id": "a4ae52044a484e409ea57ae9c3e85fc7", "clone": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmp_40bcjyk/.artel/canary-test-tmp/artel-canary-jxqcwohn", "origin": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmp_40bcjyk/.artel/canary-test-tmp/artel-canary-origin-cucdh_jw", "source_run_id": "a4ae52044a484e409ea57ae9c3e85fc7", "final": true, "role_state": "never_started"}, "result": {"remove": true, "reason": "confirmed"}}, {"run": {"run_id": "070825cec95a432bad19fb9f719d405c", "clone": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmp_40bcjyk/.artel/canary-test-tmp/artel-canary-c9gcj6yj", "origin": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmp_40bcjyk/.artel/canary-test-tmp/artel-canary-origin-22ci2gwm", "process_state": "started"}, "confirmation": {"run_id": "070825cec95a432bad19fb9f719d405c", "clone": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmp_40bcjyk/.artel/canary-test-tmp/artel-canary-c9gcj6yj", "origin": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmp_40bcjyk/.artel/canary-test-tmp/artel-canary-origin-22ci2gwm", "source_run_id": "070825cec95a432bad19fb9f719d405c", "final": true, "role_state": "never_started"}, "result": {"remove": true, "reason": "confirmed"}}]}
~~~

tasks/01MA6YHDVED2GVQY3H08E8H38Z/acceptance_tests/test_historical_adaptation.py::test_ac5_adapted_consumers_keep_old_assertions_and_receive_own_confirmation[lifecycle-test_ac5_live_clone_contains_owner_pid_marker-False] passed
~~~text
зерно: 3410677

{"case": "lifecycle:test_ac5_live_clone_contains_owner_pid_marker", "decisions": [{"run": {"run_id": "0e3f4ad97da14ca1976f5c4b2ee30fcb", "clone": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmppj4ca245/.artel/canary-test-tmp/artel-canary-780_b2gs", "origin": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmppj4ca245/.artel/canary-test-tmp/artel-canary-origin-v3t1hzep", "process_state": "not_started"}, "confirmation": null, "result": {"remove": true, "reason": "not_started"}}]}
~~~

tasks/01MA6YHDVED2GVQY3H08E8H38Z/acceptance_tests/test_historical_adaptation.py::test_ac5_adapted_consumers_keep_old_assertions_and_receive_own_confirmation[profile-test_ac1_profile_is_dedicated_and_persistent-False] passed
~~~text
зерно: 51746253

{"case": "profile:test_ac1_profile_is_dedicated_and_persistent", "decisions": [{"run": {"run_id": "c0762fe2243f492a9ec4b45776777961", "clone": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/artel-canary-nst0viem", "origin": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/artel-canary-origin-ed44jwo3", "process_state": "started"}, "confirmation": {"run_id": "c0762fe2243f492a9ec4b45776777961", "clone": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/artel-canary-nst0viem", "origin": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/artel-canary-origin-ed44jwo3", "source_run_id": "c0762fe2243f492a9ec4b45776777961", "final": true, "role_state": "never_started"}, "result": {"remove": true, "reason": "confirmed"}}, {"run": {"run_id": "058fc355a70b4f0fa861a11165f14e40", "clone": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/artel-canary-y5pn5986", "origin": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/artel-canary-origin-yauw5_j7", "process_state": "started"}, "confirmation": {"run_id": "058fc355a70b4f0fa861a11165f14e40", "clone": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/artel-canary-y5pn5986", "origin": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/artel-canary-origin-yauw5_j7", "source_run_id": "058fc355a70b4f0fa861a11165f14e40", "final": true, "role_state": "never_started"}, "result": {"remove": true, "reason": "confirmed"}}]}
~~~

tasks/01MA6YHDVED2GVQY3H08E8H38Z/acceptance_tests/test_historical_adaptation.py::test_ac5_adapted_consumers_keep_old_assertions_and_receive_own_confirmation[profile-test_ac3_step_uses_subscription_without_other_credentials-False] passed
~~~text
зерно: 51746253

{"case": "profile:test_ac3_step_uses_subscription_without_other_credentials", "decisions": [{"run": {"run_id": "d07152e71b0948a6b628f73e26b6aee4", "clone": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/artel-canary-nc1cqg90", "origin": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/artel-canary-origin-tp1qn1ey", "process_state": "started"}, "confirmation": {"run_id": "d07152e71b0948a6b628f73e26b6aee4", "clone": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/artel-canary-nc1cqg90", "origin": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/artel-canary-origin-tp1qn1ey", "source_run_id": "d07152e71b0948a6b628f73e26b6aee4", "final": true, "role_state": "never_started"}, "result": {"remove": true, "reason": "confirmed"}}]}
~~~

tasks/01MA6YHDVED2GVQY3H08E8H38Z/acceptance_tests/test_historical_adaptation.py::test_ac5_adapted_consumers_keep_old_assertions_and_receive_own_confirmation[profile-test_ac4_status_and_step_share_profile_environment-False] passed
~~~text
зерно: 51746253

{"case": "profile:test_ac4_status_and_step_share_profile_environment", "decisions": [{"run": {"run_id": "6df319ffbf004971afb2317d903f3f0c", "clone": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/artel-canary-k53r49hb", "origin": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/artel-canary-origin-0ooxw_m1", "process_state": "started"}, "confirmation": {"run_id": "6df319ffbf004971afb2317d903f3f0c", "clone": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/artel-canary-k53r49hb", "origin": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/artel-canary-origin-0ooxw_m1", "source_run_id": "6df319ffbf004971afb2317d903f3f0c", "final": true, "role_state": "never_started"}, "result": {"remove": true, "reason": "confirmed"}}]}
~~~

tasks/01MA6YHDVED2GVQY3H08E8H38Z/acceptance_tests/test_historical_adaptation.py::test_ac5_adapted_consumers_keep_old_assertions_and_receive_own_confirmation[profile-test_ac5_expired_login_refuses_before_paid_step-False] passed
~~~text
зерно: 51746253

{"case": "profile:test_ac5_expired_login_refuses_before_paid_step", "decisions": [{"run": {"run_id": "0fb05b874d844c039d3edf12bdf77ce6", "clone": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/artel-canary-dzesinqw", "origin": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/artel-canary-origin-4gyc365p", "process_state": "not_started"}, "confirmation": null, "result": {"remove": true, "reason": "not_started"}}]}
~~~

tasks/01MA6YHDVED2GVQY3H08E8H38Z/acceptance_tests/test_historical_adaptation.py::test_ac5_adapted_consumers_keep_old_assertions_and_receive_own_confirmation[profile-test_ac6_tokens_are_not_copied_or_published-False] passed
~~~text
зерно: 51746253

{"case": "profile:test_ac6_tokens_are_not_copied_or_published", "decisions": [{"run": {"run_id": "8c3454bafeb14a99be871005e9aa5e86", "clone": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/artel-canary-0gnwqv1i", "origin": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/artel-canary-origin-abksjba6", "process_state": "started"}, "confirmation": {"run_id": "8c3454bafeb14a99be871005e9aa5e86", "clone": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/artel-canary-0gnwqv1i", "origin": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/artel-canary-origin-abksjba6", "source_run_id": "8c3454bafeb14a99be871005e9aa5e86", "final": true, "role_state": "never_started"}, "result": {"remove": true, "reason": "confirmed"}}]}
~~~

tasks/01MA6YHDVED2GVQY3H08E8H38Z/acceptance_tests/test_historical_adaptation.py::test_ac5_adapted_consumers_keep_old_assertions_and_receive_own_confirmation[profile-test_ac7_pult_and_operator_home_remain_untouched-False] passed
~~~text
зерно: 51746253

{"case": "profile:test_ac7_pult_and_operator_home_remain_untouched", "decisions": [{"run": {"run_id": "e40c6b170b034440b7ac80719b82fb96", "clone": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/artel-canary-7f76fotz", "origin": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/artel-canary-origin-wtiudnud", "process_state": "started"}, "confirmation": {"run_id": "e40c6b170b034440b7ac80719b82fb96", "clone": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/artel-canary-7f76fotz", "origin": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/artel-canary-origin-wtiudnud", "source_run_id": "e40c6b170b034440b7ac80719b82fb96", "final": true, "role_state": "never_started"}, "result": {"remove": true, "reason": "confirmed"}}]}
~~~

tasks/01MA6YHDVED2GVQY3H08E8H38Z/acceptance_tests/test_historical_adaptation.py::test_ac5_adapted_consumers_keep_old_assertions_and_receive_own_confirmation[profile-test_ac8_profile_resets_between_runs_and_refuses_overlap-False] passed
~~~text
зерно: 51746253

{"case": "profile:test_ac8_profile_resets_between_runs_and_refuses_overlap", "decisions": [{"run": {"run_id": "01a33cbb3aa8492c86bc224358b06179", "clone": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/artel-canary-0z_lqxs6", "origin": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/artel-canary-origin-zzjuhect", "process_state": "started"}, "confirmation": {"run_id": "01a33cbb3aa8492c86bc224358b06179", "clone": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/artel-canary-0z_lqxs6", "origin": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/artel-canary-origin-zzjuhect", "source_run_id": "01a33cbb3aa8492c86bc224358b06179", "final": true, "role_state": "never_started"}, "result": {"remove": true, "reason": "confirmed"}}, {"run": {"run_id": "af2fbcd041584ff5bfe0fb7826780da6", "clone": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/artel-canary-d1kcyr20", "origin": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/artel-canary-origin-0vkcltj3", "process_state": "started"}, "confirmation": {"run_id": "af2fbcd041584ff5bfe0fb7826780da6", "clone": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/artel-canary-d1kcyr20", "origin": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/artel-canary-origin-0vkcltj3", "source_run_id": "af2fbcd041584ff5bfe0fb7826780da6", "final": true, "role_state": "never_started"}, "result": {"remove": true, "reason": "confirmed"}}]}
~~~

tasks/01MA6YHDVED2GVQY3H08E8H38Z/acceptance_tests/test_historical_adaptation.py::test_ac5_adapted_consumers_keep_old_assertions_and_receive_own_confirmation[profile-test_ac10_login_isolation_conflict_fails_before_step-False] passed
~~~text
зерно: 51746253

{"case": "profile:test_ac10_login_isolation_conflict_fails_before_step", "decisions": [{"run": {"run_id": "21d2b7b341a441cda6379de8d25e96db", "clone": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/artel-canary-20j3aiop", "origin": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/artel-canary-origin-m575j4y5", "process_state": "not_started"}, "confirmation": null, "result": {"remove": true, "reason": "not_started"}}]}
~~~

tasks/01MA6YHDVED2GVQY3H08E8H38Z/acceptance_tests/test_historical_adaptation.py::test_ac5_adapted_consumers_keep_old_assertions_and_receive_own_confirmation[profile-test_ac9_clones_are_removed_on_success_and_exception-True] passed
~~~text
зерно: 51746253

{"case": "profile:test_ac9_clones_are_removed_on_success_and_exception", "decisions": [{"run": {"run_id": "9e06856e5c3040e7983cefbfeb0496d6", "clone": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/artel-canary-2zoaap65", "origin": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/artel-canary-origin-3h28osdu", "process_state": "started"}, "confirmation": {"run_id": "9e06856e5c3040e7983cefbfeb0496d6", "clone": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/artel-canary-2zoaap65", "origin": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/artel-canary-origin-3h28osdu", "source_run_id": "9e06856e5c3040e7983cefbfeb0496d6", "final": true, "role_state": "never_started"}, "result": {"remove": true, "reason": "confirmed"}}, {"run": {"run_id": "1ab78c22966d40c797a5e1bd4d0aa317", "clone": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/artel-canary-gdnt3542", "origin": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/artel-canary-origin-vmmoyyva", "process_state": "not_started"}, "confirmation": null, "result": {"remove": true, "reason": "not_started"}}]}
~~~

### Свидетельства test_signal_row_matrix.py

tasks/01MA6YHDVED2GVQY3H08E8H38Z/acceptance_tests/test_signal_row_matrix.py::test_ac7_exact_delta_for_each_early_signal[after_fork-SIGTERM-1] passed
~~~text
зерно: 742717282
наблюдение: {"clone": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmpyi_71q_g/.artel/canary-test-tmp/artel-canary-glj2csp0", "origin": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmpyi_71q_g/.artel/canary-test-tmp/artel-canary-origin-g1kkhgpy", "suite_pid": 82723, "suite_pgid": 82723, "drive_pid": 82724, "drive_pgid": 82724, "drive_ignored": {"SIGTERM": false, "SIGHUP": false}, "alive_before_signal": {"suite": true, "drive": true}, "sigint_ignored_at_delivery": false, "delivered": true}
{"mode": "after_fork", "signal": "SIGTERM", "before": [], "after": [{"id": 1, "run_stamp": "20261219T150506Z", "title": "fixture914756", "task_id": null, "steps": 0, "cost_usd": 0.0, "review_iterations": 0, "escalations": 0, "outcome": "оборвана сигналом SIGTERM", "expected_escalation": null, "actual_escalation": 0, "marker_mismatch": 0, "created_at": "2026-12-19 15:05:09Z", "main_sha": "a35895b7a8a1587b3f2570e6cfd82af2b9ff2861", "verdict": "red", "set_name": "default", "models_summary": "analyst → claude-opus-5, spec_auditor → claude-opus-5, test_author → claude-opus-5, developer → claude-opus-5, reviewer → claude-opus-5; источник: шаблон — слой пульта не прочитан: /private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmpyi_71q_g/.artel/models.yaml не найден", "acceptance_route": null, "autogate_refusal": null, "escalation_roles": null}], "code": 143, "state": {"clone": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmpyi_71q_g/.artel/canary-test-tmp/artel-canary-glj2csp0", "origin": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmpyi_71q_g/.artel/canary-test-tmp/artel-canary-origin-g1kkhgpy", "suite_pid": 82723, "suite_pgid": 82723, "drive_pid": 82724, "drive_pgid": 82724, "drive_ignored": {"SIGTERM": false, "SIGHUP": false}, "alive_before_signal": {"suite": true, "drive": true}, "sigint_ignored_at_delivery": false, "delivered": true}, "stdout": "[canary] прогон 20261219T150506Z: 1 задач из пула /private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmpyi_71q_g/.artel/canary-test-tmp/canary-early-home-3hs2xhbw/.artel-canary в порядке прогона: fixture914756; целевой sha a35895b7a8a1587b3f2570e6cfd82af2b9ff2861 (явный --sha), набор default (analyst → claude-opus-5, spec_auditor → claude-opus-5, test_author → claude-opus-5, developer → claude-opus-5, reviewer → claude-opus-5; источник: шаблон — слой пульта не прочитан: /private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmpyi_71q_g/.artel/models.yaml не найден)\n", "stderr": ""}
~~~

tasks/01MA6YHDVED2GVQY3H08E8H38Z/acceptance_tests/test_signal_row_matrix.py::test_ac7_exact_delta_for_each_early_signal[after_fork-SIGHUP-1] passed
~~~text
зерно: 180582819
наблюдение: {"clone": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmpiwyok9d_/.artel/canary-test-tmp/artel-canary-qpj_xc03", "origin": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmpiwyok9d_/.artel/canary-test-tmp/artel-canary-origin-8gd0jf5v", "suite_pid": 82982, "suite_pgid": 82982, "drive_pid": 82983, "drive_pgid": 82983, "drive_ignored": {"SIGTERM": false, "SIGHUP": false}, "alive_before_signal": {"suite": true, "drive": true}, "sigint_ignored_at_delivery": false, "delivered": true}
{"mode": "after_fork", "signal": "SIGHUP", "before": [], "after": [{"id": 1, "run_stamp": "20261219T150509Z", "title": "fixture861260", "task_id": null, "steps": 0, "cost_usd": 0.0, "review_iterations": 0, "escalations": 0, "outcome": "оборвана сигналом SIGHUP", "expected_escalation": null, "actual_escalation": 0, "marker_mismatch": 0, "created_at": "2026-12-19 15:05:12Z", "main_sha": "290c98dbac93383391bdc35ca9a62040c5ac3052", "verdict": "red", "set_name": "default", "models_summary": "analyst → claude-opus-5, spec_auditor → claude-opus-5, test_author → claude-opus-5, developer → claude-opus-5, reviewer → claude-opus-5; источник: шаблон — слой пульта не прочитан: /private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmpiwyok9d_/.artel/models.yaml не найден", "acceptance_route": null, "autogate_refusal": null, "escalation_roles": null}], "code": 129, "state": {"clone": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmpiwyok9d_/.artel/canary-test-tmp/artel-canary-qpj_xc03", "origin": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmpiwyok9d_/.artel/canary-test-tmp/artel-canary-origin-8gd0jf5v", "suite_pid": 82982, "suite_pgid": 82982, "drive_pid": 82983, "drive_pgid": 82983, "drive_ignored": {"SIGTERM": false, "SIGHUP": false}, "alive_before_signal": {"suite": true, "drive": true}, "sigint_ignored_at_delivery": false, "delivered": true}, "stdout": "[canary] прогон 20261219T150509Z: 1 задач из пула /private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmpiwyok9d_/.artel/canary-test-tmp/canary-early-home-w9dgbm2l/.artel-canary в порядке прогона: fixture861260; целевой sha 290c98dbac93383391bdc35ca9a62040c5ac3052 (явный --sha), набор default (analyst → claude-opus-5, spec_auditor → claude-opus-5, test_author → claude-opus-5, developer → claude-opus-5, reviewer → claude-opus-5; источник: шаблон — слой пульта не прочитан: /private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmpiwyok9d_/.artel/models.yaml не найден)\n", "stderr": ""}
~~~

tasks/01MA6YHDVED2GVQY3H08E8H38Z/acceptance_tests/test_signal_row_matrix.py::test_ac7_exact_delta_for_each_early_signal[before_fork-SIGTERM-1] passed
~~~text
зерно: 960116170
наблюдение: {"clone": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmppnstnx4n/.artel/canary-test-tmp/artel-canary-8jlajx5i", "origin": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmppnstnx4n/.artel/canary-test-tmp/artel-canary-origin-q7vdksec", "suite_pid": 83164, "suite_pgid": 83164, "sigint_ignored_at_delivery": false, "delivered": true, "drive_pid": 83165, "drive_pgid": 83165, "drive_ignored": {"SIGTERM": false, "SIGHUP": false}}
{"mode": "before_fork", "signal": "SIGTERM", "before": [], "after": [{"id": 1, "run_stamp": "20261219T150513Z", "title": "fixture938838", "task_id": null, "steps": 0, "cost_usd": 0.0, "review_iterations": 0, "escalations": 0, "outcome": "оборвана сигналом SIGTERM", "expected_escalation": null, "actual_escalation": 0, "marker_mismatch": 0, "created_at": "2026-12-19 15:05:16Z", "main_sha": "62551d774a0e436185c370a299a436ade1a90689", "verdict": "red", "set_name": "default", "models_summary": "analyst → claude-opus-5, spec_auditor → claude-opus-5, test_author → claude-opus-5, developer → claude-opus-5, reviewer → claude-opus-5; источник: шаблон — слой пульта не прочитан: /private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmppnstnx4n/.artel/models.yaml не найден", "acceptance_route": null, "autogate_refusal": null, "escalation_roles": null}], "code": 143, "state": {"clone": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmppnstnx4n/.artel/canary-test-tmp/artel-canary-8jlajx5i", "origin": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmppnstnx4n/.artel/canary-test-tmp/artel-canary-origin-q7vdksec", "suite_pid": 83164, "suite_pgid": 83164, "sigint_ignored_at_delivery": false, "delivered": true, "drive_pid": 83165, "drive_pgid": 83165, "drive_ignored": {"SIGTERM": false, "SIGHUP": false}}, "stdout": "[canary] прогон 20261219T150513Z: 1 задач из пула /private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmppnstnx4n/.artel/canary-test-tmp/canary-early-home-b51m_6ez/.artel-canary в порядке прогона: fixture938838; целевой sha 62551d774a0e436185c370a299a436ade1a90689 (явный --sha), набор default (analyst → claude-opus-5, spec_auditor → claude-opus-5, test_author → claude-opus-5, developer → claude-opus-5, reviewer → claude-opus-5; источник: шаблон — слой пульта не прочитан: /private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmppnstnx4n/.artel/models.yaml не найден)\n", "stderr": ""}
~~~

tasks/01MA6YHDVED2GVQY3H08E8H38Z/acceptance_tests/test_signal_row_matrix.py::test_ac7_exact_delta_for_each_early_signal[before_fork-SIGHUP-1] passed
~~~text
зерно: 586869416
наблюдение: {"clone": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmpij2bmco0/.artel/canary-test-tmp/artel-canary-x9dkk3t0", "origin": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmpij2bmco0/.artel/canary-test-tmp/artel-canary-origin-71xg5seo", "suite_pid": 83357, "suite_pgid": 83357, "sigint_ignored_at_delivery": false, "delivered": true, "drive_pid": 83358, "drive_pgid": 83358, "drive_ignored": {"SIGTERM": false, "SIGHUP": false}}
{"mode": "before_fork", "signal": "SIGHUP", "before": [], "after": [{"id": 1, "run_stamp": "20261219T150516Z", "title": "fixture239360", "task_id": null, "steps": 0, "cost_usd": 0.0, "review_iterations": 0, "escalations": 0, "outcome": "оборвана сигналом SIGHUP", "expected_escalation": null, "actual_escalation": 0, "marker_mismatch": 0, "created_at": "2026-12-19 15:05:20Z", "main_sha": "4975dedd01a838d0b928dcc73a99ea0fe3fb7d8a", "verdict": "red", "set_name": "default", "models_summary": "analyst → claude-opus-5, spec_auditor → claude-opus-5, test_author → claude-opus-5, developer → claude-opus-5, reviewer → claude-opus-5; источник: шаблон — слой пульта не прочитан: /private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmpij2bmco0/.artel/models.yaml не найден", "acceptance_route": null, "autogate_refusal": null, "escalation_roles": null}], "code": 129, "state": {"clone": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmpij2bmco0/.artel/canary-test-tmp/artel-canary-x9dkk3t0", "origin": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmpij2bmco0/.artel/canary-test-tmp/artel-canary-origin-71xg5seo", "suite_pid": 83357, "suite_pgid": 83357, "sigint_ignored_at_delivery": false, "delivered": true, "drive_pid": 83358, "drive_pgid": 83358, "drive_ignored": {"SIGTERM": false, "SIGHUP": false}}, "stdout": "[canary] прогон 20261219T150516Z: 1 задач из пула /private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmpij2bmco0/.artel/canary-test-tmp/canary-early-home-nf27jehb/.artel-canary в порядке прогона: fixture239360; целевой sha 4975dedd01a838d0b928dcc73a99ea0fe3fb7d8a (явный --sha), набор default (analyst → claude-opus-5, spec_auditor → claude-opus-5, test_author → claude-opus-5, developer → claude-opus-5, reviewer → claude-opus-5; источник: шаблон — слой пульта не прочитан: /private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmpij2bmco0/.artel/models.yaml не найден)\n", "stderr": ""}
~~~

tasks/01MA6YHDVED2GVQY3H08E8H38Z/acceptance_tests/test_signal_row_matrix.py::test_ac7_exact_delta_for_each_early_signal[raise_oserror-SIGTERM-1] passed
~~~text
зерно: 1022488681
наблюдение: {"clone": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmpsieyh_v4/.artel/canary-test-tmp/artel-canary-rv4_iz9s", "origin": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmpsieyh_v4/.artel/canary-test-tmp/artel-canary-origin-5sdm5yr8", "sigint_ignored_at_delivery": false, "delivered": true}
{"mode": "raise_oserror", "signal": "SIGTERM", "before": [], "after": [{"id": 1, "run_stamp": "20261219T150520Z", "title": "fixture545699", "task_id": null, "steps": 0, "cost_usd": 0.0, "review_iterations": 0, "escalations": 0, "outcome": "оборвана сигналом SIGTERM", "expected_escalation": null, "actual_escalation": 0, "marker_mismatch": 0, "created_at": "2026-12-19 15:05:20Z", "main_sha": "ba47c43723dc401054846a7a6ed6b3cb19c7b794", "verdict": "red", "set_name": "default", "models_summary": "analyst → claude-opus-5, spec_auditor → claude-opus-5, test_author → claude-opus-5, developer → claude-opus-5, reviewer → claude-opus-5; источник: шаблон — слой пульта не прочитан: /private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmpsieyh_v4/.artel/models.yaml не найден", "acceptance_route": null, "autogate_refusal": null, "escalation_roles": null}], "code": 143, "state": {"clone": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmpsieyh_v4/.artel/canary-test-tmp/artel-canary-rv4_iz9s", "origin": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmpsieyh_v4/.artel/canary-test-tmp/artel-canary-origin-5sdm5yr8", "sigint_ignored_at_delivery": false, "delivered": true}, "stdout": "[canary] прогон 20261219T150520Z: 1 задач из пула /private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmpsieyh_v4/.artel/canary-test-tmp/canary-early-home-jy7asvau/.artel-canary в порядке прогона: fixture545699; целевой sha ba47c43723dc401054846a7a6ed6b3cb19c7b794 (явный --sha), набор default (analyst → claude-opus-5, spec_auditor → claude-opus-5, test_author → claude-opus-5, developer → claude-opus-5, reviewer → claude-opus-5; источник: шаблон — слой пульта не прочитан: /private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmpsieyh_v4/.artel/models.yaml не найден)\n", "stderr": ""}
~~~

tasks/01MA6YHDVED2GVQY3H08E8H38Z/acceptance_tests/test_signal_row_matrix.py::test_ac7_exact_delta_for_each_early_signal[raise_runtime-SIGTERM-1] passed
~~~text
зерно: 175474630
наблюдение: {"clone": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmppsui63f5/.artel/canary-test-tmp/artel-canary-4a4b6r5m", "origin": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmppsui63f5/.artel/canary-test-tmp/artel-canary-origin-0zt2k7u0", "sigint_ignored_at_delivery": false, "delivered": true}
{"mode": "raise_runtime", "signal": "SIGTERM", "before": [], "after": [{"id": 1, "run_stamp": "20261219T150520Z", "title": "fixture375002", "task_id": null, "steps": 0, "cost_usd": 0.0, "review_iterations": 0, "escalations": 0, "outcome": "оборвана сигналом SIGTERM", "expected_escalation": null, "actual_escalation": 0, "marker_mismatch": 0, "created_at": "2026-12-19 15:05:20Z", "main_sha": "ba47c43723dc401054846a7a6ed6b3cb19c7b794", "verdict": "red", "set_name": "default", "models_summary": "analyst → claude-opus-5, spec_auditor → claude-opus-5, test_author → claude-opus-5, developer → claude-opus-5, reviewer → claude-opus-5; источник: шаблон — слой пульта не прочитан: /private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmppsui63f5/.artel/models.yaml не найден", "acceptance_route": null, "autogate_refusal": null, "escalation_roles": null}], "code": 143, "state": {"clone": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmppsui63f5/.artel/canary-test-tmp/artel-canary-4a4b6r5m", "origin": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmppsui63f5/.artel/canary-test-tmp/artel-canary-origin-0zt2k7u0", "sigint_ignored_at_delivery": false, "delivered": true}, "stdout": "[canary] прогон 20261219T150520Z: 1 задач из пула /private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmppsui63f5/.artel/canary-test-tmp/canary-early-home-e7_d8lp_/.artel-canary в порядке прогона: fixture375002; целевой sha ba47c43723dc401054846a7a6ed6b3cb19c7b794 (явный --sha), набор default (analyst → claude-opus-5, spec_auditor → claude-opus-5, test_author → claude-opus-5, developer → claude-opus-5, reviewer → claude-opus-5; источник: шаблон — слой пульта не прочитан: /private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmppsui63f5/.artel/models.yaml не найден)\n", "stderr": ""}
~~~

tasks/01MA6YHDVED2GVQY3H08E8H38Z/acceptance_tests/test_signal_row_matrix.py::test_ac7_exact_delta_for_each_early_signal[after_fork-SIGINT-0] passed
~~~text
зерно: 345608277
наблюдение: {"clone": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmprmg8pmrw/.artel/canary-test-tmp/artel-canary-1ooo3w00", "origin": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmprmg8pmrw/.artel/canary-test-tmp/artel-canary-origin-lsfccpba", "suite_pid": 83709, "suite_pgid": 83709, "drive_pid": 83710, "drive_pgid": 83710, "drive_ignored": {"SIGTERM": false, "SIGHUP": false}, "alive_before_signal": {"suite": true, "drive": true}, "sigint_ignored_at_delivery": false, "delivered": true}
{"mode": "after_fork", "signal": "SIGINT", "before": [], "after": [], "code": -2, "state": {"clone": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmprmg8pmrw/.artel/canary-test-tmp/artel-canary-1ooo3w00", "origin": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmprmg8pmrw/.artel/canary-test-tmp/artel-canary-origin-lsfccpba", "suite_pid": 83709, "suite_pgid": 83709, "drive_pid": 83710, "drive_pgid": 83710, "drive_ignored": {"SIGTERM": false, "SIGHUP": false}, "alive_before_signal": {"suite": true, "drive": true}, "sigint_ignored_at_delivery": false, "delivered": true}, "stdout": "[canary] прогон 20261219T150521Z: 1 задач из пула /private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmprmg8pmrw/.artel/canary-test-tmp/canary-early-home-xckqa8xz/.artel-canary в порядке прогона: fixture729670; целевой sha 595f2016511c2c4b7e9353d2cdcf3b11bf6fcacd (явный --sha), набор default (analyst → claude-opus-5, spec_auditor → claude-opus-5, test_author → claude-opus-5, developer → claude-opus-5, reviewer → claude-opus-5; источник: шаблон — слой пульта не прочитан: /private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmprmg8pmrw/.artel/models.yaml не найден)\n", "stderr": "Traceback (most recent call last):\n  File \"<string>\", line 114, in <module>\n    artel.main()\n    ~~~~~~~~~~^^\n  File \"/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/ctrl/.artel/projects/artel/worktrees/01MA6YHDVED2GVQY3H08E8H38Z/orchestrator/artel.py\", line 2989, in main\n    _run_without_role_git(fn)\n    ~~~~~~~~~~~~~~~~~~~~~^^^^\n  File \"/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/ctrl/.artel/projects/artel/worktrees/01MA6YHDVED2GVQY3H08E8H38Z/orchestrator/artel.py\", line 3001, in _run_without_role_git\n    fn()\n    ~~^^\n  File \"/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/ctrl/.artel/projects/artel/worktrees/01MA6YHDVED2GVQY3H08E8H38Z/orchestrator/artel.py\", line 2924, in <lambda>\n    \"canary\": lambda: _cmd_canary(rest),\n                      ~~~~~~~~~~~^^^^^^\n  File \"/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/ctrl/.artel/projects/artel/worktrees/01MA6YHDVED2GVQY3H08E8H38Z/orchestrator/artel.py\", line 1879, in _cmd_canary\n    canary.cmd_canary(k=_k_arg(rest), sha=_sha_arg(rest),\n    ~~~~~~~~~~~~~~~~~^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^\n                      set_name=_set_arg(rest),\n                      ^^^^^^^^^^^^^^^^^^^^^^^^\n                      templates=_template_arg(rest), **options)\n                      ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^\n  File \"/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/ctrl/.artel/projects/artel/worktrees/01MA6YHDVED2GVQY3H08E8H38Z/orchestrator/canary.py\", line 3625, in cmd_canary\n    _run_one_task(template_path, run_stamp,\n    ~~~~~~~~~~~~~^^^^^^^^^^^^^^^^^^^^^^^^^^\n                  config.CANARY_DEVIATION_RATIO,\n                  ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^\n                  target_sha, sha_label, plan, codex_auth)\n                  ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^\n  File \"/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/ctrl/.artel/projects/artel/worktrees/01MA6YHDVED2GVQY3H08E8H38Z/orchestrator/canary.py\", line 2905, in _run_one_task\n    normal_outcome, diag_dir) = _run_task_in_ephemeral_clone(\n                                ~~~~~~~~~~~~~~~~~~~~~~~~~~~~^\n       template_path, run_stamp, explicit_target_sha, outer_root,\n       ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^\n       plan.layer_text, **phase_one_extra)\n       ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^\n  File \"/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/ctrl/.artel/projects/artel/worktrees/01MA6YHDVED2GVQY3H08E8H38Z/orchestrator/canary.py\", line 2487, in _run_task_in_ephemeral_clone\n    returncode, log_text, result_path = _drive_in_clone(dest,\n                                        ~~~~~~~~~~~~~~~^^^^^^\n                                                        template_path)\n                                                        ^^^^^^^^^^^^^^\n  File \"/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/ctrl/.artel/projects/artel/worktrees/01MA6YHDVED2GVQY3H08E8H38Z/orchestrator/canary.py\", line 2626, in _drive_in_clone\n    deferral.release()\n    ~~~~~~~~~~~~~~~~^^\n  File \"/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/ctrl/.artel/projects/artel/worktrees/01MA6YHDVED2GVQY3H08E8H38Z/orchestrator/canary.py\", line 2565, in release\n    signal.raise_signal(signum)\n    ~~~~~~~~~~~~~~~~~~~^^^^^^^^\nKeyboardInterrupt\n"}
~~~

tasks/01MA6YHDVED2GVQY3H08E8H38Z/acceptance_tests/test_signal_row_matrix.py::test_ac7_ignored_sigint_has_one_row_in_each_run_and_equal_outcomes passed
~~~text
зерно: 587684152
наблюдение: {"clone": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmp1ekhoan_/.artel/canary-test-tmp/artel-canary-bae0y2rr", "origin": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmp1ekhoan_/.artel/canary-test-tmp/artel-canary-origin-g9a0fwa_", "suite_pid": 83892, "suite_pgid": 83892, "drive_pid": 83893, "drive_pgid": 83893, "drive_ignored": {"SIGTERM": false, "SIGHUP": false}, "alive_before_signal": {"suite": true, "drive": true}}
{"signal": null, "before": [], "after": [{"id": 1, "run_stamp": "20261219T150524Z", "title": "fixture182130", "task_id": null, "steps": 0, "cost_usd": 0.0, "review_iterations": 0, "escalations": 0, "outcome": "drive_failed", "expected_escalation": null, "actual_escalation": 0, "marker_mismatch": 0, "created_at": "2026-12-19 15:05:25Z", "main_sha": null, "verdict": "red", "set_name": "default", "models_summary": "analyst → claude-opus-5, spec_auditor → claude-opus-5, test_author → claude-opus-5, developer → claude-opus-5, reviewer → claude-opus-5; источник: шаблон — слой пульта не прочитан: /private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmp1ekhoan_/.artel/models.yaml не найден", "acceptance_route": null, "autogate_refusal": null, "escalation_roles": null}], "code": 0, "state": {"clone": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmp1ekhoan_/.artel/canary-test-tmp/artel-canary-bae0y2rr", "origin": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmp1ekhoan_/.artel/canary-test-tmp/artel-canary-origin-g9a0fwa_", "suite_pid": 83892, "suite_pgid": 83892, "drive_pid": 83893, "drive_pgid": 83893, "drive_ignored": {"SIGTERM": false, "SIGHUP": false}, "alive_before_signal": {"suite": true, "drive": true}}, "stdout": "[canary] прогон 20261219T150524Z: 1 задач из пула /private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmp1ekhoan_/.artel/canary-test-tmp/canary-early-home-a23g28i4/.artel-canary в порядке прогона: fixture182130; целевой sha bd29b79c1b50c08a172fde1983c14fafa30b1f10 (явный --sha), набор default (analyst → claude-opus-5, spec_auditor → claude-opus-5, test_author → claude-opus-5, developer → claude-opus-5, reviewer → claude-opus-5; источник: шаблон — слой пульта не прочитан: /private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmp1ekhoan_/.artel/models.yaml не найден)\n[canary] fixture182130: учебная задача шаблона fixture182130 не доведена — процесс клона не записал результат canary-drive-result.json (No such file or directory); прогон красный\n  диагностика: /private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmp1ekhoan_/.artel/canary/20261219T150524Z/fixture182130\n[canary] прогон 20261219T150524Z завершён\n", "stderr": ""}
наблюдение: {"clone": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmp1ekhoan_/.artel/canary-test-tmp/artel-canary-_2s2tb1g", "origin": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmp1ekhoan_/.artel/canary-test-tmp/artel-canary-origin-ofo5joj7", "suite_pid": 83996, "suite_pgid": 83996, "drive_pid": 83997, "drive_pgid": 83997, "drive_ignored": {"SIGTERM": false, "SIGHUP": false}, "alive_before_signal": {"suite": true, "drive": true}, "sigint_ignored_at_delivery": true, "delivered": true}
{"signal": 2, "before": [{"id": 1, "run_stamp": "20261219T150524Z", "title": "fixture182130", "task_id": null, "steps": 0, "cost_usd": 0.0, "review_iterations": 0, "escalations": 0, "outcome": "drive_failed", "expected_escalation": null, "actual_escalation": 0, "marker_mismatch": 0, "created_at": "2026-12-19 15:05:25Z", "main_sha": null, "verdict": "red", "set_name": "default", "models_summary": "analyst → claude-opus-5, spec_auditor → claude-opus-5, test_author → claude-opus-5, developer → claude-opus-5, reviewer → claude-opus-5; источник: шаблон — слой пульта не прочитан: /private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmp1ekhoan_/.artel/models.yaml не найден", "acceptance_route": null, "autogate_refusal": null, "escalation_roles": null}], "after": [{"id": 1, "run_stamp": "20261219T150524Z", "title": "fixture182130", "task_id": null, "steps": 0, "cost_usd": 0.0, "review_iterations": 0, "escalations": 0, "outcome": "drive_failed", "expected_escalation": null, "actual_escalation": 0, "marker_mismatch": 0, "created_at": "2026-12-19 15:05:25Z", "main_sha": null, "verdict": "red", "set_name": "default", "models_summary": "analyst → claude-opus-5, spec_auditor → claude-opus-5, test_author → claude-opus-5, developer → claude-opus-5, reviewer → claude-opus-5; источник: шаблон — слой пульта не прочитан: /private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmp1ekhoan_/.artel/models.yaml не найден", "acceptance_route": null, "autogate_refusal": null, "escalation_roles": null}, {"id": 2, "run_stamp": "20261219T150525Z", "title": "fixture182130", "task_id": null, "steps": 0, "cost_usd": 0.0, "review_iterations": 0, "escalations": 0, "outcome": "drive_failed", "expected_escalation": null, "actual_escalation": 0, "marker_mismatch": 0, "created_at": "2026-12-19 15:05:25Z", "main_sha": null, "verdict": "red", "set_name": "default", "models_summary": "analyst → claude-opus-5, spec_auditor → claude-opus-5, test_author → claude-opus-5, developer → claude-opus-5, reviewer → claude-opus-5; источник: шаблон — слой пульта не прочитан: /private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmp1ekhoan_/.artel/models.yaml не найден", "acceptance_route": null, "autogate_refusal": null, "escalation_roles": null}], "code": 0, "state": {"clone": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmp1ekhoan_/.artel/canary-test-tmp/artel-canary-_2s2tb1g", "origin": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmp1ekhoan_/.artel/canary-test-tmp/artel-canary-origin-ofo5joj7", "suite_pid": 83996, "suite_pgid": 83996, "drive_pid": 83997, "drive_pgid": 83997, "drive_ignored": {"SIGTERM": false, "SIGHUP": false}, "alive_before_signal": {"suite": true, "drive": true}, "sigint_ignored_at_delivery": true, "delivered": true}, "stdout": "[canary] прогон 20261219T150525Z: 1 задач из пула /private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmp1ekhoan_/.artel/canary-test-tmp/canary-early-home-a23g28i4/.artel-canary в порядке прогона: fixture182130; целевой sha bd29b79c1b50c08a172fde1983c14fafa30b1f10 (явный --sha), набор default (analyst → claude-opus-5, spec_auditor → claude-opus-5, test_author → claude-opus-5, developer → claude-opus-5, reviewer → claude-opus-5; источник: шаблон — слой пульта не прочитан: /private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmp1ekhoan_/.artel/models.yaml не найден)\n[canary] fixture182130: учебная задача шаблона fixture182130 не доведена — процесс клона не записал результат canary-drive-result.json (No such file or directory); прогон красный\n  диагностика: /private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmp1ekhoan_/.artel/canary/20261219T150525Z/fixture182130\n[canary] прогон 20261219T150525Z завершён\n", "stderr": ""}
~~~

tasks/01MA6YHDVED2GVQY3H08E8H38Z/acceptance_tests/test_signal_row_matrix.py::test_ac7_lifecycle_signal_has_exactly_one_own_non_green_row[SIGTERM] passed
~~~text
зерно: 715688880
{"signal": "SIGTERM", "before": [], "after": [{"id": 1, "run_stamp": "20261219T150525Z", "title": "fixture", "task_id": null, "steps": 0, "cost_usd": 0.0, "review_iterations": 0, "escalations": 0, "outcome": "оборвана сигналом SIGTERM", "expected_escalation": null, "actual_escalation": 0, "marker_mismatch": 0, "created_at": "2026-12-19 15:05:29Z", "main_sha": "b7666613c9f5bd9451897d462ecf089f9c22acf0", "verdict": "red", "set_name": "default", "models_summary": "analyst → claude-opus-5, spec_auditor → claude-opus-5, test_author → claude-opus-5, developer → claude-opus-5, reviewer → claude-opus-5; источник: шаблон — слой пульта не прочитан: /private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmp7enateer/.artel/models.yaml не найден", "acceptance_route": null, "autogate_refusal": null, "escalation_roles": null}], "state": {"clone": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmp7enateer/.artel/canary-test-tmp/artel-canary-exb4_bp_", "origin": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmp7enateer/.artel/canary-test-tmp/artel-canary-origin-x4mdadct", "suite_pid": 84025, "drive_pid": 84027, "alive_before_signal": {"suite": true, "drive": true}}}
~~~

tasks/01MA6YHDVED2GVQY3H08E8H38Z/acceptance_tests/test_signal_row_matrix.py::test_ac7_lifecycle_signal_has_exactly_one_own_non_green_row[SIGHUP] passed
~~~text
зерно: 403324623
{"signal": "SIGHUP", "before": [], "after": [{"id": 1, "run_stamp": "20261219T150529Z", "title": "fixture", "task_id": null, "steps": 0, "cost_usd": 0.0, "review_iterations": 0, "escalations": 0, "outcome": "оборвана сигналом SIGHUP", "expected_escalation": null, "actual_escalation": 0, "marker_mismatch": 0, "created_at": "2026-12-19 15:05:32Z", "main_sha": "bccc3318a12f78b576d06067469658f0775bcceb", "verdict": "red", "set_name": "default", "models_summary": "analyst → claude-opus-5, spec_auditor → claude-opus-5, test_author → claude-opus-5, developer → claude-opus-5, reviewer → claude-opus-5; источник: шаблон — слой пульта не прочитан: /private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmp5560cjjg/.artel/models.yaml не найден", "acceptance_route": null, "autogate_refusal": null, "escalation_roles": null}], "state": {"clone": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmp5560cjjg/.artel/canary-test-tmp/artel-canary-zp6qsrl2", "origin": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmp5560cjjg/.artel/canary-test-tmp/artel-canary-origin-us0c9ij8", "suite_pid": 84098, "drive_pid": 84100, "alive_before_signal": {"suite": true, "drive": true}}}
~~~

tasks/01MA6YHDVED2GVQY3H08E8H38Z/acceptance_tests/test_signal_row_matrix.py::test_ac7_timeout_measurement_reuses_the_single_ac3_scenario passed
~~~text
{"input": "sequential-timeout", "before": [], "after": [{"id": 1, "run_stamp": "20261219T150533Z", "title": "first", "task_id": null, "steps": 0, "cost_usd": 0.0, "review_iterations": 0, "escalations": 0, "outcome": "drive_failed", "expected_escalation": null, "actual_escalation": 0, "marker_mismatch": 0, "created_at": "2026-12-19 15:05:39Z", "main_sha": null, "verdict": "red", "set_name": "default", "models_summary": "analyst → claude-opus-5, test_author → claude-opus-5, developer → claude-opus-5, reviewer → claude-opus-5, spec_auditor → claude-opus-5; источник: слой пульта", "acceptance_route": null, "autogate_refusal": null, "escalation_roles": null}]}
~~~

### Свидетельства test_legacy_compatibility.py

tasks/01MA6YHDVED2GVQY3H08E8H38Z/acceptance_tests/test_legacy_compatibility.py::test_ac6_old_argv_and_success_result_are_independent_of_cleanup_confirmation passed
~~~text
{"profile": false, "confirmed": false, "argv": ["/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/ctrl/.artel/venv/bin/python3", "-m", "orchestrator.canary_drive", "--template", "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmpv1a2h65l/.artel/compat-home/legacy.md", "--result", "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmpv1a2h65l/.artel/compat-tmp/artel-canary-buki4rne/.artel/canary-drive-result.json", "--venv-dir", "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/ctrl/.artel/projects/artel/worktrees/01MA6YHDVED2GVQY3H08E8H38Z/.artel/venv"], "run_id": "6df7f3e280844e379180eff996a2f5a2", "sha": "3cce4d1c645c0ca3ad20787b77b117b1b3ebaa76", "code": 0, "result": {"payload": {"task_id": "01LEGACYFIXTURE", "head": "3cce4d1c645c0ca3ad20787b77b117b1b3ebaa76", "outcome": "killed", "escalated": false, "steps": [], "metrics": {"steps": 1, "cost_usd": 0.0, "review_iterations": 0, "escalations": [], "dev_retries": 0, "outcome": "killed", "kill_note": "штатно", "test_author_visited": false, "ceiling_exhausted": false, "ceiling_raise": null}}, "message": null, "argv": ["--template", "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmpv1a2h65l/.artel/compat-home/legacy.md", "--result", "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmpv1a2h65l/.artel/compat-tmp/artel-canary-buki4rne/.artel/canary-drive-result.json", "--venv-dir", "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/ctrl/.artel/projects/artel/worktrees/01MA6YHDVED2GVQY3H08E8H38Z/.artel/venv"], "cwd": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmpv1a2h65l/.artel/compat-tmp/artel-canary-buki4rne", "mark": "проверяемый коммит"}, "accepted": [{"raw": "{\"task_id\": \"01LEGACYFIXTURE\", \"head\": \"3cce4d1c645c0ca3ad20787b77b117b1b3ebaa76\", \"outcome\": \"killed\", \"escalated\": false, \"steps\": [], \"metrics\": {\"steps\": 1, \"cost_usd\": 0.0, \"review_iterations\": 0, \"escalations\": [], \"dev_retries\": 0, \"outcome\": \"killed\", \"kill_note\": \"штатно\", \"test_author_visited\": false, \"ceiling_exhausted\": false, \"ceiling_raise\": null}}", "value": {"task_id": "01LEGACYFIXTURE", "head": "3cce4d1c645c0ca3ad20787b77b117b1b3ebaa76", "outcome": "killed", "escalated": false, "steps": [], "metrics": {"steps": 1, "cost_usd": 0.0, "review_iterations": 0, "escalations": [], "dev_retries": 0, "outcome": "killed", "kill_note": "штатно", "test_author_visited": false, "ceiling_exhausted": false, "ceiling_raise": null}}, "problem": null}], "decisions": [{"run": {"run_id": "6df7f3e280844e379180eff996a2f5a2", "clone": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmpv1a2h65l/.artel/compat-tmp/artel-canary-buki4rne", "origin": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmpv1a2h65l/.artel/compat-tmp/artel-canary-origin-3o_k37ql", "process_state": "started"}, "confirmation": null, "result": {"remove": false, "reason": "unconfirmed"}}], "clone_exists": true, "origin_exists": true, "diagnostics": "[canary] безопасная уборка неизвестна (unconfirmed); удаление запрещено: /private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmpv1a2h65l/.artel/compat-tmp/artel-canary-buki4rne; /private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmpv1a2h65l/.artel/compat-tmp/artel-canary-origin-3o_k37ql; сведения: /private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmpv1a2h65l/.artel/canary-cleanup/6df7f3e280844e379180eff996a2f5a2.json\n"}
{"profile": false, "confirmed": true, "argv": ["/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/ctrl/.artel/venv/bin/python3", "-m", "orchestrator.canary_drive", "--template", "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmpv1a2h65l/.artel/compat-home/legacy.md", "--result", "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmpv1a2h65l/.artel/compat-tmp/artel-canary-lqx8mmwj/.artel/canary-drive-result.json", "--venv-dir", "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/ctrl/.artel/projects/artel/worktrees/01MA6YHDVED2GVQY3H08E8H38Z/.artel/venv"], "run_id": "e5ea7b86dc064acbb03022e586df62e4", "sha": "3cce4d1c645c0ca3ad20787b77b117b1b3ebaa76", "code": 0, "result": {"payload": {"task_id": "01LEGACYFIXTURE", "head": "3cce4d1c645c0ca3ad20787b77b117b1b3ebaa76", "outcome": "killed", "escalated": false, "steps": [], "metrics": {"steps": 1, "cost_usd": 0.0, "review_iterations": 0, "escalations": [], "dev_retries": 0, "outcome": "killed", "kill_note": "штатно", "test_author_visited": false, "ceiling_exhausted": false, "ceiling_raise": null}}, "message": {"source_run_id": "e5ea7b86dc064acbb03022e586df62e4", "run_id": "e5ea7b86dc064acbb03022e586df62e4", "clone": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmpv1a2h65l/.artel/compat-tmp/artel-canary-lqx8mmwj", "origin": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmpv1a2h65l/.artel/compat-tmp/artel-canary-origin-2ac8q04m", "final": true, "role_state": "never_started"}, "argv": ["--template", "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmpv1a2h65l/.artel/compat-home/legacy.md", "--result", "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmpv1a2h65l/.artel/compat-tmp/artel-canary-lqx8mmwj/.artel/canary-drive-result.json", "--venv-dir", "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/ctrl/.artel/projects/artel/worktrees/01MA6YHDVED2GVQY3H08E8H38Z/.artel/venv"], "cwd": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmpv1a2h65l/.artel/compat-tmp/artel-canary-lqx8mmwj", "mark": "проверяемый коммит"}, "accepted": [{"raw": "{\"task_id\": \"01LEGACYFIXTURE\", \"head\": \"3cce4d1c645c0ca3ad20787b77b117b1b3ebaa76\", \"outcome\": \"killed\", \"escalated\": false, \"steps\": [], \"metrics\": {\"steps\": 1, \"cost_usd\": 0.0, \"review_iterations\": 0, \"escalations\": [], \"dev_retries\": 0, \"outcome\": \"killed\", \"kill_note\": \"штатно\", \"test_author_visited\": false, \"ceiling_exhausted\": false, \"ceiling_raise\": null}}", "value": {"task_id": "01LEGACYFIXTURE", "head": "3cce4d1c645c0ca3ad20787b77b117b1b3ebaa76", "outcome": "killed", "escalated": false, "steps": [], "metrics": {"steps": 1, "cost_usd": 0.0, "review_iterations": 0, "escalations": [], "dev_retries": 0, "outcome": "killed", "kill_note": "штатно", "test_author_visited": false, "ceiling_exhausted": false, "ceiling_raise": null}}, "problem": null}], "decisions": [{"run": {"run_id": "e5ea7b86dc064acbb03022e586df62e4", "clone": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmpv1a2h65l/.artel/compat-tmp/artel-canary-lqx8mmwj", "origin": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmpv1a2h65l/.artel/compat-tmp/artel-canary-origin-2ac8q04m", "process_state": "started"}, "confirmation": {"source_run_id": "e5ea7b86dc064acbb03022e586df62e4", "run_id": "e5ea7b86dc064acbb03022e586df62e4", "clone": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmpv1a2h65l/.artel/compat-tmp/artel-canary-lqx8mmwj", "origin": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmpv1a2h65l/.artel/compat-tmp/artel-canary-origin-2ac8q04m", "final": true, "role_state": "never_started"}, "result": {"remove": true, "reason": "confirmed"}}], "clone_exists": false, "origin_exists": false, "diagnostics": ""}
{"profile": true, "confirmed": false, "argv": ["/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/ctrl/.artel/venv/bin/python3", "-m", "orchestrator.canary_drive", "--template", "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmpv1a2h65l/.artel/compat-home/legacy.md", "--result", "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmpv1a2h65l/.artel/compat-tmp/artel-canary-ippbkv5y/.artel/canary-drive-result.json", "--venv-dir", "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/ctrl/.artel/projects/artel/worktrees/01MA6YHDVED2GVQY3H08E8H38Z/.artel/venv", "--codex-home", "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmpv1a2h65l/.artel/compat-home/.artel-canary-codex/.codex"], "run_id": "d29e91330001429b84ae2d7e10d1095b", "sha": "3cce4d1c645c0ca3ad20787b77b117b1b3ebaa76", "code": 0, "result": {"payload": {"task_id": "01LEGACYFIXTURE", "head": "3cce4d1c645c0ca3ad20787b77b117b1b3ebaa76", "outcome": "killed", "escalated": false, "steps": [], "metrics": {"steps": 1, "cost_usd": 0.0, "review_iterations": 0, "escalations": [], "dev_retries": 0, "outcome": "killed", "kill_note": "штатно", "test_author_visited": false, "ceiling_exhausted": false, "ceiling_raise": null}}, "message": null, "argv": ["--template", "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmpv1a2h65l/.artel/compat-home/legacy.md", "--result", "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmpv1a2h65l/.artel/compat-tmp/artel-canary-ippbkv5y/.artel/canary-drive-result.json", "--venv-dir", "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/ctrl/.artel/projects/artel/worktrees/01MA6YHDVED2GVQY3H08E8H38Z/.artel/venv", "--codex-home", "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmpv1a2h65l/.artel/compat-home/.artel-canary-codex/.codex"], "cwd": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmpv1a2h65l/.artel/compat-tmp/artel-canary-ippbkv5y", "mark": "проверяемый коммит"}, "accepted": [{"raw": "{\"task_id\": \"01LEGACYFIXTURE\", \"head\": \"3cce4d1c645c0ca3ad20787b77b117b1b3ebaa76\", \"outcome\": \"killed\", \"escalated\": false, \"steps\": [], \"metrics\": {\"steps\": 1, \"cost_usd\": 0.0, \"review_iterations\": 0, \"escalations\": [], \"dev_retries\": 0, \"outcome\": \"killed\", \"kill_note\": \"штатно\", \"test_author_visited\": false, \"ceiling_exhausted\": false, \"ceiling_raise\": null}}", "value": {"task_id": "01LEGACYFIXTURE", "head": "3cce4d1c645c0ca3ad20787b77b117b1b3ebaa76", "outcome": "killed", "escalated": false, "steps": [], "metrics": {"steps": 1, "cost_usd": 0.0, "review_iterations": 0, "escalations": [], "dev_retries": 0, "outcome": "killed", "kill_note": "штатно", "test_author_visited": false, "ceiling_exhausted": false, "ceiling_raise": null}}, "problem": null}], "decisions": [{"run": {"run_id": "d29e91330001429b84ae2d7e10d1095b", "clone": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmpv1a2h65l/.artel/compat-tmp/artel-canary-ippbkv5y", "origin": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmpv1a2h65l/.artel/compat-tmp/artel-canary-origin-1ffnjbzy", "process_state": "started"}, "confirmation": null, "result": {"remove": false, "reason": "unconfirmed"}}], "clone_exists": true, "origin_exists": true, "diagnostics": "[canary] безопасная уборка неизвестна (unconfirmed); удаление запрещено: /private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmpv1a2h65l/.artel/compat-tmp/artel-canary-ippbkv5y; /private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmpv1a2h65l/.artel/compat-tmp/artel-canary-origin-1ffnjbzy; сведения: /private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmpv1a2h65l/.artel/canary-cleanup/d29e91330001429b84ae2d7e10d1095b.json\n"}
{"profile": true, "confirmed": true, "argv": ["/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/ctrl/.artel/venv/bin/python3", "-m", "orchestrator.canary_drive", "--template", "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmpv1a2h65l/.artel/compat-home/legacy.md", "--result", "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmpv1a2h65l/.artel/compat-tmp/artel-canary-fq4fuqys/.artel/canary-drive-result.json", "--venv-dir", "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/ctrl/.artel/projects/artel/worktrees/01MA6YHDVED2GVQY3H08E8H38Z/.artel/venv", "--codex-home", "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmpv1a2h65l/.artel/compat-home/.artel-canary-codex/.codex"], "run_id": "9f3e12ca3dda4f4fa9ffbc841eb4f1e7", "sha": "3cce4d1c645c0ca3ad20787b77b117b1b3ebaa76", "code": 0, "result": {"payload": {"task_id": "01LEGACYFIXTURE", "head": "3cce4d1c645c0ca3ad20787b77b117b1b3ebaa76", "outcome": "killed", "escalated": false, "steps": [], "metrics": {"steps": 1, "cost_usd": 0.0, "review_iterations": 0, "escalations": [], "dev_retries": 0, "outcome": "killed", "kill_note": "штатно", "test_author_visited": false, "ceiling_exhausted": false, "ceiling_raise": null}}, "message": {"source_run_id": "9f3e12ca3dda4f4fa9ffbc841eb4f1e7", "run_id": "9f3e12ca3dda4f4fa9ffbc841eb4f1e7", "clone": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmpv1a2h65l/.artel/compat-tmp/artel-canary-fq4fuqys", "origin": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmpv1a2h65l/.artel/compat-tmp/artel-canary-origin-2otzj7jo", "final": true, "role_state": "never_started"}, "argv": ["--template", "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmpv1a2h65l/.artel/compat-home/legacy.md", "--result", "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmpv1a2h65l/.artel/compat-tmp/artel-canary-fq4fuqys/.artel/canary-drive-result.json", "--venv-dir", "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/ctrl/.artel/projects/artel/worktrees/01MA6YHDVED2GVQY3H08E8H38Z/.artel/venv", "--codex-home", "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmpv1a2h65l/.artel/compat-home/.artel-canary-codex/.codex"], "cwd": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmpv1a2h65l/.artel/compat-tmp/artel-canary-fq4fuqys", "mark": "проверяемый коммит"}, "accepted": [{"raw": "{\"task_id\": \"01LEGACYFIXTURE\", \"head\": \"3cce4d1c645c0ca3ad20787b77b117b1b3ebaa76\", \"outcome\": \"killed\", \"escalated\": false, \"steps\": [], \"metrics\": {\"steps\": 1, \"cost_usd\": 0.0, \"review_iterations\": 0, \"escalations\": [], \"dev_retries\": 0, \"outcome\": \"killed\", \"kill_note\": \"штатно\", \"test_author_visited\": false, \"ceiling_exhausted\": false, \"ceiling_raise\": null}}", "value": {"task_id": "01LEGACYFIXTURE", "head": "3cce4d1c645c0ca3ad20787b77b117b1b3ebaa76", "outcome": "killed", "escalated": false, "steps": [], "metrics": {"steps": 1, "cost_usd": 0.0, "review_iterations": 0, "escalations": [], "dev_retries": 0, "outcome": "killed", "kill_note": "штатно", "test_author_visited": false, "ceiling_exhausted": false, "ceiling_raise": null}}, "problem": null}], "decisions": [{"run": {"run_id": "9f3e12ca3dda4f4fa9ffbc841eb4f1e7", "clone": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmpv1a2h65l/.artel/compat-tmp/artel-canary-fq4fuqys", "origin": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmpv1a2h65l/.artel/compat-tmp/artel-canary-origin-2otzj7jo", "process_state": "started"}, "confirmation": {"source_run_id": "9f3e12ca3dda4f4fa9ffbc841eb4f1e7", "run_id": "9f3e12ca3dda4f4fa9ffbc841eb4f1e7", "clone": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmpv1a2h65l/.artel/compat-tmp/artel-canary-fq4fuqys", "origin": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmpv1a2h65l/.artel/compat-tmp/artel-canary-origin-2otzj7jo", "final": true, "role_state": "never_started"}, "result": {"remove": true, "reason": "confirmed"}}], "clone_exists": false, "origin_exists": false, "diagnostics": ""}
~~~

### Свидетельства test_timeout_expectation.py

tasks/01MA6YHDVED2GVQY3H08E8H38Z/acceptance_tests/test_timeout_expectation.py::test_ac4_existing_lifecycle_distinguishes_timeout_from_normal_and_exception passed
~~~text
зерно: 706898668
~~~

### Свидетельства test_canary_cleanup_contract.py

tests/test_01m583rm59dhdrdh877aeravmd_early_signal.py::EarlySignalCanaryTest::test_ac11_ignored_sigint_does_not_interrupt_run passed
~~~text
зерно: 808850183
наблюдение: {"clone": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmpp1co21fs/.artel/canary-test-tmp/artel-canary-zten8hfc", "origin": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmpp1co21fs/.artel/canary-test-tmp/artel-canary-origin-v5kp6ujt", "suite_pid": 76418, "suite_pgid": 76418, "drive_pid": 76419, "drive_pgid": 76419, "drive_ignored": {"SIGTERM": false, "SIGHUP": false}, "alive_before_signal": {"suite": true, "drive": true}}
наблюдение: {"clone": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmpp1co21fs/.artel/canary-test-tmp/artel-canary-ihd56h8_", "origin": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmpp1co21fs/.artel/canary-test-tmp/artel-canary-origin-0mty13i8", "suite_pid": 76526, "suite_pgid": 76526, "drive_pid": 76527, "drive_pgid": 76527, "drive_ignored": {"SIGTERM": false, "SIGHUP": false}, "alive_before_signal": {"suite": true, "drive": true}, "sigint_ignored_at_delivery": true, "delivered": true}
~~~

tests/test_01m583rm59dhdrdh877aeravmd_early_signal.py::EarlySignalCanaryTest::test_ac1_sigterm_sighup_in_early_window_stop_drive_and_record_signal passed
~~~text
зерно: 951754227
наблюдение: {"clone": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmpc9m9ibyc/.artel/canary-test-tmp/artel-canary-_zi68fsc", "origin": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmpc9m9ibyc/.artel/canary-test-tmp/artel-canary-origin-pxh24z_r", "suite_pid": 76657, "suite_pgid": 76657, "drive_pid": 76658, "drive_pgid": 76658, "drive_ignored": {"SIGTERM": false, "SIGHUP": false}, "alive_before_signal": {"suite": true, "drive": true}, "sigint_ignored_at_delivery": false, "delivered": true}
uнаблюдение: {"clone": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmpc9m9ibyc/.artel/canary-test-tmp/artel-canary-y3o1es2k", "origin": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmpc9m9ibyc/.artel/canary-test-tmp/artel-canary-origin-d9uq4yxu", "suite_pid": 76747, "suite_pgid": 76747, "drive_pid": 76748, "drive_pgid": 76748, "drive_ignored": {"SIGTERM": false, "SIGHUP": false}, "alive_before_signal": {"suite": true, "drive": true}, "sigint_ignored_at_delivery": false, "delivered": true}
u~~~

tests/test_01m583rm59dhdrdh877aeravmd_early_signal.py::EarlySignalCanaryTest::test_ac2_sigint_in_early_window_stops_drive_without_run_row passed
~~~text
зерно: 543586745
наблюдение: {"clone": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmpjp38dd5v/.artel/canary-test-tmp/artel-canary-mmi9pfm_", "origin": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmpjp38dd5v/.artel/canary-test-tmp/artel-canary-origin-6587k9e1", "suite_pid": 76913, "suite_pgid": 76913, "drive_pid": 76914, "drive_pgid": 76914, "drive_ignored": {"SIGTERM": false, "SIGHUP": false}, "alive_before_signal": {"suite": true, "drive": true}, "sigint_ignored_at_delivery": false, "delivered": true}
~~~

tests/test_01m583rm59dhdrdh877aeravmd_early_signal.py::EarlySignalCanaryTest::test_ac3_signal_before_drive_creation_does_not_leave_ignored_signals passed
~~~text
зерно: 863614309
наблюдение: {"clone": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmp2qi_4rbt/.artel/canary-test-tmp/artel-canary-msg22qlv", "origin": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmp2qi_4rbt/.artel/canary-test-tmp/artel-canary-origin-4y7bxxu_", "suite_pid": 77074, "suite_pgid": 77074, "sigint_ignored_at_delivery": false, "delivered": true, "drive_pid": 77075, "drive_pgid": 77075, "drive_ignored": {"SIGTERM": false, "SIGHUP": false}}
~~~

tests/test_01m583rm59dhdrdh877aeravmd_early_signal.py::EarlySignalCanaryTest::test_ac4_signal_wins_over_exception_from_popen passed
~~~text
зерно: 567334149
наблюдение: {"clone": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmp57ctjom_/.artel/canary-test-tmp/artel-canary-3wijv4nw", "origin": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmp57ctjom_/.artel/canary-test-tmp/artel-canary-origin-jo1l4w68", "sigint_ignored_at_delivery": false, "delivered": true}
uнаблюдение: {"clone": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmp57ctjom_/.artel/canary-test-tmp/artel-canary-onm4no5l", "origin": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmp57ctjom_/.artel/canary-test-tmp/artel-canary-origin-4bcgsysm", "sigint_ignored_at_delivery": false, "delivered": true}
u~~~

tests/test_01m583rm59dhdrdh877aeravmd_early_signal.py::EarlySignalCanaryTest::test_ac5_popen_exception_without_signal_keeps_old_outcome passed
~~~text
зерно: 560584079
uu~~~

tests/test_01m583rm59dhdrdh877aeravmd_early_signal.py::EarlySignalCanaryTest::test_ac8_test_cleanup_leaves_no_living_recorded_groups passed
~~~text
зерно: 398797041
наблюдение: {"clone": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmpd1gurm85/.artel/canary-test-tmp/artel-canary-aiahzu6i", "origin": "/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/artel-p1-study-444qjxjg/tmp/tmpd1gurm85/.artel/canary-test-tmp/artel-canary-origin-lz47xutb", "suite_pid": 77218, "suite_pgid": 77218, "drive_pid": 77219, "drive_pgid": 77219, "drive_ignored": {"SIGTERM": false, "SIGHUP": false}}
~~~

tests/test_01m4axpy1py4ps1yafamd47vby_canary_lifecycle.py::CanaryLifecycleTest::test_ac1_sigterm_cleans_clone_origin_and_both_process_groups failed
~~~text
зерно: 1057193716
~~~

tests/test_01m4axpy1py4ps1yafamd47vby_canary_lifecycle.py::CanaryLifecycleTest::test_ac2_sighup_cleans_clone_origin_and_both_process_groups passed
~~~text
зерно: 1064366653
~~~

tests/test_01m4axpy1py4ps1yafamd47vby_canary_lifecycle.py::CanaryLifecycleTest::test_ac3_signal_records_non_green_existing_verdict passed
~~~text
зерно: 434611887
uu~~~

tests/test_01m4axpy1py4ps1yafamd47vby_canary_lifecycle.py::CanaryLifecycleTest::test_ac4_suite_run_stops_on_normal_timeout_and_exception passed
~~~text
зерно: 598014599
uuu~~~

tests/test_01m4axpy1py4ps1yafamd47vby_canary_lifecycle.py::CanaryLifecycleTest::test_ac5_live_clone_contains_owner_pid_marker passed
~~~text
зерно: 831203876
~~~

tests/test_01m3v4zpb6hfdj36mtdaqg5vnt_canary_profile.py::CanaryProfileTest::test_ac10_login_isolation_conflict_fails_before_step passed
~~~text
зерно: 51746253
~~~

tests/test_01m3v4zpb6hfdj36mtdaqg5vnt_canary_profile.py::CanaryProfileTest::test_ac1_profile_is_dedicated_and_persistent passed
~~~text
зерно: 51746253
~~~

tests/test_01m3v4zpb6hfdj36mtdaqg5vnt_canary_profile.py::CanaryProfileTest::test_ac3_step_uses_subscription_without_other_credentials passed
~~~text
зерно: 51746253
~~~

tests/test_01m3v4zpb6hfdj36mtdaqg5vnt_canary_profile.py::CanaryProfileTest::test_ac4_status_and_step_share_profile_environment passed
~~~text
зерно: 51746253
~~~

tests/test_01m3v4zpb6hfdj36mtdaqg5vnt_canary_profile.py::CanaryProfileTest::test_ac5_expired_login_refuses_before_paid_step passed
~~~text
зерно: 51746253
~~~

tests/test_01m3v4zpb6hfdj36mtdaqg5vnt_canary_profile.py::CanaryProfileTest::test_ac6_tokens_are_not_copied_or_published passed
~~~text
зерно: 51746253
~~~

tests/test_01m3v4zpb6hfdj36mtdaqg5vnt_canary_profile.py::CanaryProfileTest::test_ac7_pult_and_operator_home_remain_untouched passed
~~~text
зерно: 51746253
~~~

tests/test_01m3v4zpb6hfdj36mtdaqg5vnt_canary_profile.py::CanaryProfileTest::test_ac8_profile_resets_between_runs_and_refuses_overlap passed
~~~text
зерно: 51746253
~~~

tests/test_01m3v4zpb6hfdj36mtdaqg5vnt_canary_profile.py::CanaryProfileTest::test_ac9_clones_are_removed_on_success_and_exception passed
~~~text
зерно: 51746253
~~~
