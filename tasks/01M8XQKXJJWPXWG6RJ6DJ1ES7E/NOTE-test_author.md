# Записка test_author

## Выяснено
- Планка: `acceptance_tests/test_rng_seed_literal.py` (группа разовый), `test_ac1_rng_seed_is_literal` и `test_ac2_rest_unchanged_and_docstring_line`, `parametrize` по двум путям. Долгоживущих файлов нет (SPEC: оба AC разовые).
- Голова файла читается с диска рабочей копии (`_pult.CODE_ROOT`), коммит d77fa07c — `git show` из неё же.
- На базе 4 провала по верным причинам: находка `::rng` правила и два вызова модуля `random` (AC-1); строки о зерне в докстринге нет (AC-2).
- Стаб в памяти (`generator = random.Random(4242)`, `generator.seed_value = 4242`, `print(f"зерно: {generator.seed_value}")` + строка в конце докстринга) — зелёный; мутации SPEC (имя вместо литерала, `.seed(...)`, `seed_value = 0`, без print, randrange, правка докстринга/утверждения/константы) ловятся.

## Не сработало
- Heredoc `python3 - <<EOF` с `{...}` в Bash отклоняется — временный скрипт файлом в каталоге документов, затем `task-rm`.

## Где остановился
Планка написана, прогнана plank-run (4 failed, ожидаемо), preflight — все проверки пройдены. Шаг сдан.

## Чего не хватило
—
