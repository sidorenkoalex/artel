---
task: 01MA6YHDVED2GVQY3H08E8H38Z
type: answer
author_role: operator
status: ready
schema_version: 2
---

# ANSWER-9: ответ Оператора

## Ответы

Вариант A по PLAN 30186af6cf3861e5e2d52cd1d8ebc594b11f4ad4. Подтверждаю применимость ANSWER-1–3 без расширения. Продолжить реализацию по SPEC. Код и база по указанным ниже проверкам не расходятся с исследованной версией. Между базой и новой вершиной main менялись только docs/backlog.md и docs/roadmap.md. База SPEC f3129a1cc61b1dd7ae42a601f768c96989593395 остаётся исторической.
Выписка С2.2. Проверены БД Пульта, код ветки и git-объекты. Задача 01MA6YHDVED2GVQY3H08E8H38Z, tests_locked_sha 50b621c4c3deff58233f44fde90075c788a4be6e, документы cda7f521e77b0bc78dbe4ff63b72f5eb6393e8e5, код b3ee6d6e947c062c9b28cc2194f361c5876d24e5. База сравнения Пульта gitcmd.diff_base по origin/main — 42774f087d2fa0af742163643918e105f92cbd0e. Вершина origin/main при сверке e16e6b93890232445dfe10632b5c9958356c7b18. Полные перечни из коммита действующего лока по пути tasks/01MA6YHDVED2GVQY3H08E8H38Z/acceptance_tests/:
long_lived.sha256.txt SHA256 e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855
Файл присутствует и пуст (0 байтов).
long_lived_functions.sha256.txt SHA256 188b75d44ed06fafe6f6fed858ee2e5539521f873cbe91a46e1be8c06ba2f8ef
d7ac98f562d5c110658068f7c3b0a18e2d97789781ee4b882b59151d233e9f51  tests/test_canary_cleanup_contract.py::test_ac1_cleanup_requires_complete_final_confirmation
63400ee8f75efac95953cf9902096785180f123f7064f406f39445a064767b94  tests/test_canary_cleanup_contract.py::test_ac2_only_registered_retained_pair_is_protected
f8b01cd22fc28221d3a57b42ac68c0aba34dd62a39af8a247c63e8ecfed78ff8  tests/test_canary_cleanup_contract.py::test_ac3_timeout_retains_pair_across_owner_death_and_stale_doctor_search
long_lived_module_code.sha256.txt SHA256 a2275fb7b176bf19a52269a83a5890ede961f7b45e82fc77d082670b30c189b7
965417416cea2103ed03d9bb17921f9558fe934e574e254cbe4bf8e4d42b8313 -  tests/test_canary_cleanup_contract.py
Строки и суммы PLAN совпали. Все 3 суммы функций и сумма кода вне функций сверены с кодом через guard, в базе нового модуля нет. Исторические файлы отсутствуют во всех трёх перечнях текущей задачи. Ни один из новых тестов менять не разрешено.
Исторический лок 01M583RM59DHDRDH877AERAVMD 6b3e6b2794d2092b8f0c3709450852c1bd60c821, файл целиком: dfd0bc9ba0635f767f9ae01afbc9c8b04b6e7eb971f8a848529f9ce549bb2856  tests/test_01m583rm59dhdrdh877aeravmd_early_signal.py. Сейчас в базе и коде dfd0bc9ba0635f767f9ae01afbc9c8b04b6e7eb971f8a848529f9ce549bb2856.
Исторический лок 01M4AXPY1PY4PS1YAFAMD47VBY 647310db13332a65dc03b3716fe17885a2d6e68a, файл целиком: a12f2df83065115b803ccae5a30750c4bfec26eeade5f03ea175bf243a211631  tests/test_01m4axpy1py4ps1yafamd47vby_canary_lifecycle.py. Сейчас в базе и коде e4e938dd6acc85d99b2c979d6c8ef544b899d0472863428ab7cd9b2a0c5a2b89.
Для профиля использован сохранённый в ANSWER-2 источник GitHub. БД по-прежнему указывает на тот же лок, повторно сверен blob edd0408ace94318e49e02898262d7ef3d69013fb. Локального коммита нет.
Исторический лок 01M3V4ZPB6HFDJ36MTDAQG5VNT aa388fd9331a203087c92b923ed5633405cc478d, файл целиком: 03500399e771bba04e6a46fadbdfc498162af3dfabc14cf945359eeeb4362093  tests/test_01m3v4zpb6hfdj36mtdaqg5vnt_canary_profile.py. Сейчас в базе и коде 03500399e771bba04e6a46fadbdfc498162af3dfabc14cf945359eeeb4362093.

Для canary_lifecycle с момента исторического лока уже внесено усиление db9617711. Сверено совпадение текущей версии с этим коммитом. Не откатывать его. Сохранить наблюдение живых групп перед сигналом, все прежние проверки удаления, успеха и исключения, все девять методов профиля. Разрешены только имитаторы _EARLY_CHILD и _CHILD, имитатор в CanaryProfileTest.setUp.launch и ровно оговорённый в ANSWER-3 подслучай таймаута AC-4 с SystemExit(1). Остальные исторические проверки без правки. Все ограничения, матрицы и конкретные границы ANSWER-1–3 сохраняются. Никаких межзадачных изменений лока.

При смене кода или базы сверить применимость заново по этому снимку и фактическому diff. Для новых проверок контрактного модуля должны сохраниться все три суммы и сумма вне функций. Если недоступен ps или другая необходимая проверка, передать по С2.1 одним пакетом команды, версии, результат доступных проверок и конкретную недостающую часть на подготовленном коде. Роль не получает доступ к БД и ссылкам Пульта. Не использовать зелёную модель как доказательство реализации.
