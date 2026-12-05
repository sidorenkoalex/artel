# Записка developer (01M937CKM7PQARC36DT4VAC25E)

## Выяснено
- Долгоживущие AC-1…AC-7 — tests/test_measure.py:755-1601; разовые AC-8…AC-14 —
  acceptance_tests/test_executor_stand.py + _stand_child.py.
- `suite_run._base_copy` — contextmanager (yield (копия, причина)); копии держит
  ExitStack учёта `guarded()` (`_LEDGER.copies`).
- AC-11 требует, чтобы вызовы suite_lock.acquire/release, _base_copy,
  place_command/place_env, terminate_process_group стояли только в телах
  guarded/lock_windows/make_copies/reset_copy/run_job/run_queue или класса Window
  — помощники верхнего уровня с этими вызовами недопустимы.
- Отсрочка сигнала на время Popen — флагом `_LEDGER.spawning` (не
  pthread_sigmask: маска наследуется ребёнком).
- pytest 9 без ini: rootdir = cwd (копия) — `--rootdir` не нужен, id вида
  `tests/test_x.py::t`.

## Не сработало
- heredoc с `{"…"}` в Bash отклоняется песочницей — дописывал тест через Edit.

## Где остановился
- Всё сделано: tests/test_measure.py 19 passed, plank-run 14 passed (94 с),
  карта регенерирована, PLAN.md status: ready, guard ок.

## Чего не хватило
- Ничего существенного; дольше всего — сверка правил AC-11 (какие вызовы где
  допустимы) с устройством сторожа.
