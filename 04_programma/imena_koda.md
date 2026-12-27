# Обозначения в программе

В расчёте `radius_m` — радиус планеты в метрах, `mu_m3_s2` — гравитационный параметр в м³/с². Функция `raschet_perehoda` принимает параметры планеты и высоты двух орбит в метрах.

## Автономная проверка программы

Исходный набор содержит 22 автономных теста; дополнительные проверки граничных случаев и воспроизведения описаны в [программной инструкции](README.md#4-автономные-тесты). Фактические результаты запуска приведены в [протоколе](../06_rezultaty/proishozhdenie/protokol_proverok.txt). Автономная проверка не заменяет повторный полёт в симуляторе Kerbal Space Program (KSP).

<a id="telemetriya"></a>
## Поля русской копии телеметрии

[Оригинал](../05_eksperiment_ksp/telemetriya/telemetriya_213607_ishodnik.csv) не изменён; [копия](../05_eksperiment_ksp/telemetriya/telemetriya_213607_ru.csv) содержит ровно те же байты данных после первой строки. Это не новое измерение. `chitat_telemetriyu()` распознаёт новые колонки и в памяти приводит к прежней схеме расчёта. Вызовы `deploy()`, `flight.speed`, `orbit.speed` и другие имена внешнего интерфейса kRPC остаются без изменений. Значения состояний внутри исходных и русифицированных таблиц также не меняются.

| Оригинал | Русский заголовок латиницей | Что означает |
|---|---|---|
| `t_s` | `vremya_s` | Время миссии, с |
| `stage` | `etap` | Этап миссии |
| `altitude_m` | `vysota_m` | Высота над средним уровнем поверхности, м |
| `vertical_speed_ms` | `vertikalnaya_skorost_m_s` | Вертикальная скорость, м/с |
| `surface_speed_ms` | `skorost_otnositelno_poverhnosti_m_s` | Скорость относительно поверхности, м/с |
| `dynamic_pressure_pa` | `dinamicheskoe_davlenie_pa` | Динамическое давление, Па |
| `orbital_speed_ms` | `orbitalnaya_skorost_m_s` | Орбитальная скорость, м/с |
| `mass_kg` | `massa_kg` | Масса, кг |
| `apoapsis_m` | `apotsentr_m` | Высота апоцентра, м |
| `periapsis_m` | `peritsentr_m` | Высота перицентра, м |
| `eccentricity` | `ekstsentrisitet` | Эксцентриситет, без единицы |
| `thrust_N` | `tyaga_n` | Тяга, Н |
| `available_thrust_N` | `dostupnaya_tyaga_n` | Доступная тяга, Н |
| `electric_charge` | `elektricheskii_zaryad` | Электрический заряд по игровой шкале |
| `surface_altitude_m` | `vysota_nad_poverhnostyu_m` | Высота над местным рельефом, м |
| `parachute_states` | `sostoyaniya_parashyutov` | Состояния парашютов из программного интерфейса |
| `parachute_safe_states` | `bezopasnost_parashyutov` | Состояния безопасности раскрытия из программного интерфейса |

Библиотека `csv.DictReader` читает эти названия как ключи таблицы. Для сохранения совместимости код сопоставляет русские ключи с исходными, не переписывая строки. Название `perevesti_zagolovok_csv` буквально означает «перевести заголовок CSV». Вспомогательный скрипт `perevesti_telemetriyu.py` можно использовать только для создания новой копии, без замены оригинала.

<a id="sostoyaniya-ksp"></a>
## Игровые состояния и русские обозначения

Русские имена латиницей используются для объяснения смысла. Имена внешнего интерфейса kRPC остаются такими, какими их принимает и возвращает игра. Исторический журнал и точные значения его полей не заменяются.

| Точное имя в игре, данных или Python | Русское обозначение латиницей | Значение по-русски |
|---|---|---|
| `ParachuteState.stowed` (`stowed`) | `ulozhen` | Парашют уложен |
| `ParachuteState.armed` (`armed`) | `podgotovlen` | Подготовлен к раскрытию |
| `ParachuteState.semi_deployed` (`semi_deployed`) | `chastichno_raskryt` | Частично раскрыт |
| `ParachuteState.deployed` (`deployed`) | `polnostyu_raskryt` | Полностью раскрыт |
| `ParachuteState.cut` (`cut`) | `srezan` | Парашют срезан (отсоединён) |
| `VesselSituation.landed` (`landed`) | `posadka_na_sushu` | Посадка на сушу |
| `VesselSituation.splashed` (`splashed`) | `privodnenie` | Приводнение |
| `ParachuteSafeState.safe` (`safe`) | `bezopasno` | Раскрытие считается безопасным по игровой оценке |
| `ParachuteSafeState.risky` (`risky`) | `riskovanno` | Раскрытие считается рискованным |
| `ParachuteSafeState.unsafe` (`unsafe`) | `nebezopasno` | Раскрытие считается небезопасным |
| `ParachuteSafeState.none` (`none`) | `net_otsenki` | Отдельная оценка безопасности не задана; это не сообщение о повреждении |
| `safe_state` | `bezopasnost_raskrytiya` | Свойство: оценка безопасности раскрытия |
| `state` | `sostoyanie` | Свойство: текущее состояние |
| `deploy()` | `raskryt_parashyut` | Внешний метод игры «раскрыть парашют»; вызов команды, не измерение момента полного раскрытия |
| `deployed` как логическое свойство | `raskryt` | Признак раскрытия; для различения частичного и полного состояния читают `state` |
| `checked` | `s_proverkoi` | Режим с дополнительной проверкой и расширенной записью состояния |
| `situation` | `sostoyanie_apparata` | Поле состояния аппарата, включая посадку или приводнение |

В сохранённых измерениях состояние `chastichno_raskryt` (частично раскрыт) впервые зарегистрировано на высоте 16,407 км, `polnostyu_raskryt` (полностью раскрыт) — на 1,182 км. Это высоты первых отсчётов, а не точные высоты событий. В консоли сохранено исходное `VesselSituation.splashed` — подтверждение приводнения. Вариант текущей программы `polet_gelios_s_proverkoi.py` включает режим с дополнительной проверкой; полный исторический исходник по нему не восстанавливается. [Описание опыта и его границ](../05_eksperiment_ksp/README.md).

<a id="sokrashcheniya"></a>
## Сокращения и форматы

| Сокращение | Полное название или смысл |
|---|---|
| МАИ | Московский авиационный институт |
| ГОСТ | Государственный стандарт |
| СИ | Международная система единиц |
| ИИ | Искусственный интеллект |
| KSP | Kerbal Space Program — космический игровой симулятор |
| kRPC | Название программного интерфейса связи Python и Kerbal Space Program; RPC означает Remote Procedure Call (удалённый вызов процедуры) |
| API | Application Programming Interface — программный интерфейс |
| CSV | Comma-Separated Values — текстовый табличный файл с разделителями; в проекте запятые или точки с запятой |
| JSON | JavaScript Object Notation — текстовый формат структурированных данных |
| SHA-256 | Secure Hash Algorithm — алгоритм хеширования с результатом в 256 бит, используемым как контрольная сумма |
| RK4 | Метод Рунге–Кутты 4-го порядка |
| DOP853 | Метод Дормана–Принса 8-го порядка с вложенными оценками 5-го и 3-го порядков; отдельный численный контроль |
| PNG | Portable Network Graphics — формат растровых изображений |
| SVG | Scalable Vector Graphics — масштабируемая векторная графика |
| PDF | Portable Document Format — формат документов для просмотра и печати |
| XML | Extensible Markup Language — расширяемый язык разметки (формат представления структурированных данных) |
| DOCX | Формат редактируемого документа Word в семействе Office Open XML |
| PPTX | Формат презентации PowerPoint в семействе Office Open XML |
| MP4 | MPEG-4 Part 14 — формат-контейнер видео и звука; MPEG — Moving Picture Experts Group |
| VAB | Vehicle Assembly Building — сборочный цех аппаратов в KSP |
| NASA | National Aeronautics and Space Administration — Национальное управление США по аэронавтике и исследованию космического пространства |
| NSSDC | National Space Science Data Center — Национальный центр данных космической науки NASA |
| JPL | Jet Propulsion Laboratory — Лаборатория реактивного движения |
| NGA | National Geospatial-Intelligence Agency — Национальное агентство геопространственной разведки США |
| WGS 84 (WGS84) | World Geodetic System 1984 — Всемирная геодезическая система 1984 года |
| TU Delft | Delft University of Technology — Делфтский технический университет |

В формулах распространены обозначения Δv (изменение скорости), μ (гравитационный параметр), R (радиус планеты), a (большая полуось), e (эксцентриситет), Q (динамическое давление), I_sp (удельный импульс), C_D (коэффициент сопротивления). Единицы и вывод формул приведены в [математической модели](../03_matematicheskaya_model/README.md).
