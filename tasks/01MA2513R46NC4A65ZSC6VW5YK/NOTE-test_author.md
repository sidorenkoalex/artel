## Выяснено
БД: tests_writing; HEAD bc02be1c1f17c7f317982fd63747c068310b50ca. По ANSWER-1 подготовлен разовый черновик AC-1–AC-3/AC-5; AC-4 — manual: смысловая оценка доказательств и матрицы по SPEC. AC-3 остаётся escalate до результатов Оператора. Закреплять сейчас нельзя.
AC-5 через plank-run: база 1 passed (0,06 с), временный стаб 1 passed (0,06 с). Два исходных файла после этого восстановлены побайтно; кодовая ветка чиста. preflight прошёл. AST планки и 72 сгенерированных имитатора база/стаб проверены; это НЕ зелёная фаза AC-1–AC-3. git apply --check стаба прошёл.
## Не сработало
AF_UNIX из прошлого визита повторно не проверялся. Новый запуск AC-2 через Пульт обнаружил запрет /bin/ps (PermissionError). Это ERROR инфраструктуры, не краснота. Первый дочерний опыт успел штатно завершиться (1 passed/2,04 с); проверка os.kill(pid, 0) всех зарегистрированных PID показала их отсутствие, собственный /tmp/cpx-m0qci07m удалён. После находки доступность ps проверяется ДО запуска опыта. Повторных опытов с недоступным надзором не было.
## Где остановился
Файлы: test_readiness.py, test_stages.py, test_delivery.py и помощники _*.py. Файл markers.py сохраняет AC-3 escalate; прежний _environment_probe.py оставлен как материал, не исполнялся. Стаб — воспроизводимый diff ниже, в коде его нет.
Нужен прогон Оператора через plank-run: база → стаб → обратное применение стаба. В конце записки точные команды и ожидаемые исходы. Не проверены исполнением ВСЕ итоговые опыты AC-1–AC-3, включая надзор, replay, контрольные процессы и зелёную фазу стаба; обычные два модуля также не запускались.
## Чего не хватило
Доступа к AF_UNIX и /bin/ps для обязательной проверки именно в текущем окружении. Имена нового механизма тесты не требуют; устаревший сигнал воспроизводится по наблюдаемым записям, повторный идентификатор моделируется отдельно от настоящих PID.
## Предложения системе
Помимо уже известного AF_UNIX роль не может исполнять /bin/ps. Проверять совместимость среды с независимым надзором до запуска роли. Находка сохранена сразу; состояние БД и права роли не менялись.
## Эскалация
**Вопрос:** вернуть через ANSWER результаты описанного ниже прогона на том же SHA (вариант Б из ANSWER-1)? По умолчанию — планку не закреплять. Нового разрешения на права/обход bind не запрашивается.
**Блокирует:** подтверждение красной/зелёной фаз и безопасности опытов перед закреплением.

## Устройство опытов и границы

Только временные копии двух модулей и их зависимостей. Реальные subprocess,
подменённый Docker и исходные тестовые функции; bind не подменяется.
Временная задержка 1,25 с вставляется перед parse context. Наблюдатель
регистрирует первый communicate, журнал, действие, конкретную причину
отказа и копии argv. Отрицательные случаи меняют копию/границу зависимости,
а не исходные файлы кодовой ветки.

Внешняя отсечка — 45 с, объявленная верхняя граница опыта — 48 с с запасом
на ограниченный ps. Для намеренно зависшего ожидания/снятого command timeout
есть дополнительная отсечка 8 с ПОСЛЕ события fault_entered; общий предел
продолжает действовать и если событие не пришло. Аварийная уборка — 8 с,
отдельный SIGALRM с восстановлением оставшегося pytest-таймера. Реальное
время родителя не меняется. Подмена часов испытываемой копии на него не влияет.
Реестр потомков + ps обходят отдельные сеансы; сигналы посылаются своим
наблюдаемым PID с проверкой времени рождения. Pipe lifeline позволяет дочернему
надзору убрать опыт и при потере родителя. Штатная и аварийная уборка раздельны.
В строках EXPERIMENT: execution_limit, watchdog_at, fault_limit, cleanup_limit,
elapsed, cleanup_elapsed, emergency, before_cleanup, resources_before_cleanup,
processes_absent, resources_absent, исходы и хэши исполняемой копии/имитатора.
Готовность этих механизмов пока подтверждена только просмотром/синтаксисом,
не исполнением в пригодной среде.

