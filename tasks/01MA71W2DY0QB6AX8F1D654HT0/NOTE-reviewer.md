## Выяснено
Итерация 3: все три части пакета прочитаны. show подтвердил review и нужную ветку. HEAD b64d4a14b2d25229f859f0b32b77bfa09bd5f7a2, дерево baf90fedc14b0cee4a4d2477f5e7ad1866fc46b0; пять SHA256 совпали с ANSWER-5. Его актуальное свидетельство sysctl принято.
Найден major R3-F1, runner.py:1790–1791: без набора и role_models модель через ярус несёт провайдера каталога (models.py:643), который может отличаться от провайдера роли. Новый runner подменяет исполнителя. Разовый опыт с реальными resolve_task_role/roles.provider/for_role: tier strong -> claude-opus-5, роль codex через role_providers либо roles.yaml. До (тело run_agent_once из 158d3e85 в памяти) запуск/опрос/два события codex; текущий код — claude. Все попытки ok, окружение изолировано фикстурой journal_attempt; код на диске не менялся. _resolve_role_model учитывает override, но ветка яруса нет; предположение PLAN о всех разрешениях неверно.

## Не сработало
Новых отказов инструментов нет. Зелёные 74 теста и планка не различают провайдера роли и провайдера модели яруса; их фикстура разрешения задаёт одинаковые значения. Новых постоянных тестов не предлагается и не добавлено.

## Где остановился
74 passed, 4 subtests passed in 8.57s; plank-run 9 passed in 4.89s, rc=0, выкладка убрана. Разовый опыт регрессии rc=0; fixtures и песочницы убраны. REVIEW сохранён: iteration 3, status changes_requested, R3-F1 open (major). Guard: GUARD: ок (1 файлов), rc=0. Повтор ANSWER-4 независимо подтвердил до/после: при transient старое тело запускает Codex, пишет Claude; текущее запускает/пишет Codex и не перечитывает слой. Это не снимает R3-F1 для яруса. git status --short пуст; код и тесты не менялись. Мержа, коммита и полного прогона не было.

## Чего не хватило
Для проверки сохранения выбора потребовались точечные тела models.resolve_role/_resolve_role_model, roles.provider/_local_provider_override и models._combat_task_model. Пакет показывал только ветку role_models.
