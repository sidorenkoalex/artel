## Выяснено
Итерация 3, HEAD c4361e5d9ae5bf40210babd50ff6782da1998060. Пакет прочитан полностью, show подтвердил review перед записью. R1-F1 закрыт: четыре переменные транспорта и пустой GIT_SSH_COMMAND дают отказ до remote-read/push/proof/job; прямой confirm отказывает. Local/A/B refs и строка задачи неизменны, документы также не отправляются. Обычный контроль GREEN: документы, код H1, затем job(H1,H1); B неизменен. Отдельный prepare с переопределением не подтверждает published_before.

## Не сработало
Первый диагностический скрипт exit 1: неверное поле FullSuiteRun.status; полная уборка не подтверждена (root отсутствует, отдельный origin не проверен). Второй скрипт исполнил все случаи и уборку, но итоговый assert ошибочно ожидал stdout от suite. Факты из сохранённого лога отдельно проверены по FullSuiteRun/журналу/refs/трассе, exit 0. Эти ошибки не объявлены зелёными прогонами; описаны в REVIEW.

## Где остановился
97 passed адресных тестов, exit 0; штатный plank-run 38 passed, exit 0, 66.69 s, выкладка убрана. Дерево чистое. REVIEW iteration 3 approved, R1-F1 accepted; guard артефакта: «GUARD: ок (1 файлов)», exit 0. Код и тесты не менялись. Логи .artel/logs/suite-run/*review3-*.log, хеши в REVIEW.

## Чего не хватило
Для R1-F1 потребовались точечные github_adapter, gitcmd.pult_env/git/in_repo, вызов допуска в pull и существующая publication_stand/real_git с уборкой. Диагностический скрипт должен проверять outcome/возвращаемый detail, а не status/stdout.
