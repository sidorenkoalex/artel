# Записка аналитика

## Выяснено
- ТЗ подробное, требования 1–7 и AC-1..AC-7 сформулированы готово; факты 2, 7 сверены с кодом (config.py:271 `LONG_LIVED_SEED_REPEATS = 3`; образцы без зерна — tests/test_long_lived_transitions.py:103, tests/test_01m52eehsrd93wmphwb5vjyrkd_profile_callers.py:225).
- Блокер: ТЗ само говорит, что тесты факта 7 краснеют, а мандата на их правку/удаление «это ТЗ не даёт». Полный зелёный tests/ держит пульт — без мандата задача не мержима. Классы: seed_repeats.py — SeedDependentEscalationTest, SeedRepeatCountTest, NoSeedSingleRunTest, RedFirstRunTest; profile_callers.py — InDevPlankTest, PultUnchangedTest (share4 ×2, share5); advance_runs.py — модульная функция test_ac5_seed_repeats_name_red_shared_node; long_lived_transitions.py — ManifestBoundariesTest (3 теста).
- Два файла образцов вне зон ТЗ (зоны: только «долгоживущие файлы задачи») — нужна и правка зон.

## Где остановился
- Написан QUESTIONS.md (батч из 2 вопросов), SPEC.md не писался.

## Чего не хватило
- Ничего не искал долго; форма мандата — docs/operator-gates.md:82-96, 393.
