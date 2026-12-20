---
task: 01MA8X7X9F75DY0AHFX09X3G2F
type: answer
author_role: operator
status: ready
schema_version: 2
---

# ANSWER-3: ответ Оператора

## Ответы

Вариант А. Недостающая проверка подтверждена Операторской сессией 20.12.2026 вне ограниченной среды роли. Привилегии роли не менялись. На том же содержимом повторять отказ среды не надо. Заверши PLAN по фактам при неизменной реализации. При изменении дерева сообщи точный дифф, чтобы сверить актуальность.

В изолированной копии коммита e95de4ff7ca1a5eec82228b9b0af2d70306306d1, дерево 6cfbb1ba3d0006039259ee544ec3f7132885f0ae, пин 2ad8627a7ba9ce31ab957c54721d04a7b965741d, лок c2c1fb8e78d2c016f9c8b00f6dd735735f332233. Хеши четырёх файлов поставки, tests/test_report.py, обоих перечней и markers.py совпадают с таблицей PLAN. git diff --binary от aa5551db2cded505a6ee2da284685f4db19f262f совпадает, SHA256 efd7caa9dfa3b974d79208b3caa71e883c950fe7548e8285e2865537432ba69f. Приложений нет. Python окружения Пульта. /bin/ps доступен, sysctl kern.maxprocperuid = 4000. Команды в своих группах с внешними пределами 175 и 240 с.

python3 -m pytest tests/test_step_cost.py::CmdRunCostTest::test_no_warning_below_the_threshold -q -p no:cacheprovider -p timeout -o timeout=120
Результат: 1 passed in 0.77s, предупреждения нет, ограничения runner и тест не менялись.

python3 -m pytest tests/test_report.py tests/test_rounds.py tests/test_01m59dp2gv3san54m562cqy42r_rounds.py tests/test_step_cost.py tests/test_token_rate_divergence.py -q -p no:cacheprovider -p timeout -o timeout=120
Результат: 180 passed, 508 subtests passed in 5.54s. Сверены прежние CLI, алерты, фильтр окна, метрики, калибровка и начисление. От базы 4e0f3b6c в spend.py добавлено чтение после known_cost_breakdown без правок пишущих веток, в rounds.py добавлен расчёт покрытия без изменения count и порогов, в report.py меняется блок кругов. В тестах только три закреплённых метода, в карте регенерация.

Свидетельство AC-4 на этом дереве. Во временной БД TmpRootTest три задачи spec_writing. Реальная cmd_report, заменены store.db на изолированное соединение и token_rate_divergence на None. Данные T801 — KNOWN analyst 1.2345, PARTIAL spec_auditor 0.1111, KNOWN developer 2.0000, CLI 0.75 и 1.25, повтор finished. T802 — KNOWN ноль и UNKNOWN, T803 — UNCHARGED и KNOWN с нечитаемой ценой и посторонней суммой. Штатный HTML включает блок rounds_html тех же данных. Наблюдение: видны отдельные колонки CLI 0.75 / 2.00 и известного тарифа 1.3456 / 3.3456 с частичностью обеих сумм, известный ноль отличается от отсутствия измерений, n=2 / 2, источники и точность подписаны, есть предупреждение об ограничениях факта CLI. Изолированный запуск с проверкой адреса импорта: python3 -m pytest --rootdir=. --confcutdir=. --import-mode=importlib -p no:xdist -p no:cacheprovider -q -s ../test_report_witness.py с PYTHONPATH, указывающим на корень изолированной копии, R22_OUT=two-ac4 и EXPECT_R22=1. Результат 1 passed. Приёмка отдельно перепроверит итоговый SHA.

Повторная сверка исправления AC-1 и приёмки AC-4 на этом же дереве. Изменились только разбор двух префиксов в spend.py и версия в карте. Той же командой с заменой пути на ../test_arn.py::Witness::test_arn, штатные писатели с синтетическим тарифом input=1 за миллион и моделями example и arn:aws:bedrock:model/x. Обе дали по 1.3456 за KNOWN и PARTIAL, в готовом HTML видны 2.6912 / 2.6912 при n=2 / 2, 1 passed. На прежней версии этот опыт провалился. Повторный расчёт фиксированного окна по переданным данным даёт 426.3579 / 885.9834. Прежние проверки не ослаблены.

## Матрица неослабления

| Что меняется | Какое свойство сейчас держит | Остаётся ли свойство после изменения | Чем покрыто после | Решение |
|---|---|---|---|---|
| Место исполнения | Отсутствие предупреждения ниже порога | остаётся | tests/test_step_cost.py:857 без изменений, 1 passed | ок |
| Подтверждение совместимости | Старая проверка нулевой оценки | остаётся | tests/test_report.py:191, проверена также в составе 180 тестов | ок |
