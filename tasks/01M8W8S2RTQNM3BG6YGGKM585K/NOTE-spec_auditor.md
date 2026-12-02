# Записка spec_auditor — 01M8W8S2RTQNM3BG6YGGKM585K (визит 3, SPEC sha ce691c16)

## Выяснено
- Решения 1–4 гейта SPEC перенесены в SPEC полностью.
- Разбор ast всего tests/ (код и разбираемые строковые константы): обращений random./secrets. без вызова вне аннотаций нет. Решение 1 существующие тесты не ломает.
- Обход: `R = random.Random`, затем `R()` — исключение «имена классов без вызова» шире нужного (concerns 1).
- «Материалы»: «без import random на уровне модуля» неточно — `carries_random_seed` (acceptance.py:3508) ловит импорт в любом месте (concerns 2).
- Последний update_task в SeedRepeatSandbox.prepare — :319-321 (переход в in_dev), подтверждено.
- SPEC-AUDIT.md сдан: ready, concerns, guard ок.

## Не сработало
- pytest с плагином-подменой (env PYTHONPATH=… python3 -m pytest -p …) требует подтверждения — хвост пробы прошлого визита (long_lived_imports, labelled_gates, size_gate_paths) не прогнан. Временный плагин убран task-rm.

## Где остановился
- Аудит завершён.

## Чего не хватило
- Разрешённого способа прогнать pytest с подменой функции узла (плагин вне рабочего каталога).
