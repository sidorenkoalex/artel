# Записка spec_auditor

## Выяснено
- SPEC sha fe64d528 совпадает с миссией. ANSWER-n нет, решений гейта SPEC нет.
- Адреса SPEC в коде подтверждены (mutation_run.py:95, stack.py:78/95, test_form.py:36, test_lint.py:375, outcome_gate_sandbox.py:354, test_invariants.py:2527, adr 0033:261).
- Опыт (Python 3.13.12, pytest 9.1.1, pytest-timeout 2.4.0): id параметра «з» → `[з]`; плагин `-p` ставит pytest_runtest_setup до фикстуры; сообщение предела «Failed: Timeout (>1.0s) from pytest-timeout.»; событие subprocess.Popen на POSIX — executable не None, args — список (shell=True → /bin/sh); столбцы ast в байтах; realpath("<string>") = cwd/<string>; sys.executable venv = .../bin/python3.
- Главная находка: SPEC.md:510 — литерал AC-12 «tests/x.py::t[з]» вместо `t[з]` из ТЗ: критерий противоречив (тот же id и оставлен, и снят).
- Прочие: AC-14 `<string>` не ловится без chdir; AC-5 не ловит «ключ не входит в зерно»; исключённым по контролю вердикт NOT_JUDGED не назван явно в требовании 7; проверка «удаление перечня» недостижима.

## Не сработало
- ls/cat недоступны в оболочке — python3 -c.

## Где остановился
- SPEC-AUDIT.md сдан: status ready, verdict concerns, 9 пунктов; guard ок.

## Чего не хватило
- нет.
