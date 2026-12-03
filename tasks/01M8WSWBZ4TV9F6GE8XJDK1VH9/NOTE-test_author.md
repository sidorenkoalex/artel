# Записка test_author

## Выяснено
- AC-1, AC-2 — дописаны функциями в tests/test_advance_gates_acceptance.py
  (`test_ac1_record_criterion_ignores_variant_tail`,
  `test_ac2_red_variant_with_separator_in_tail_refused`), используют модульный
  `Profile` namedtuple файла; отчёт дублёра — `junit-xml`.
- AC-3 — планка acceptance_tests/test_ac3_vitest_and_labelled_unchanged.py,
  «Группа: разовый», «Зелёный с рождения:».
- На базе: AC-1 и AC-2 красны провалом assert (None≠1; находок нет), AC-3 зелёный.
- Стаб (`if not cfile.labelled and report != REPORT_VITEST: name =
  node_test_name(name)` до rsplit) — все зелёные; мутация без условия
  отчёта краснит AC-3. Стаб откачен, код базы не тронут.
- preflight — все проверки пройдены.

## Не сработало
- `cat`/`ls`/пайпы с абсолютными путями в Bash требуют подтверждения — читать Read'ом.

## Где остановился
- Шаг завершён.

## Чего не хватило
- Ничего существенного.
