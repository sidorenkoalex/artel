# Записка spec_auditor — 01M91H9WMPXB3WZBS5F82010E1

## Выяснено
- Факты SPEC о коде подтвердились: lease.py:148-151/164/209 (update_lease), store.py:1718/1728, runner.py:2046/2057/1029-1062, config.py:176/340-349/481-488, suite_run.py:884, cleanup.py:441, parallel_limit.py:31, artel.py:1081-1086, budget.py:589, zone_lock.py:595.
- Линт детерминизма (orchestrator/test_lint.py:121-141, findings :261) метит `time.sleep` с ненулевой паузой в любой функции/методе класса файла tests/; `threading.Event().wait(x)` не метит. Опыт: findings() на образце дал находки для `SlowProc::wait` (time.sleep(1.5)) и `test_a` (time.sleep(0.5)), для Event.wait — нет. AC-2 «пауза 0.5 с» и AC-3 «wait спит 1.5/1.0 с» упираются в это.
- tests/sandbox.py:948-956 FakeProc без `kill`; runner.py:2056 зовёт proc.kill() при pid не int — AC-3(б) упадёт AttributeError, если наследник не даст kill.
- store.insert_lease (store.py:1708-1715) не пишет pgid → в AC-1(а) pgid NULL, сохранность pgid не наблюдаема.
- AC-3(а) смотрит только итог после шага: однократный touch после wait в runner проходит.
- tests/test_runner.py нет (новый), tests/test_lease.py есть (unittest-стиль).
- Существующих тестов, ломающихся от изменения, не нашёл (нет патчей runner.lease/threading в runner-тестах).

## Не сработало
- Составные bash-команды с `cd …;` и `ls` песочница отклоняет. Работают Read, одиночный grep/find и `cd X && cmd`.

## Где остановился
Вердикт fail, SPEC-AUDIT.md записан, guard ок. Пять отклонений: паузы по часам в AC-2/AC-3 против линта; AC-3 не ловит однократный touch; pgid NULL в AC-1; нет kill у FakeProc; daemon/имя/закрытие соединения без проверки.

## Чего не хватило
Правило «ожидание по часам» — в orchestrator/test_lint.py, не в скиле автора SPEC; искал дольше всего.
