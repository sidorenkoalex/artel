# Записка spec_auditor

## Выяснено
- Аудит 3 (SPEC sha 37133f0d, после решения гейта №2). Решения №2.1–2.3 отражены дословно.
- Опытом на базе d5052404 (inspect, без git): getsource(amend._rule_plank_errors) содержит size_marks и sandbox_sources; sandbox_sources есть у шести функций AC-2, size_marks нет ни у одной; amend._sandbox_sources есть — все утверждения AC-2 на базе ложны.
- Ссылки матрицы ANSWER-1 (amend.py:292, :360, :1554, :1888; project_profile.py:713–714; guard.py:4486–4490) подтверждены.

## Не сработало
- `$VAR` в Bash-команде отклоняется — пути писать литералом / через python3 -c.

## Где остановился
- SPEC-AUDIT.md сдан: ready, concerns. Замечания: (1) строка мандата называет test_ac7/test_ac6_plank целиком — шире снимаемого; (2) матрица ANSWER-1 нумерует AC по ТЗ (AC-5/AC-6 вместо AC-4/AC-5 SPEC).

## Чего не хватило
- Ничего существенного.
