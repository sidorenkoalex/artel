# Записка test_author

## Выяснено
- Все AC (1–5) — в одном долгоживущем файле tests/test_01m8qz91qtb4rxwgr0fwaw9k7h_profile_source.py (треб. 7), планка acceptance_tests пуста.
- Форма (б) AC-1: `artel_target_entry()` с заменой блока `    test_profile:` на `    components:\n      default:` + поля с отступом 8 + `full_suite: ci`, `ci_job`.
- AC-4: мутация «пропуск любого значения» — публичной подменой `targets.load` обёрткой (вырезает строку поля, грузит, вставляет сырое значение); `_profile_value_error` закрыт — патчить его в долгоживущем нельзя.
- AC-2: аудит-хук `sys.addaudithook` ставится один раз на процесс, пишет только при включённом флаге.

- Компонент не принимает `install: []` (TargetsError «пустой список») — в форму (б) не переносится; форма (б) грузится `targets.load()`.
- Красная фаза: 3 красных (AC-1[component]: предел 900 вместо 1500; AC-2: открыт настоящий targets.yaml; AC-5: нет TARGETS_SOURCE), 4 зелёных (AC-1[test_profile], AC-3×2, AC-4).
- Стаб (TARGETS_SOURCE = "targets:\n"+artel_target_entry(); setUp берёт его; test_ac18 берёт module.TARGETS_SOURCE и патчит его) — 13/13 зелёные; мутации «test_ac18 читает настоящий файл», «копия при импорте», «test_ac18 патчит config.TARGETS», «setUp читает config.TARGETS» — каждая краснит свой тест. Стаб откачен.

## Не сработало
- В оболочке нет cat/ls/cp — читать через Read/sed/grep, правки через python3.
- plank-run отказывает «планки нет» — acceptance_tests пуст, все AC в долгоживущем файле; гонял pytest по пути файла.

## Где остановился
Готово: preflight — все проверки пройдены.

## Чего не хватило
—
