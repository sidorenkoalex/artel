## Выяснено
HEAD 779dc7fea33c81ce76ddee8d593924fd341b89f1, база SPEC 4e0f3b6c2a8e04369a7adcab640df477e942623a. Производственный diff в шести зонах, плюс регенерация карты; тесты не менялись.
SpecSnapshot хранит исходные байты; три входа передают его до журнала, текст правил и SHA получаются из одного снимка. SPEC выкладывается и сравнивается с baseline/головой байтово. Соседние документы и сдача SPEC Оператора вне аудита используют прежнее чтение.
Прогоны: test_spec_audit_gate + test_spec_zone_decision + test_docs_dir_layout — 169 passed/116.78s; ShaBindingTest + SignalDepthTest + audit_freshness — 17 passed/164.00s; test_spec_budget — 46 passed/6.12s. После уточнения operator_submit штатный plank-run <id> tests/test_spec_audit_gate.py на окончательном дереве: 6 passed, 16.44s, exit 0.
## Не сработало
plank-run без аргумента отказал до pytest: нет разовых acceptance_tests/test_*.py. Поддерживаемый маршрут: plank-run <id> tests/test_spec_audit_gate.py. Наблюдение о недостающей подсказке записано в PLAN.
## Где остановился
Реализация завершена, PLAN ready, карта регенерирована. guard PLAN и diff --check прошли. Тесты и закрепление нетронуты, полный набор не запускался. Код оставлен незакоммиченным для пульта. SHA-256 diff: 7c1bac614d662a25306e175ac73172a9185c02bba07ee0b7e5ed3566a216c921.
## Чего не хватило
В тексте отказа plank-run без аргумента не назван поддерживаемый маршрут с явным долгоживущим модулем.
