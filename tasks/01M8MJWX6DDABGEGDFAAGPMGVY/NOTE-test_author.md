## Выяснено
- AC-1–AC-3 → `tests/test_01m8mjwx6ddabgegdfaagpmgvy_sandbox_rule.py` (малый, `tmp_path`+`monkeypatch` на `config.TARGETS`/`PROJECTS`); AC-4 → `tests/test_01m8mjwx6ddabgegdfaagpmgvy_target_set_sandbox.py` (средний, `initialized_tmp_root`, `artel.main()`); AC-5 → планка `acceptance_tests/test_ac5_test_form.py` (разовый, статический разбор `ast` файлов задачи через `_pult.CODE_ROOT`).
- Красная фаза: 27 красных (нет `targets.sandbox_error`, `target-set ... required` проходит), 6 зелёных с рождения (AC-2 б–г, AC-4 запись `off`).
- Стаб (`sandbox_error` + вызов в начале `check` с текстом `поле 'sandbox' — <вывод>`) дал 33/33 зелёных; мутация `entry.get("sandbox") == "required"` в `check` красит 9 случаев AC-2/AC-3. Стаб убран, `targets.py` чист (`git status` — только два новых файла tests/).
- В локальном слое значение-не-строка отвергает прежняя проверка `_check_local_sections` раньше `check` — текст `'policy.sandbox'`.
- `plank-run` 3 passed, `preflight` — все проверки пройдены.

## Не сработало
- `cat`/составные команды bash отклоняются сторожем — читать через Read.

## Где остановился
- Шаг завершён.

## Чего не хватило
- —
