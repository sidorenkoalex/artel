# Записка spec_auditor (второй круг, SPEC sha 0de6ebf0)

## Выяснено
- Замечания прошлого круга В1–В6 в SPEC закрыты: у AC-4 первой проверкой идёт подпись, у AC-5–7 стоит пометка `ci`, AC-3 подменяет команду функцией с подписью, у AC-1 добавлены случаи 3–4, AC-2 и AC-4 сверяют синтаксис в тексте отказа.
- Опыт `guard.ci_marker_wording_ok` на текстах AC: False только у AC-2 (у него свой тест, пометка не нужна), остальные True.
- Опыт `guard.assertion_changes`: правка, которая меняет только вход (основание в вызове, `ZoneWaitSandbox.interrupted_wait`, `Pult.release_zone`, `test_cmd_zone_release_journals_conscious_risk` с добавленным assertIn), даёт `{}` — находок нет. `weakened_helpers` для помощников пуст. Находку даёт смена вида утверждения: assertTrue на assertEqual в `test_sha_is_kept_next_to_no_answer_flag`. Значит, мандат из 19 элементов шире, чем нужно механически.
- `AUTO_STOP_ZONE_WAIT[1].format(id=…)` на базе работает без ошибки, `zone-release T001;` — провал проверки.

## Где остановился
- Вердикт concerns, SPEC-AUDIT.md написан.

## Чего не хватило
- Как гейт неослабления относит правку помощника к вызывающим функциям: `test_integrity.py:950-990`, `weakened_helpers` — поиск идёт только при непустом наборе ослабленных помощников.
