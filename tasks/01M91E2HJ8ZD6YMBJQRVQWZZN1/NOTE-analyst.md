# Записка analyst

## Выяснено
- ТЗ подробное и самодостаточное: требования 1–7, AC-1…AC-5 с входами и мутациями, зоны и «не входит» заданы Оператором.
- Факты ТЗ сверены по коду: `store.insert_canary_run` (store.py:2105, время из `now()` модуля store — подмена `mock.patch.object(store, "now")` работает), `store.green_canary_runs` (store.py:2150, ORDER BY created_at DESC), `all_checks` (doctor/cli.py:277 `check_canary_trigger`, затем 280 `check_canary_live`), `RoleLogPoolLeakCheckTest.setUp` (tests/test_doctor_canary_pool.py:35, `self.conn`).
- Бюджет: `orchestrator/config.py` и `tests/` — общие зоны (config.COMMON_ZONES), файлов зоны вне общих — 3, критериев 5 → класс $25, совпадает с рамкой ТЗ.

## Не сработало
- Bash с `cd`/цепочками в шаге отклоняется — читать через Read, grep по абсолютному пути одной командой.

## Где остановился
- SPEC.md написан, status: ready; guard ок. Guard ловил: нумерованный список «1.» внутри «Критериев приёмки» (переписан в «- (1)») и неклассифицированный путь ADR-0019 (добавлен в «Не входит» как только чтение).

## Чего не хватило
- Ничего существенного.