Проверка свежести не требует файлового протокола: перехватываются записи,
совершённые прежним имитатором, и восстанавливаются перед следующим запуском
без его подтверждения. Данные старого pipe/socket в новый канал не переносятся:
отдельный канал сам обеспечивает свежесть. В варианте old_pid стенд/имитатор
видят повторный id 424242, subprocess/ОС/надзор сохраняют реальные PID.
В order действие держит отдельный канал опыта до первого communicate:
сигнал стенду этот канал не посылает. Так подтверждение после действия
или ожидание завершения упирается в независимую отсечку.

Для каждого узла, который иначе был бы зелёным на базе (например, сохранённая
проверка argv или работоспособность страховки), в конце есть различающее
наблюдение подготовки из того же модуля. Отрицательный опыт исполняется до
него. Успешное наблюдение кешируется только в памяти текущего pytest по хэшам
двух файлов и выбранному модулю. Неуспешное не кешируется. Это учитывает гейт,
который требует assertion failure от КАЖДОЙ записи красной планки, не только AC.

## Воспроизводимый порядок для сессии Оператора

Рабочий каталог команд — worktree задачи из брифа. Перед опытами сверяется
HEAD и чистота кода. Сохранение stdout/stderr команд в файлы и передача этих
файлов с ANSWER нужны, чтобы следующий test_author проверил конкретные
исходы; только итог «прошло» не подтверждает уборку/отрицательные случаи.
Команды Пульта имеют собственный предел 300 с; каждый дочерний опыт имеет
описанные выше независимые границы. Лимиты продукта, CI, pytest не меняются.

База (ожидается assertion failure каждого узла AC-1–AC-3, AC-5 зелёный):
```sh
git rev-parse HEAD
git status --short
python3 /Users/al.sidorenko/projects/artel/orchestrator/artel.py plank-run 01MA2513R46NC4A65ZSC6VW5YK test_readiness.py
python3 /Users/al.sidorenko/projects/artel/orchestrator/artel.py plank-run 01MA2513R46NC4A65ZSC6VW5YK test_stages.py
python3 /Users/al.sidorenko/projects/artel/orchestrator/artel.py plank-run 01MA2513R46NC4A65ZSC6VW5YK test_delivery.py
```

Минимальный стаб задаёт отдельный pipe и случайный token на запуск, предел
подготовки 8 с, активацию только у нужных проверок и точные дополнительные
assert. Это образец для валидации планки, НЕ предлагаемая реализация и не
основание ожидаемого поведения. Его источник — ровно diff ниже относительно
bc02be1c1f17c7f317982fd63747c068310b50ca; никакой /tmp предыдущей сессии не нужен.
Извлечение и применение (только временно, без commit):
```sh
python3 - <<'STUB'
from pathlib import Path
note = Path('/Users/al.sidorenko/projects/artel/.artel/projects/artel/tasks/01MA2513R46NC4A65ZSC6VW5YK/NOTE-test_author.md').read_text()
diff = note.split('```diff\n', 1)[1].split('\n```', 1)[0] + '\n'
Path('/tmp/compose-acceptance-stub.diff').write_text(diff)
STUB
git apply --check /tmp/compose-acceptance-stub.diff
git apply /tmp/compose-acceptance-stub.diff
python3 /Users/al.sidorenko/projects/artel/orchestrator/artel.py plank-run 01MA2513R46NC4A65ZSC6VW5YK test_readiness.py
python3 /Users/al.sidorenko/projects/artel/orchestrator/artel.py plank-run 01MA2513R46NC4A65ZSC6VW5YK test_stages.py
python3 /Users/al.sidorenko/projects/artel/orchestrator/artel.py plank-run 01MA2513R46NC4A65ZSC6VW5YK test_delivery.py
```

