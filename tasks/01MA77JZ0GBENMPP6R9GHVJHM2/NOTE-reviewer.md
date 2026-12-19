## Выяснено
REVIEW iteration 1: changes_requested, одно блокирующее R1-F1. Код 19baa7aab795f20174591eaa80fe5d725e01d8af. Обе фазы выполнены. ANSWER-2 разрешает pull.py; старые тесты не изменены, новый файл test_author 575d8d1b7.
Настоящий acceptance_suite на real_git/publication_stand: receivepack перенаправляет push из разрешённого A в B; get-url даёт разрешение. A остаётся H0, B становится H1, отказ возникает лишь после отправки. При добавочном uploadpack чтения тоже идут в B, проверка возвращает GREEN и запрашивает job H1 при H0 в A. Временные HOME/origin, только file transport, поверхности и сборщик настоящие; CI и вложенный раннер — штатные дублёры фикстуры. Оба контекста убраны, код не менялся.
Логи: .artel/logs/suite-run/01MA77JZ0GBENMPP6R9GHVJHM2-review-{receivepack,transport-both,plank,unit}.log в корне Пульта. SHA и карты refs в REVIEW/логах.

## Не сработало
Штатные зелёные проверки не различают receivepack/uploadpack. Сбоев исполнения или уборки нет.

## Где остановился
Планка: 38 passed, exit 0. Адресные тесты: 149 passed, 6 subtests passed, exit 0. Полный набор не запускался. REVIEW записан; guard: «GUARD: ок (1 файлов)», exit 0. Рабочее дерево чистое, закреплённые тесты не менялись, дополнительные постоянные тесты не предлагаются.

## Чего не хватило
Точный контракт транспортной конфигурации Git не раскрывается get-url. Для опыта адресно прочитаны gitcmd и setup/cleanup real_git; причина в R1-F1.
