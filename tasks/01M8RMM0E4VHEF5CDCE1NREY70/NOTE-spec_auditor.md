# Записка spec_auditor — 01M8RMM0E4VHEF5CDCE1NREY70

## Выяснено
- sha SPEC = 6a835e40… совпадает (git hash-object).
- Т5 уже в дереве: acceptance.py:64-99 long_lived_functions_manifest, :187 _long_lived_manifest_refuses; fsm_advance.py:841 сверка, :851 ёмкость — места SPEC верны. gitcmd.diff_base :2005 верно; guard._collect_qualified_test_functions :1041 верно.
- guard.parse_long_lived_manifest (scripts/guard.py:5016-5028) НЕ отвергает повтор пути (перезапись словаря) — «тем же приёмом» + «повтор пути — ошибка» требует нового правила, не копии.
- Опыт на 3.13: utf-7 + `+AAo-` — ast.parse(bytes) видит Import, ast.parse(str) нет; `\xff` в комментарии ast.parse(bytes) пропускает, decode падает; BOM → utf-8-sig; latin-1 → iso8859-1. detect_encoding на `# coding: foobar` и BOM+latin-1 бросает SyntaxError — SPEC шагом не называет.
- ast.dump на 3.13 опускает пустые поля (show_empty), а минимальная версия стека 3.11 (scripts/stack_ci.py --min) — сумма зависит от версии интерпретатора; хранимые строки перечня треб. 2 протухают при смене Python пульта.
- Тесты Т5 (tests/test_01m8q3y2…_manifest_boundaries.py:425) проходят с гейтом: третья функция в базе, правка комментария.
- conftest.py защищён (config.PROTECTED_PATHS) — обход через conftest закрыт иначе.
- tests/test_01m484rnv3…_gate_target_guard.py сторожит все advance_gates/*.py — новый модуль тоже.

## Не сработало
- Запись в /tmp и heredoc запрещены — опыты через `python3 -c`.

## Где остановился
- SPEC-AUDIT.md сдан: status ready, verdict concerns, 7 отклонений (главные: зависимость суммы от версии Python; SyntaxError detect_encoding не описан; повторное def чужой функции обходит (в)/(г)). guard.py — ок.

## Чего не хватило
- Нет python3.11 на машине — разницу ast.dump 3.11/3.13 подтвердил по документированному поведению 3.13 и выводу 3.13, не прогоном 3.11.
