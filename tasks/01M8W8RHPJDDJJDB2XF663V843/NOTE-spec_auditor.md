# Записка spec_auditor — 01M8W8RHPJDDJJDB2XF663V843

## Выяснено
- Все ссылки файл:строка SPEC/ТЗ сверены с кодом — верны (mutation_run.py:380-395, :516-519; suite_run.py:333, 351-361; project_profile.py:547-557; acceptance.py:4272-4276; targets.yaml:55-70; тест 01m5npk…:88-106, :1081).
- Опытом: единственный компонент с `workdir` или `env` без `runner: pytest-own|compose` — запись не годна (targets.py:1681-1688), profile_of → PROFILE_UNREAD, отказ текстом «профиль тестов проекта «…» не прочитан …», а не PROFILE_REFUSAL. С `runner: pytest-own` отказ уже даёт проверка раннера. Значит случай AC-3 «компонент с workdir» либо ничего не ловит, либо невыполним.
- repo_context.profile_of (repo_context.py:189-190) отдаёт только targets.PROFILE_FIELDS: `report_args`, `select`, `tools` в values нет — реализация должна читать компонент сама; AC-3 не проверяет `select`, `tools`, `env`, `compose`.
- guard на SPEC: ок; sha SPEC = fdf68621….

## Не сработало
- Bash с `cd …;` и `$W` требует подтверждения — используй абсолютные пути и `cd X && cmd`.

## Где остановился
- Вердикт concerns, SPEC-AUDIT.md записан.

## Чего не хватило
- Правило «workdir/env только при собственном раннере» у единственного компонента — targets._check_component_rules, нашёл через grep PROFILE_OWN_RUNNER_ONLY.
