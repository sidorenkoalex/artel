# Записка spec_auditor

## Выяснено
- Адреса SPEC в ci.py/forge.py/plan_appendix_ci.py/ci.yml сверены — совпадают (ci.py:39, :818, :1145, :1404, :1469; forge.py:396, :410, :576, :716, :803; ci.yml:207, :248).
- Литералы AC-1 part_of пересчитаны — верны. Деление tests/ сейчас 202/238/229/226 (895 файлов).
- Кроме python/python-min, pytest в ci.yml нигде нет — требование 3б не меняет вывод сторожа на действующем ci.yml.
- OPERATOR-CR1-ci-split.md и ANSWER-CR1-mandate.md в каталоге документов нет; ANSWER-n нет.

- Опытом (pytest 9.1.1, /tmp): @файл работает, classname при прогоне по списку файлов тот же, что по каталогу (AC-9 верен); ПУСТОЙ @файл при testpaths=["tests"] гоняет ВЕСЬ набор с кодом 0 (а не код 5, как пишет ТЗ) — правило «пустая часть — код 1» критично.
- parametrize на методе unittest.TestCase не работает (TypeError) — AC-5 «четыре варианта parametrize» в unittest-файле test_plan_appendix_ci.py невыполним; смешение стилей отказывает guard (STYLE_MIXED, scripts/guard.py:4613, :4851).
- AC-4 проходит заглушкой `main = lambda argv: 1` — все три случая ждут код 1.
- AC-12 покрывает только verifying_status, не branch_status; AC-11 — только состояние «части есть», не отказ suite_job_seconds.
- Вердикт: concerns.

## Не сработало
- ls/cd в Bash отклоняются — использовать find и пути от рабочего каталога.

## Где остановился
- SPEC-AUDIT.md сдан: status ready, verdict concerns, guard — ок. Шаг завершён.

## Чего не хватило
- Пакета Оператора OPERATOR-CR1-ci-split.md (форма ci.yml частей) — на нём держатся допущения о check suite и имени задания частей.
