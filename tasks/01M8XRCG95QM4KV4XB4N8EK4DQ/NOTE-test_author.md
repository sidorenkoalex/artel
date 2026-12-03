# Записка test_author — 01M8XRCG95QM4KV4XB4N8EK4DQ

## Выяснено
- Планка: acceptance_tests/_stand.py (общий код: построение стенда с подменой idgen.new_task_id литералом,
  снимок «Состояния стенда», счётчик запусков через Popen._execute_child, проверки изоляции) +
  test_ac1_stand_equal.py (6 классов + случай окружения), test_ac2_git_launches.py, test_ac3_template_isolation.py,
  test_ac4_transition_params.py (5 классов; литералы баз — sha256 текстов на origin/main 1e813f7f), test_ac5_no_shared_files.py.
- Все тесты разовые; долгоживущих файлов нет (решение 1 SPEC).
- Красная фаза: 15 failed на `assert hasattr(test_git_fixation, "_pult_stand_template")`.
- Стаб реализации (шаблон в _SANDBOX_CONFIG_DIR, копия без .artel и *.lock внутри .git, update-index --refresh;
  атрибуты/хук у _TransitionSandbox, наследники на super().setUp()) — 15 passed; стаб откачен, рабочая копия чиста.
- В шаблон обязан попасть `targets.yaml` (пишется до cmd_target_init и коммитится прежним путём) — стаб без него падал
  на AC-1/AC-4 (`?? targets.yaml`).
- Мутации проверены: без update-index — AC-1[RealPultGitTest] красен (у песочниц переходов индекс обновляет их коммит базы);
  before_base после коммита базы — AC-4 красен у всех пяти.
- preflight: все проверки пройдены.

## Не сработало
- `cd … && git …` в одной команде отклоняется — git только через `git -C <путь>`.

## Где остановился
- Готово к сдаче.

## Чего не хватило
- Ничего существенного.
