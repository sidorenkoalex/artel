---
task: 01M8XQKXJJWPXWG6RJ6DJ1ES7E
type: answer
author_role: operator
status: ready
schema_version: 2
---

# ANSWER-1: ответ Оператора

## Ответы

---
task: 01M8XQKXJJWPXWG6RJ6DJ1ES7E
type: answer
author_role: operator
status: ready
schema_version: 2
---

# ANSWER-1: ответ Оператора

Права сессии на этап; мандат Оператора на тесты без ослабления (03.12.2026). Основание — отказ гейта неослабления тестов на переходе `in_dev → verifying` 03.12 18:24Z.

## Ответы

1. **Находка ложная, правка принимается.** Гейт неослабления назвал ослаблением замену чисел `1` и `30` (выражение `1 << 30` в `random.randrange`) на литерал `20261203` в фикстуре `rng` — «правило не умеет оценить строгость» — и приписал её каждому тесту, берущему фикстуру. Утверждения тестов не менялись: дифф ветки против базы 95db58fa — только тело фикстуры `rng` (литерал зерна в `random.Random`, `seed_value`, печать зерна) и одна строка в конце докстринга модуля, ровно по требованиям 1–3 SPEC. Двусторонний прогон: новая версия на базе и старая на ветке — обе зелёные, поведение кода не менялось.

## Мандат

Ослабление тестов разрешено: tests/test_01m8w8rhpjddjjdb2xf663v843_mutation_run.py, tests/test_01m8w8rt0k7wchn46fjc6wqemt_green_rules.py

Ограничение: только фикстура `rng` и докстринг модуля в рамках требований 1–3 SPEC; утверждения, имена, `parametrize` и число тестов обоих файлов не меняются (это держит AC-2 задачи).

## Матрица неослабления

| Что меняется | Какое свойство сейчас держит (тест, гейт, лимит, проверка — файл:строка) | Остаётся ли свойство после изменения | Чем покрыто после (тест файл:строка) или «не покрыто» | Решение |
|---|---|---|---|---|
| tests/test_01m8w8rhpjddjjdb2xf663v843_mutation_run.py — зерно фикстуры `rng` литералом 20261203 | отказ и запуск `mutation-run` у записи-компонента (AC-1…AC-4 задачи 01M8W8RH) | да — те же утверждения на фиксированном наборе входов | tests/test_01m8w8rhpjddjjdb2xf663v843_mutation_run.py:158, tests/test_01m8w8rhpjddjjdb2xf663v843_mutation_run.py:189, tests/test_01m8w8rhpjddjjdb2xf663v843_mutation_run.py:244, tests/test_01m8w8rhpjddjjdb2xf663v843_mutation_run.py:348 | ок |
| tests/test_01m8w8rt0k7wchn46fjc6wqemt_green_rules.py — зерно фикстуры `rng` литералом 20261203 | решение гейта о долгоживущем тесте «Зелёный с рождения» (AC-1…AC-5, AC-7 задачи 01M8W8RT) | да — утверждения и `parametrize` те же | tests/test_01m8w8rt0k7wchn46fjc6wqemt_green_rules.py:122, tests/test_01m8w8rt0k7wchn46fjc6wqemt_green_rules.py:169, tests/test_01m8w8rt0k7wchn46fjc6wqemt_green_rules.py:211, tests/test_01m8w8rt0k7wchn46fjc6wqemt_green_rules.py:282, tests/test_01m8w8rt0k7wchn46fjc6wqemt_green_rules.py:313, tests/test_01m8w8rt0k7wchn46fjc6wqemt_green_rules.py:360, tests/test_01m8w8rt0k7wchn46fjc6wqemt_green_rules.py:413, tests/test_01m8w8rt0k7wchn46fjc6wqemt_green_rules.py:457 | ок |
| tests/test_01m8w8rhpjddjjdb2xf663v843_mutation_run.py, tests/test_01m8w8rt0k7wchn46fjc6wqemt_green_rules.py — входы фиксированы | перебор разных входов между запусками | нет — снято правилом А5 поправки ADR-0033 | не нужно | ок |

Независимая проверка: сверка Оператором диффа ветки 0f7a313c против базы 95db58fa — 9 строк в двух файлах тестов (фикстура `rng`, строка докстринга) и строка `built_at_sha` карты; утверждения не тронуты.
