---
task: 01M8W8S2RTQNM3BG6YGGKM585K
type: answer
author_role: operator
status: ready
schema_version: 2
---

# ANSWER-2: ответ Оператора

## Ответы

---
task: 01M8W8S2RTQNM3BG6YGGKM585K
type: answer
author_role: operator
status: ready
schema_version: 2
---

# ANSWER-2: ответ Оператора

Права сессии на этап; мандат Оператора на задачи волны (03.12.2026).

## Ответы

1. **Вариант A.** В функции `test_ac5_seed_repeats_name_red_shared_node` файла `tests/test_01m8rmm649bjkfcaq894xbyfw5_advance_runs.py` (строка 277) `random.Random(box.seed)` заменяется на `random.Random(20261203)`; остальное тело, утверждения и `parametrize` не меняются. Ни одно утверждение функции от порядка блоков не зависит (строки 287–295). Ограничение расширения зон ANSWER-1 дополняется этой строкой. Неточности ANSWER-1 приняты к сведению: вызов повтора — `orchestrator/advance_gates/acceptance.py:976`; `SeedRepeatSandbox.prepare` — строки 282–322; внешний повтор держат `tests/test_01m52eehsrd93wmphwb5vjyrkd_profile_callers.py:1066` и `tests/test_01m52eehsrd93wmphwb5vjyrkd_profile_callers.py:1242`, отдельного внешнего случая в AC-7 нет.
2. **Вариант A.** Единица проверки — весь узел функции: декораторы, значения параметров по умолчанию, тело, вложенные функции и лямбды. В AC-1 — случай «вызов в декораторе `parametrize` и в умолчании параметра», в AC-3 — «имя уровня модуля, прочитанное в декораторе».
3. **Вариант A.** Функция, которую ветка не меняла, не судится и тогда, когда ветка изменила присваивание имени уровня модуля, которое она читает. В «Не входит» SPEC — явная строка; остаток принят Оператором вместе с ответом 23 к поправке ADR-0033 (вход, которого правило не видит, держит текст скила и ревью).
4. **Вариант A.** Присваивание на уровне тела класса и чтение через `self.`/`<Класс>.` правилом не судятся; явная строка в «Не входит» SPEC; остаток принят так же, как в ответе 3.

## Мандат

Расширение зон разрешено: tests/test_01m48frd9rjdbbvt2sn0fy5g2a_seed_repeats.py, tests/test_01m8rmm649bjkfcaq894xbyfw5_advance_runs.py, tests/test_01m52eehsrd93wmphwb5vjyrkd_profile_callers.py, tests/test_long_lived_transitions.py

Ограничение расширения зон: как в ANSWER-1, и дополнительно в `tests/test_01m8rmm649bjkfcaq894xbyfw5_advance_runs.py`, функция `test_ac5_seed_repeats_name_red_shared_node`: `random.Random(box.seed)` в строке 277 заменяется литералом зерна. Утверждения, имена и число тестовых методов во всех четырёх файлах не меняются.

## Матрица неослабления

| Что меняется | Какое свойство сейчас держит (тест, гейт, лимит, проверка — файл:строка) | Остаётся ли свойство после изменения | Чем покрыто после (тест файл:строка) или «не покрыто» | Решение |
|---|---|---|---|---|
| литерал зерна в перемешивании блоков функции test_ac5_seed_repeats_name_red_shared_node файла tests/test_01m8rmm649bjkfcaq894xbyfw5_advance_runs.py (строка 277) | узел функции общего файла в причине красного повтора; функции разных классов одного файла различаются в причине | да — утверждения строк 287–295 не зависят от порядка блоков | tests/test_01m8rmm649bjkfcaq894xbyfw5_advance_runs.py:256 — те же утверждения на канареечной задаче | ок |
| то же | перебор порядков блоков между запусками | нет — входы в tests/ фиксированы по поправке ADR-0033, А5 | не нужно — свойство снято решением Оператора | ок |
| перенос методов tests/test_01m48frd9rjdbbvt2sn0fy5g2a_seed_repeats.py на канареечную задачу | повтор и эскалация с узлом и зёрнами; число повторов из config; файл без импорта — одно исполнение | да | tests/test_01m48frd9rjdbbvt2sn0fy5g2a_seed_repeats.py:350, tests/test_01m48frd9rjdbbvt2sn0fy5g2a_seed_repeats.py:403, tests/test_01m48frd9rjdbbvt2sn0fy5g2a_seed_repeats.py:422, tests/test_01m48frd9rjdbbvt2sn0fy5g2a_seed_repeats.py:448, tests/test_01m48frd9rjdbbvt2sn0fy5g2a_seed_repeats.py:492, tests/test_01m48frd9rjdbbvt2sn0fy5g2a_seed_repeats.py:512 | ок |
| место повторов у вида «артель» в places() файла tests/test_01m52eehsrd93wmphwb5vjyrkd_profile_callers.py; литерал зерна в образцах tests/test_01m52eehsrd93wmphwb5vjyrkd_profile_callers.py (строка 225) и tests/test_long_lived_transitions.py (строка 103) | как в матрице ANSWER-1 | как в ANSWER-1 | tests/test_01m52eehsrd93wmphwb5vjyrkd_profile_callers.py:1066, tests/test_01m52eehsrd93wmphwb5vjyrkd_profile_callers.py:1242, tests/test_long_lived_transitions.py:494 | ок |
| правило гейта формы не судит изменённое веткой имя уровня модуля при неизменённой читающей функции и атрибут тела класса | — (свойства до задачи не было: правила нет) | — | не покрыто; текст скила и ревью | ок при условии: остаток принят Оператором (ответ 23 к поправке ADR-0033), счёт на первой сверке |

Независимая проверка: годно — проверка 03.12.2026 без контекста сессии (отчёт tests-bp-check-ta4b-mandate.md, повторная проверка); новая правка строки 277 — замена случайного входа литералом в функции, которую перенос уже правит, утверждения от порядка не зависят (сверено чтением строк 287–295).
