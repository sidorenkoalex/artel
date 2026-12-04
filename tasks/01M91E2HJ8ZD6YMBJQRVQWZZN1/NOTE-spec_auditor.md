# Записка аудитора SPEC (круг 2, spec_sha 1bfb98b5)

## Выяснено
- Факты круга 1 подтверждены повторно: store.py:2105-2169 (insert_canary_run берёт now(), green_canary_runs ORDER BY created_at DESC, id DESC), alerts.py:111 open_alerts(conn, kind=None), cli.py:276-280 (canary-trigger :277, canary-live :280).
- doctor.Check = namedtuple("Check", "name status detail") — orchestrator/doctor/__init__.py:119; SPEC в строках поверхности пишет Check(name, status, text) — поля `text` нет.
- Решения 1–4 гейта внесены в SPEC; числа AC-2/AC-4 (17/14, 7/14, 5/3, 5/14) различимы на датах 2026-11-20 и 2026-11-29.
- Пробел: ветка now=None проверена только на свежей строке (ok); мутацию «по умолчанию возраст не превышает предел» (all_checks зовёт только без now) не ловит ни один критерий.
- Существующие тесты не ломаются: test_doctor.py:238 ждёт только отсутствия [FAIL]/«DOCTOR: ок» (warn не мешает).

## Не сработало
- Bash с `cd …;` и `W=…;` отклоняется — пользоваться Read и абсолютными путями.

## Где остановился
- SPEC-AUDIT.md: verdict concerns, 2 отклонения.

## Чего не хватило
- Нет.
