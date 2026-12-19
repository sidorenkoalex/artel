## Выяснено
Итерация 2, код 53dba9b7d529139e332c5e875070bf1d3fe1e874, чистое дерево. Пакет прочитан полностью, show подтвердил review. R1-F1 закрыт частично: receivepack, uploadpack, сочетание и ошибка config теперь отказывают до удалённых чтений/отправок/CI. Обычный контроль GREEN, ровно одна отправка H1 и только изменение своей ветки A; B неизменен.
Независимый опыт GIT_SSH_COMMAND воспроизвёл оставшийся дефект того же класса: запись проекта и origin указывают ssh://fixture.invalid/<путь A>, переменная задаёт локальный SSH-дублёр, исполняющий git-upload-pack/git-receive-pack только B. _publication_destination=True; A остался H0=9618faf09ba1b4972507e0a0f3e0c47b4f528b64, B стал H1=eb4ee0434d7a246bb58b19ad0a72bcc33fbff5f6; один push, job(H1) при A=H0, suite GREEN. Строка задачи acceptance неизменна; переход FSM не исполнялся. Настоящие Git, сборщик и поверхности, CI/раннер — штатные дублёры. Сокеты/сеть не использовались, все контексты убраны, exit 0. gitcmd.git сохраняет GIT_*; новый допуск читает только config/URL.

## Не сработало
Проверка config --list не охватывает команду транспорта из окружения. Адресные тесты зелёные, но этот вход не различают. Ошибок подготовки и уборки опытов нет.

## Где остановился
97 passed (test_acceptance_branch_publication.py, test_github_adapter.py), exit 0. Пять контрольных опытов и опыт окружения завершились, логи в .artel/logs/suite-run/*review2-{unit,examples,env-transport}.log. Штатный plank-run: 38 passed, exit 0, итог Пульта 73.34 s; выкладка убрана, дерево чистое. REVIEW записан: changes_requested, iteration 2, R1-F1 needs_work; код и тесты не менялись. Guard REVIEW: «GUARD: ок (1 файлов)», exit 0.

## Чего не хватило
Для проверки транспорта потребовались точечные github_adapter.py, gitcmd.git/in_repo, real_git/publication_stand и их уборка. Список ключей Git не описывает всё окружение запуска транспорта.