На стабе ожидается зелёная планка. Внутренние отрицательные опыты при этом
обязаны быть красными именно assert существующего теста; пропущенная готовность
и старое подтверждение — отдельная ошибка подготовки; намеренные невозвраты —
emergency=true с независимой уборкой, не штатная готовность/таймаут Docker.
Ни PermissionError, ни ImportError, ни иной setup ERROR не засчитывается.
Полезна отдельная проверка общего бюджета — plank-run без аргумента файла;
увеличение 300 с вместо исправления стоимости планки не предлагается.

Обычные два модуля (каждый отдельной командой, не полный tests/):
```sh
python3 -m pytest tests/test_01m70s13qh8bae8jet84dpza7b_compose_paths.py -p no:cacheprovider -p timeout -o timeout=120
python3 -m pytest tests/test_01m6paj61d4pyap79adrpa6mwv_compose_run.py -p no:cacheprovider -p timeout -o timeout=120
```
Ожидается зелёный исход, все прежние варианты сохранены. По результатам
оценивается матрица AC-4: реальные subprocess/журнал; первая секунда;
<30 с; уборка; запреты последующих команд; argv второго config.

Снятие временного стаба после проверок, также при красном исходе:
```sh
git apply --reverse --check /tmp/compose-acceptance-stub.diff
git apply --reverse /tmp/compose-acceptance-stub.diff
git status --short
python3 /Users/al.sidorenko/projects/artel/orchestrator/artel.py preflight 01MA2513R46NC4A65ZSC6VW5YK
```
Ожидается чистая кодовая ветка; SPEC и чужие записки не меняются. До возврата
полных результатов маркер AC-3 escalate остаётся. Изменение матрицы или
неисполнимость одного опыта требует исправления черновика, не снятия проверки.

## Непроверенные опыты (исчерпывающий перечень)

- AC-1: order для обоих стендов; no_ready/early_exit; control_foreign/control_plain;
  old_ready/old_pid; unbounded_prepare/wait_completion и их аварийная уборка.
- AC-2: paths_context/config/ni/second × 0 и 1,25 с; earlier, first_for_second,
  wrong_argv, limit_two, limit_none; сохранность уборки и запретов up/run.
- AC-3: run_code/json/hang/context × 0 и 1,25 с; earlier, wrong_cause,
  code_to_json/json_to_code, limit_two, limit_none; запреты up/run/down и <30 с.
- Штатное отсутствие ресурсов/процессов, аварийная уборка, parent lifeline,
  повторный идентификатор и суммарное время всей планки в пригодной среде.
- Обычный прогон двух модулей и ручная доказательная матрица AC-4.

## Временный стаб (не часть планки)

