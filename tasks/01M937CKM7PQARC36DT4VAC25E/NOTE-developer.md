# Записка developer (01M937CKM7PQARC36DT4VAC25E)

## Выяснено
- Долгоживущие AC-1…AC-7 — tests/test_measure.py:755-1601; разовые AC-8…AC-14 —
  acceptance_tests/test_executor_stand.py + _stand_child.py.
- Своя тестовая функция в tests/test_measure.py (файл с долгоживущими
  функциями задачи) отклоняется гейтом «код вне тестовых функций: функция
  вне перечня задачи». Свой тест перенесён в tests/test_measure_executor.py;
  tests/test_measure.py побайтно равен коммиту test_author e83adfa35.
- `suite_run._base_copy` — contextmanager (yield (копия, причина)); копии держит
  ExitStack учёта `guarded()` (`_LEDGER.copies`).
- AC-11: вызовы suite_lock.acquire/release, _base_copy, place_command/place_env,
  terminate_process_group — только в телах guarded/lock_windows/make_copies/
  reset_copy/run_job/run_queue или класса Window.
- Отсрочка сигнала на время Popen — флагом `_LEDGER.spawning` (не
  pthread_sigmask: маска наследуется ребёнком).

## Не сработало
- heredoc с `{"…"}` и `cp` в /tmp в Bash отклоняются песочницей — мутацию
  ставил через Edit.

## Где остановился
- Вторая сдача: тест вынесен, мутация `_derived_key` проверена (красный),
  карта регенерирована, PLAN.md status: ready.

## Чего не хватило
- Правила, что свои тесты нельзя дописывать в общий файл с долгоживущими
  функциями задачи (гейт module_code), — узнал из отказа advance.
