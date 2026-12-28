# 04. Программная реализация

Все команды ниже выполняются **из корня GitHub-репозитория**. Для численного расчёта не требуется симулятор Kerbal Space Program (KSP), kRPC (программный интерфейс связи Python и KSP) или журнал игры. CSV (текстовый табличный файл с разделителями: запятыми или точками с запятой) хранит измерения и результаты расчёта. См. [словарь имён и разбор кода](imena_koda.md), [сокращения](imena_koda.md#sokrashcheniya) и [игровые состояния](imena_koda.md#sostoyaniya-ksp). Карта формул: [математическая модель](../03_matematicheskaya_model/README.md). Исходный журнал игры: [этап 05](../05_eksperiment_ksp/README.md).

## Установка

Рекомендуется проверенная версия CPython 3.12.16 (стандартная реализация языка Python на языке C, Linux, 64-разрядная архитектура x86); прямые зависимости зафиксированы в `requirements.txt`. Окружение Windows с этими же версиями проверяется отдельно. Исходный эксперимент выполнялся в Python 3.13.7 под Windows. В новом окружении:

```powershell
python -m venv .venv
# Windows: .\.venv\Scripts\Activate.ps1
# Linux/macOS: source .venv/bin/activate
python -m pip install -r requirements.txt
```

Для `raschet_impulsov.py` и `formula_tsiolkovskogo.py` достаточно стандартной библиотеки; NumPy и Matplotlib нужны для численной модели и графиков. Для полного автономного набора тестов нужен также клиент kRPC, поэтому установите `python -m pip install -r 04_programma/trebovaniya_dlya_proverok.txt`. Пакет `krpc` сам по себе не устанавливает игру или сервер.

## 1. Теория (без игровых данных)

```powershell
python 04_programma/skripty/raschet_impulsov.py --body both
python 04_programma/skripty/raschet_teorii.py
python 04_programma/skripty/proverka_orbity.py --theory-only
python 04_programma/sravnenie_metodov/sravnenie_metodov.py --quick
```

`raschet_impulsov.py` рассчитывает идеальный переход на двух планетах: 332,791 м/с на Земле и 503,044 м/с на Кербине, без стоимости выведения. `raschet_teorii.py` выполняет модель земного выведения и аналитический расчёт перехода, создаёт таблицы и рисунки только в `06_rezultaty/teoriya`. `raschet_traektorii.py` — совместимый псевдоним прежней команды; результаты не являются независимым вторым экспериментом. `proverka_orbity.py --theory-only` численно проверяет один вакуумный виток. Модуль `sravnenie_metodov` сравнивает метод Эйлера и метод Рунге–Кутты 4-го порядка (RK4) при одинаковой постановке, не с реальным полётом.

Учебный пример формулы Циолковского: `python 04_programma/skripty/formula_tsiolkovskogo.py 5000 4000 300` (кг, кг, с → 656,487 м/с). Это **не** полученный в полёте результат.

## 2. Обработка архивного полёта KSP 213607 (без запуска игры)

```powershell
python 04_programma/skripty/analiz_poleta_ksp.py
python 04_programma/skripty/grafik_vysoty.py
python 04_programma/skripty/grafik_skorosti.py
python 04_programma/skripty/sravnenie_skorostei.py
python 04_programma/skripty/proverka_orbity.py
python 04_programma/skripty/raschet_impulsov.py --body kerbin --telemetry 05_eksperiment_ksp/telemetriya/telemetriya_213607_ishodnik.csv --telemetry-target-km 800
```

В анализе не следует смешивать три разных источника: архивный CSV (частичные интегралы 451,799 м/с), выдержку консоли (оценка 500,4 м/с) и таблицу экранных кадров v0.9 (модули изменений показаний). На рисунке профиля миссии участок с пропуском 116,66–121,00 с разорван, а этапы с разной частотой записи показаны точками. Расхождение с округлённым расчётом вычисляется относительно именно округлённых исходных значений таблицы v0.9; это не точность измерительного прибора.

**Русская телеметрия.** [Старый исходный CSV](../05_eksperiment_ksp/telemetriya/telemetriya_213607_ishodnik.csv) сохранён без изменений. [Читаемая копия](../05_eksperiment_ksp/telemetriya/telemetriya_213607_ru.csv) содержит те же 2086 строк и значения, поменяны только 17 заголовков на русские имена латиницей. Читатель `chitat_telemetriyu()` принимает оба формата и сопоставляет колонки без изменения расчётов. Чтобы обработать русскую копию, выполните, например:

```powershell
python 04_programma/skripty/analiz_poleta_ksp.py --telemetry 05_eksperiment_ksp/telemetriya/telemetriya_213607_ru.csv --output-dir runs/recheck_ru
```

Для любого нового журнала с прежними заголовками можно создать отдельную русскую копию командой `python 04_programma/skripty/perevesti_telemetriyu.py ИСХОДНЫЙ.csv НОВАЯ_КОПИЯ.csv`; существующие файлы не перезаписываются. [Таблица всех 17 заголовков](imena_koda.md#telemetriya) объясняет значения полей. По умолчанию программы читают исторический оригинал. Анализ полета 213607 принимает обе проверенные версии CSV и соответствующую консоль, включая их точные копии; принадлежность этому архивному опыту проверяется по контрольным суммам SHA-256 (алгоритм хеширования с результатом в 256 бит). Произвольные входные файлы другого опыта не маркируются как 213607. Формат записи в игре оставлен прежним; нового полёта не выполняли.

## Вывод файлов без перезаписи опубликованного результата

Все генераторы (`raschet_teorii.py`, `raschet_traektorii.py`, `analiz_poleta_ksp.py`, три скрипта графиков) принимают `--output-dir КАТАЛОГ`. Например:

```powershell
python 04_programma/skripty/raschet_teorii.py --output-dir runs/recheck
python 04_programma/skripty/analiz_poleta_ksp.py --output-dir runs/recheck
python 04_programma/skripty/grafik_vysoty.py --output-dir runs/recheck
python 04_programma/skripty/grafik_skorosti.py --output-dir runs/recheck
python 04_programma/skripty/sravnenie_skorostei.py --output-dir runs/recheck
```

Всё записывается в подкаталоги `teoriya`, `eksperiment`, `sravnenie` указанной папки. При запуске без флага обновляются только производные файлы в `06_rezultaty`. Сырые CSV, консоль и исходные кадры не переписываются этими командами. Анализ 213607 сначала формирует новый набор отдельно, а затем сохраняет готовые файлы; при ошибке генерации прежние результаты сохраняются. Из пустой папки возникает 10 графиков. Ещё 6 прежних изображений сохранены как архивные иллюстрации; происхождение и перечень — [этап 06](../06_rezultaty/README.md). Архивный JSON (текстовый формат структурированных данных) — точная проекция трёх столбцов 1627 отсчётов из того же CSV, не независимое измерение, сохранён в `06_rezultaty/proishozhdenie`.

## 3. Где искать код

| Задача | Файл |
|---|---|
| Формула круговой скорости, два импульса, полупериод и сход | [model_orbity.py](gelios/modeli/model_orbity.py) — `raschet_perehoda`, `raschet_shoda` |
| Учебное выведение на Земле, RK4, поиск события и круговизация | [vyvedenie_zemlya.py](gelios/modeli/vyvedenie_zemlya.py) — `uskorenie`, `shag_rk4`, `raschet_vyvedeniya` |
| Теоретический эллипс и раздельный анализ исторической миссии | [perehod_i_eksperiment.py](gelios/modeli/perehod_i_eksperiment.py) — `rezultaty_teorii`, `analiz_ksp`, `delta_v_po_zapisi` |
| Разбор форматов, корректность чисел, отсутствие интерполяции пропусков | [dannye_gelios.py](gelios/dannye_gelios.py) |
| Альтернативный двухступенчатый шаблон | [model_vyvedeniya.py](gelios/modeli/model_vyvedeniya.py), [шаблон](gelios/modeli/shablon_parametrov_vyvedeniya.json); не откалиброван по данным полёта и не использовался в основных земных расчётах |
| Сравнение методов | [sravnenie_metodov](sravnenie_metodov/README.md) |
| Автономные тесты, в том числе тесты на подставных объектах | [proverki/proverki_gelios.py](proverki/proverki_gelios.py) |
| Взаимодействие с установленной игрой | [05_eksperiment_ksp](../05_eksperiment_ksp/README.md); новый игровой полёт не выполнялся |

## 4. Автономные тесты

```powershell
python -m pip install -r 04_programma/trebovaniya_dlya_proverok.txt
python 04_programma/proverki/proverki_gelios.py -v
python 04_programma/proverki/proverki_granits.py -v
python 04_programma/skripty/proverit_ishodniki.py
```

Набор из 23 основных тестов охватывает проверку числовых входов, шага и параметров модели, формат телеметрии и пропуски, разбор консоли и таблицы кадров, независимость теории от игровых данных и смысл нижней границы перицентра. Отдельно проверяем короткий разгон, последний шаг перед отсечкой и отклонения обеих высот орбиты. Для [нового полёта](../05_eksperiment_ksp/README.md#5-как-проверить-новый-полёт) предусмотрена отдельная команда. Автономные тесты выполняются без подключения к игре и не заменяют игровой эксперимент. Дополнительные проверки `proverki_granits.py` проверяют граничные случаи данных и сквозное воспроизведение. Число и фактические результаты тестов приведены в [протоколе](../06_rezultaty/proishozhdenie/protokol_proverok.txt). [Список контрольных сумм SHA-256](../06_rezultaty/proishozhdenie/kontrolnye_summy.sha256) хранит контрольные суммы первичных и архивных материалов; `proverit_ishodniki.py` сверяет их побайтно.