```diff
--- a/tests/test_01m70s13qh8bae8jet84dpza7b_compose_paths.py
+++ b/tests/test_01m70s13qh8bae8jet84dpza7b_compose_paths.py
@@ -42,6 +42,8 @@
 import shutil
 import signal
 import socket
+import select
+import secrets
 import string
 import subprocess
 import sys
@@ -139,6 +141,10 @@
     record = {"argv": args, "kind": kind, "sub": sub, "key": key}
     with open(os.path.join(STATE, "calls.jsonl"), "a", encoding="utf-8") as fh:
         fh.write(json.dumps(record) + "\n")
+    ready_fd = os.environ.get("COMPOSE_TEST_READY_FD")
+    if ready_fd is not None:
+        os.write(int(ready_fd), os.environ["COMPOSE_TEST_READY_TOKEN"].encode() + b"\n")
+        os.close(int(ready_fd))
     act = sc.get("acts", {}).get(key, {})
     if act.get("hang"):
         os.execv(SLEEP, [SLEEP, "600"])
@@ -237,6 +243,7 @@
         self.fields = {}
         self.up_down = None
         self.procs = []
+        self.prepare_docker = False
         self.jump_after = None
         self.offset = 0.0
         self.temp = Path(tempfile.mkdtemp(prefix="artel-cmp-test-")).resolve()
@@ -406,6 +413,7 @@
                 bench.procs.append(self)
 
             def communicate(self, input=None, timeout=None):
+                self.execution_timeouts.append(timeout)
                 out = super().communicate(input, timeout)
                 self.spy_jump()
                 return out
@@ -420,6 +428,53 @@
                         docker_sub(self.spy_argv) == bench.jump_after:
                     bench.offset += 100000.0
                     bench.jump_after = None
+
+        original_init = SpyPopen.__init__
+        def prepared_init(proc, *args, **kwargs):
+            proc.execution_timeouts = []
+            argv = args[0] if args else kwargs.get("args")
+            env = dict(kwargs.get("env") or os.environ)
+            executable = str(argv[0]) if isinstance(argv, (list, tuple)) and argv else ""
+            resolved = shutil.which(executable, path=env.get("PATH"))
+            own = bool(resolved) and Path(resolved).resolve() == (bench.bindir / "docker").resolve()
+            if not bench.prepare_docker or not own:
+                original_init(proc, *args, **kwargs)
+                return
+            read_fd, write_fd = os.pipe()
+            token = secrets.token_hex(16).encode()
+            env["COMPOSE_TEST_READY_FD"] = str(write_fd)
+            env["COMPOSE_TEST_READY_TOKEN"] = token.decode()
+            kwargs["env"] = env
+            kwargs["pass_fds"] = (*kwargs.get("pass_fds", ()), write_fd)
+            try:
+                try:
+                    original_init(proc, *args, **kwargs)
+                finally:
+                    os.close(write_fd)
+                deadline = REAL_MONOTONIC() + 8.0
+                response = b""
+                while b"\n" not in response:
+                    remaining = deadline - REAL_MONOTONIC()
+                    if remaining <= 0 or not select.select([read_fd], [], [], remaining)[0]:
+                        raise RuntimeError("ошибка подготовки: нет готовности имитатора за 8 с")
+                    data = os.read(read_fd, 4096)
+                    if not data:
+                        raise RuntimeError("ошибка подготовки: имитатор вышел до готовности")
+                    response += data
+                if response != token + b"\n":
+                    raise RuntimeError("ошибка подготовки: подтверждение не текущего запуска")
+            except BaseException:
+                if getattr(proc, "pid", None) is not None and proc.poll() is None:
+                    group = os.getpgid(proc.pid)
+                    if group != os.getpgrp():
+                        os.killpg(group, signal.SIGKILL)
+                    else:
+                        proc.kill()
+                    REAL_POPEN.wait(proc, timeout=5)
+                raise
+            finally:
+                os.close(read_fd)
+        SpyPopen.__init__ = prepared_init
 
         self.mp.setattr(subprocess, "Popen", SpyPopen)
 
@@ -996,12 +1051,20 @@
     подъёмом стенда оставляют копию.
     """
     b = bench
+    b.prepare_docker = case in ("socket_refusal", "config_timeout", "ni_timeout")
     timeout = cleanup_case(b, case)
     profile = b.profile()
     run = b.run(profile, b.worktree, timeout=timeout)
     where = b.where(case, b.keys(), run.text()[-300:])
     assert b.calls(), f"{where}: прогон не дошёл до docker — копии не было"
     assert not b.env_copy_exists(b.worktree), f"{where}: копия шаблона осталась"
+    if b.prepare_docker:
+        key = {"socket_refusal": "context", "config_timeout": "config", "ni_timeout": "config_ni"}[case]
+        assert key in b.keys(), where
+        assert "превысил предел" in run.refusal, where
+        assert execution_limits(b, key) == [1], where
+        assert not {"up", "run"} & set(b.keys()), where
+
 
 
 # --------------------------------------------------------------- AC-5
@@ -1328,6 +1391,7 @@
     дальше.
     """
     b = bench
+    b.prepare_docker = mode == "timeout"
     if mode == "timeout":
         b.mp.setattr(config, "COMPOSE_CONFIG_TIMEOUT_SEC", 1)
     act = {"timeout": {"hang": True}, "code": {"code": 1, "stderr": "boom"},
@@ -1341,6 +1405,10 @@
     assert_refused_before_up(b, run, where)
     argv = " ".join(second[0]["argv"])
     assert argv in run.refusal, f"{where}: argv {argv!r} не назван"
+    if mode == "timeout":
+        assert execution_limits(b, "config_ni") == [1], where
+        assert "превысил предел" in run.refusal, where
+
 
 
 def env_variant(b: Bench, tree: Path, case: str) -> tuple:
@@ -1478,3 +1546,15 @@
     profile = b.profile(**fields)
     run = b.run(profile, b.worktree)
     assert_proceeds(b, run, b.where(case, run.text()[-400:]))
+
+
+def execution_limits(st, key):
+    found = []
+    for proc in st.procs:
+        argv = proc.spy_argv
+        actual = ("context" if "context" in argv else
+                  "config_ni" if "config" in argv and "--no-interpolate" in argv else
+                  "config" if "config" in argv else "other")
+        if proc.spy_docker and actual == key and proc.execution_timeouts:
+            found.append(proc.execution_timeouts[0])
+    return found
--- a/tests/test_01m6paj61d4pyap79adrpa6mwv_compose_run.py
+++ b/tests/test_01m6paj61d4pyap79adrpa6mwv_compose_run.py
@@ -35,6 +35,8 @@
 import shutil
 import signal
 import socket
+import select
+import secrets
 import string
 import subprocess
 import sys
@@ -134,6 +136,10 @@
                                 + opts.get("--env-file", []))}
     with open(os.path.join(STATE, "calls.jsonl"), "a", encoding="utf-8") as fh:
         fh.write(json.dumps(record) + "\n")
+    ready_fd = os.environ.get("COMPOSE_TEST_READY_FD")
+    if ready_fd is not None:
+        os.write(int(ready_fd), os.environ["COMPOSE_TEST_READY_TOKEN"].encode() + b"\n")
+        os.close(int(ready_fd))
     act = sc.get("acts", {}).get(sub if kind == "compose" else kind, {})
     if act.get("hang"):
         os.execv(SLEEP, [SLEEP, "600"])
@@ -277,6 +283,7 @@
         self.template_text = f"PROBE_{word(rng).upper()}={word(rng)}\n"
         self.up_down = None
         self.procs = []
+        self.prepare_docker = False
         self.raise_in = None
         self.jump_after = None
         self.offset = 0.0
@@ -484,6 +491,7 @@
                     raise RuntimeError(f"сбой внутри прогона {stand.seed}")
 
             def communicate(self, input=None, timeout=None):
+                self.execution_timeouts.append(timeout)
                 self.spy_hook(timeout)
                 out = super().communicate(input, timeout)
                 self.spy_jump()
@@ -500,6 +508,53 @@
                         docker_sub(self.spy_argv)[1] == stand.jump_after:
                     stand.offset += 100000.0
                     stand.jump_after = None
+
+        original_init = SpyPopen.__init__
+        def prepared_init(proc, *args, **kwargs):
+            proc.execution_timeouts = []
+            argv = args[0] if args else kwargs.get("args")
+            env = dict(kwargs.get("env") or os.environ)
+            executable = str(argv[0]) if isinstance(argv, (list, tuple)) and argv else ""
+            resolved = shutil.which(executable, path=env.get("PATH"))
+            own = bool(resolved) and Path(resolved).resolve() == (stand.bindir / "docker").resolve()
+            if not stand.prepare_docker or not own:
+                original_init(proc, *args, **kwargs)
+                return
+            read_fd, write_fd = os.pipe()
+            token = secrets.token_hex(16).encode()
+            env["COMPOSE_TEST_READY_FD"] = str(write_fd)
+            env["COMPOSE_TEST_READY_TOKEN"] = token.decode()
+            kwargs["env"] = env
+            kwargs["pass_fds"] = (*kwargs.get("pass_fds", ()), write_fd)
+            try:
+                try:
+                    original_init(proc, *args, **kwargs)
+                finally:
+                    os.close(write_fd)
+                deadline = REAL_MONOTONIC() + 8.0
+                response = b""
+                while b"\n" not in response:
+                    remaining = deadline - REAL_MONOTONIC()
+                    if remaining <= 0 or not select.select([read_fd], [], [], remaining)[0]:
+                        raise RuntimeError("ошибка подготовки: нет готовности имитатора за 8 с")
+                    data = os.read(read_fd, 4096)
+                    if not data:
+                        raise RuntimeError("ошибка подготовки: имитатор вышел до готовности")
+                    response += data
+                if response != token + b"\n":
+                    raise RuntimeError("ошибка подготовки: подтверждение не текущего запуска")
+            except BaseException:
+                if getattr(proc, "pid", None) is not None and proc.poll() is None:
+                    group = os.getpgid(proc.pid)
+                    if group != os.getpgrp():
+                        os.killpg(group, signal.SIGKILL)
+                    else:
+                        proc.kill()
+                    REAL_POPEN.wait(proc, timeout=5)
+                raise
+            finally:
+                os.close(read_fd)
+        SpyPopen.__init__ = prepared_init
 
         self.mp.setattr(subprocess, "Popen", SpyPopen)
 
@@ -895,8 +950,10 @@
     было).
     """
     st = stand
-    profile = st.profile()
-    st.mp.setattr(config, "COMPOSE_CONFIG_TIMEOUT_SEC", 1)
+    st.prepare_docker = True
+    profile = st.profile()
+    if mode == "hang":
+        st.mp.setattr(config, "COMPOSE_CONFIG_TIMEOUT_SEC", 1)
     act = {"code": {"code": 3, "stderr": f"bad {word(st.rng)}"},
            "not_json": {"stdout": f"services: {word(st.rng)}"},
            "hang": {"hang": True}}[mode]
@@ -910,6 +967,20 @@
     assert not {"up", "run", "down"} & set(st.subs()), f"{where}: {st.subs()}"
     assert elapsed < 30, where
 
+
+    calls = [c for c in st.compose("config") if "--no-interpolate" not in c["argv"]]
+    assert calls, where
+    limits = execution_limits(st, "config")
+    assert limits, where
+    if mode == "hang":
+        assert limits == [1], where
+        assert "превысил предел" in run.refusal, where
+    elif mode == "code":
+        assert limits[0] != 1, where
+        assert "код 3" in run.refusal and act["stderr"] in run.refusal, where
+    else:
+        assert limits[0] != 1, where
+        assert "не JSON" in run.refusal, where
 
 def test_ac5_remote_docker_host_refused_before_config(stand):
     """`DOCKER_HOST=tcp://…` — отказ с именем `DOCKER_HOST`, `config` не зовётся, шаблон не скопирован.
@@ -1220,6 +1291,7 @@
     места; зависание принято за «сокета нет» и стенд поднимается.
     """
     st = stand
+    st.prepare_docker = True
     profile = st.profile()
     st.mp.setattr(config, "COMPOSE_CONFIG_TIMEOUT_SEC", 1)
     st.scenario(acts={"context": {"hang": True}})
@@ -1232,6 +1304,9 @@
     assert elapsed < 30, where
     assert not {"up", "run"} & set(st.subs()), f"{where}: {st.subs()}"
 
+
+    assert execution_limits(st, "context") == [1], where
+    assert "превысил предел" in run.refusal, where
 
 # --------------------------------------------------------------- AC-9
 
@@ -1753,3 +1828,15 @@
         if after != before:
             changed.append(name)
     assert changed, f"{where}: ни одна константа не меняет ключ"
+
+
+def execution_limits(st, key):
+    found = []
+    for proc in st.procs:
+        argv = proc.spy_argv
+        actual = ("context" if "context" in argv else
+                  "config_ni" if "config" in argv and "--no-interpolate" in argv else
+                  "config" if "config" in argv else "other")
+        if proc.spy_docker and actual == key and proc.execution_timeouts:
+            found.append(proc.execution_timeouts[0])
+    return found
```
