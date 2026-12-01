# Записка spec_auditor

## Выяснено
- Опыт: модуль tests/test_full_suite_profile_timeout.py на `"targets:\n" + sandbox.artel_target_entry()` (подмена config.TARGETS) — 5/5 зелёные; посылка SPEC верна.
- test_ac18 сейчас доставляет варианты «с полем/без» модулю через подмену config.TARGETS (tests/test_01m48wt5x7zc7332drh85vy19d_profile_timeout.py:35), setUp модуля читает config.TARGETS (:20). Если setUp станет строить текст сам из artel_target_entry(), варианты test_ac18 до модуля не дойдут — проверка пустая. Канал в SPEC не задан.
- Опыт (python 3.13.12): mock.patch("builtins.open") НЕ видит Path.read_text; mock.patch("io.open") видит. Оба файла читают через read_text — AC-2 без заданной формы перехватчика может быть пустым.
- config.FULL_SUITE_TIMEOUT_SEC = 900 (orchestrator/config.py:294), а SPEC AC-3 (и ТЗ) называет «1500 из настройки пульта».
- tests/test_invariants.py:2340 — исключение линта живых файлов на имя test_ac18 (защищённый путь); переименование метода краснит test_exceptions_name_existing_methods_with_reasons.
- Линт живых файлов (orchestrator/test_lint.py:64) запрещает новому тесту читать `.../"targets.yaml"`; форма (б) AC-1, выведенная из живого файла, сломается после перевода записи Оператором.

## Где остановился
Вердикт fail, SPEC-AUDIT.md написан.

## Чего не хватило
Как устроен перехватчик открытия файлов в существующих тестах пульта — не искал по коду, проверил опытом.
