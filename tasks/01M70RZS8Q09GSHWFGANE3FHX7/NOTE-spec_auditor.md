# Записка spec_auditor — 01M70RZS8Q09GSHWFGANE3FHX7

## Выяснено
- Места SPEC верны: config.py:883 is_protected_path (без изменений с a3b4fc004), project_profile.py:46-62 mask_matches, targets.py:971 check, :232 TargetsError, zones.py:37-44; гейт зон звонится в fsm_advance.in_dev (:852) на in_dev -> verifying.
- Литералы AC-1..AC-3 совпадают с mask_matches; прежняя формула на всех позитивных — False (красны до кода).
- mask_matches('**/.claude/', 'a/.claude/x') = False, а is_protected_path — True: AC-5/треб. 2 «на одних входах одинаково» буквально неверно для формы `**/<каталог>/`.
- Маска с `*`, оканчивающаяся `/` (`src/*/`, `**/node*/`), по mask_matches не совпадает ни с одним путём файла — тихая незащита.
- yamlmini: `no_paths: [a[bc].yml]` — YamlError «вложенные потоковые списки» без имени поля; `[a{b,c}.yml]` делится запятой на `a{b`, `c}.yml`.
- AC-7 не проверяет `{` (требование 5 его называет).
- Существующие тесты, которые зовут формулу с масками (test_protected_test_settings MaskEntryTest, wrapper_entry ac3, doctor_lines ac4 `.github/*`, `**/`), по разбору не ломаются.

## Где остановился
SPEC-AUDIT.md записан, verdict concerns.

## Чего не хватило
Разбор потоковых списков yamlmini для `[`/`{` пришлось проверять прогоном.
