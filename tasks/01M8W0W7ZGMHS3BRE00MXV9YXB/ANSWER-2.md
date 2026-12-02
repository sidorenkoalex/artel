---
task: 01M8W0W7ZGMHS3BRE00MXV9YXB
type: answer
author_role: operator
status: ready
schema_version: 2
---

# ANSWER-2: ответ Оператора

## Ответы

Основание: план задач по итогам ревизии 02.12, утверждённый Оператором («Да, начинай»), находка CR-2026-12-02-8, и явное слово Оператора на итоговый состав ниже, дословно: «даю мандат» (02.12, задача CR-8, в сессии заведения). Этот ответ несёт только мандат тестов.

1. Что разрешено. Правка эталонов текста миссий ровно под требования 1–3 SPEC (пункт 2а у задачи артели — дописывание в файл модуля из зон; пункт 2 — стиль pytest вместо unittest; бюджет аналитика — в обе стороны в пределах потолка ролей):
   - `tests/test_01m5enwtdd8np9smpfx3jn08j9_author_mission.py`: помощники эталона `MissionSandbox::point_2a` (получает признак артели) и `MissionSandbox::old_mission` (строка пункта 2), докстринг `Ac1OldMissionTest::test_ac1_artel_test_profile_and_pytest_component_unchanged` (упоминание прежней строки);
   - `tests/test_01m551w0tfct2xrq71xfxjdkb9_profile_mission.py::Ac1ArtelMissionsUnchangedTest::test_ac1_artel_missions_keep_long_lived_paragraphs` — ожидаемый абзац 2а артели;
   - `tests/test_01m5aa5ts90rdj2afxb882wtpd_template_hints.py::Ac13OldMissionTextsTest::test_ac13_missions_unchanged_for_artel_sled_and_pair` — ожидаемый абзац 2а артели.

2. Что не разрешено. Ожидаемые тексты внешних проектов (пункт 2а без дописывания), миссий остальных ролей, прочих пунктов миссии автора тестов; утверждения сравнения миссии с эталоном целиком (`assertEqual`/`assertIn` по-прежнему по всему тексту); сценарии, песочницы, имена тестов и строки «Ловит мутацию» — не меняются. Тест `Ac15TemplateMissionTextsTest::test_ac15_test_author_points_for_dir_template` (внешний проект) не трогается.

## Мандат

Ослабление тестов разрешено: tests/test_01m5enwtdd8np9smpfx3jn08j9_author_mission.py::MissionSandbox::point_2a, tests/test_01m5enwtdd8np9smpfx3jn08j9_author_mission.py::MissionSandbox::old_mission, tests/test_01m5enwtdd8np9smpfx3jn08j9_author_mission.py::Ac1OldMissionTest::test_ac1_artel_test_profile_and_pytest_component_unchanged, tests/test_01m551w0tfct2xrq71xfxjdkb9_profile_mission.py::Ac1ArtelMissionsUnchangedTest::test_ac1_artel_missions_keep_long_lived_paragraphs, tests/test_01m5aa5ts90rdj2afxb882wtpd_template_hints.py::Ac13OldMissionTextsTest::test_ac13_missions_unchanged_for_artel_sled_and_pair

## Матрица неослабления

| Что меняется | Какое свойство сейчас держит (тест, гейт, лимит, проверка — файл:строка) | Остаётся ли свойство после изменения | Чем покрыто после (тест файл:строка) или «не покрыто» | Решение |
|---|---|---|---|---|
| tests/test_01m5enwtdd8np9smpfx3jn08j9_author_mission.py::MissionSandbox::point_2a (строка 194) — эталон пункта 2а с признаком артели | миссия автора тестов задачи артели и внешнего проекта совпадает с эталоном целиком | да — сравнение целиком остаётся; эталон артели называет дописывание, эталон внешнего проекта прежний | tests/test_01m5enwtdd8np9smpfx3jn08j9_author_mission.py::Ac1OldMissionTest, tests/test_01m5enwtdd8np9smpfx3jn08j9_author_mission.py::Ac5UndefinedProfileMissionTest, tests/test_01m5enwtdd8np9smpfx3jn08j9_author_mission.py::Ac2LabelledMissionTest; AC-1, AC-2 нового файла задачи | ок |
| tests/test_01m5enwtdd8np9smpfx3jn08j9_author_mission.py::MissionSandbox::old_mission (строка 227) — строка пункта 2 «стиль pytest, функция test_ac<n>_» | пункт 2 миссии проекта без компонента с меткой совпадает с эталоном | да — сравнение целиком; меняется только ожидаемая формулировка под ADR-0027 | tests/test_01m5enwtdd8np9smpfx3jn08j9_author_mission.py::Ac1OldMissionTest, tests/test_01m5enwtdd8np9smpfx3jn08j9_author_mission.py::Ac5UndefinedProfileMissionTest; AC-3 нового файла задачи | ок |
| tests/test_01m5enwtdd8np9smpfx3jn08j9_author_mission.py::Ac1OldMissionTest::test_ac1_artel_test_profile_and_pytest_component_unchanged (строка 279) — докстринг | описание теста, проверок не несёт | да | tests/test_01m5enwtdd8np9smpfx3jn08j9_author_mission.py::Ac1OldMissionTest — утверждения теста не меняются | ок |
| tests/test_01m551w0tfct2xrq71xfxjdkb9_profile_mission.py::Ac1ArtelMissionsUnchangedTest::test_ac1_artel_missions_keep_long_lived_paragraphs (строка 118) — ожидаемый абзац 2а артели | абзац 2а миссий артели присутствует дословно | да — ожидается новый абзац дословно, проверка вхождения та же | tests/test_01m551w0tfct2xrq71xfxjdkb9_profile_mission.py::Ac1ArtelMissionsUnchangedTest; AC-1 нового файла задачи | ок |
| tests/test_01m5aa5ts90rdj2afxb882wtpd_template_hints.py::Ac13OldMissionTextsTest::test_ac13_missions_unchanged_for_artel_sled_and_pair (строка 249) — ожидаемый абзац 2а артели | миссии артели, sled и пары не изменились от правок подсказок шаблона | да — для артели ожидается новый абзац дословно, для sled и пары — прежние тексты | tests/test_01m5aa5ts90rdj2afxb882wtpd_template_hints.py::Ac13OldMissionTextsTest; AC-1, AC-2 нового файла задачи, AC-5 планки | ок |

Независимая проверка: второй аудит SPEC (SPEC-AUDIT.md, spec_sha e402bd97, вердикт concerns) подтвердил факты о коде и места эталонов в трёх файлах тестов (author_mission.py:194, :227; profile_mission.py:136-146; template_hints.py:268-280); отклонений нет. Отмечены: (1) мандат на путь файла по механике шире перечня — ревьюверу сверить, что дифф трёх файлов не трогает утверждений вне названных пяти элементов; (2) фрагмент «пульт откатит» есть и на базе — полноту перечня отката в пункте 2а держит ревью.
