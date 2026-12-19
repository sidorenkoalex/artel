## Выяснено
ТЗ достаточно; SPEC.md готов, status: ready, бюджет $25, три зоны из ТЗ. HEAD c37b4afaa47dd95b4943924555c338eccf22c758 совпал с проверенным пином.
В auto.py:1094,1164,1185,1198 уже есть rounds.raise_once. report.spec_decision_labels (:221) — публичный D4, report импортирует rounds: новая зависимость при загрузке недопустима.
Потребители detail допускают хвост: rounds.py:87 проверяет action; исторический тест :629–646 проверяет число записей и точное alert.message. catalog.cmd_log и watch выводят detail; report отбирает переходы состояния. Message должен остаться дословным.
Разрешённые тестовые места сценарные: RoundsRaiseOnceTest -> InitializedTmpRootTest -> TmpRootTest; light_transition из tests/fixtures.py:93 -> LightTransitionSandbox. SPEC объявляет две функции-сценария, у auto два варианта. Сохранённая регрессия связана с существующими RoundsCountTest/RoundsAlertTest без повторного заказа.
## Не сработало
cat отсутствует в PATH; чтение выполнено через pathlib. Фикстуры находятся в tests/fixtures.py, не tests/conftest.py. knowledge по rounds.py не нашёл карточек.
## Где остановился
SPEC завершён. Финальный guard: «ок (1 файлов)». spec_green_check: expected=actual=пустое множество, отказа нет; декларация двух сценариев разобрана без ошибок. Код репозитория не изменён; тесты и живые журналы не запускались и не читались.
## Чего не хватило
Для проверки пригодности тестовых мест понадобилось наследование песочниц. Носители стоимости различаются: spend.py:185–191, retro.py:82–86; KNOWN и finished нельзя просто складывать.
