# Словарь имён, сокращений и игровых состояний

В программе используются русские имена латинскими буквами, отражающие смысл величин и операций. Внешний программный интерфейс (API — Application Programming Interface) kRPC связывает Python и симулятор Kerbal Space Program (KSP). Системные имена этого интерфейса сохраняются. `vysota` — высота, `skorost` — скорость, `massa` — масса, `tangazh` — тангаж, `tyaga` — тяга, `sostoyanie` — состояние, `etap` — этап, `stroki` — строки таблицы, `izmereniya` — измерения, `papka` — папка, `put` — путь, `fail` — файл, `raschet` — расчёт, `proverit` — проверить, `nazvanie_detali` — название детали.

## Как читать обозначения

- Обычная переменная привязывает имя к значению: `massa` — масса, `vysota` — высота. Функция — именованное действие, которому можно передать входные данные. Например, `raschet_perehoda(planeta, h1_m, h2_m)` получает планету и две высоты в метрах и возвращает набор расчётных величин.
- `Planeta` — класс, объединяющий параметры тела (имя, гравитационный параметр и радиус); `PerehodGomana` — класс результата расчёта. Словарь `PLANETY` позволяет выбрать тело по ключу, например `kerbin`. Поля класса (`radius_m`, `mu_m3_s2`, `dv1_m_s`) сохраняют прежний машинный контракт и единицы. Внутренние имена в коде переводим, стандартные математические символы `r`, `a`, `v`, `dt`, `MU` оставляем для прямой связи с формулами.
- `main` — привычная точка входа; `if __name__ == "__main__"` означает выполнить программу только при запуске файла напрямую, а не при импорте. `self` обозначает текущий объект, `for` перебирает значения, `if` проверяет условие, `return` возвращает вычисленный результат.
- CSV (текстовый табличный файл с разделителями: запятыми или точками с запятой) удобен для хранения измерений. `csv.DictReader` читает строку как словарь вида «заголовок столбца → значение». JSON (текстовый формат структурированных данных) используется в дополнительном неоткалиброванном шаблоне; PNG (растровый файл рисунка) — результат построения графика. Заголовки исторического оригинала, ключи JSON, параметры запуска и исходные материалы сохранены. Для CSV телеметрии создана отдельная русская копия с теми же данными. Имена собственных файлов также отражают назначение каждого модуля.
- `math.sqrt` (квадратный корень), `math.log` (логарифм), `math.isfinite` (проверить конечность числа), `np.linalg.norm` (модуль вектора), `plt.subplots` (создать график и его оси), `csv.writer` (запись таблицы) — имена библиотек. `deploy()` — метод программного интерфейса kRPC, означает «раскрыть парашют». Состояния самого парашюта, посадки и режим дополнительной проверки расшифрованы в [таблице игровых состояний](#sostoyaniya-ksp). Имена, определённые kRPC, сохраняются при обращении к игре.

### Пример: от входных данных к результату

1. `raschet_impulsov.py` передаёт выбранное тело и высоты в `raschet_perehoda`. Внутри складываются радиус планеты и высота, получаются `r1`, `r2`; `a` — большая полуось. Из стандартных физических выражений выводятся скорости и время. В классе результата `PerehodGomana` хранятся значения с единицами. Программа выводит значения скоростей, двух изменений скорости и времени перелёта.
2. `vyvedenie_zemlya.py`: `raschet_vyvedeniya` подготавливает состояние `[x, y, vx, vy, massa]`. `uskorenie` получает производные, `shag_rk4` выполняет один шаг Рунге–Кутты. Результаты записываются в таблицу и график при запуске команд расчёта; код не использует архивные игровые данные для земной модели.
3. `dannye_gelios.py`: `chitat_telemetriyu` возвращает архивные строки. `konechnoe_chislo` превращает текст в конечное число; `ryady_s_probelami` помогает показать отсутствие измерений, не подменяя их вымышленными числами. `analiz_ksp` анализирует архив и не запускает игру. `zapisat_telemetriyu()` в `Missiya` обозначает совсем другую операцию: записать отсчёт при работе контроллера в игре. Повторного игрового полёта не было.

### Старые и новые собственные имена

Старые публичные имена оставлены в конце соответствующих файлов как функции-обёртки или псевдонимы (второе имя того же класса или набора данных). Они поддерживают совместимость имен внутри новых модулей, но не восстанавливают старые пути импорта (например, `gelios.models`). При чтении основных функций пользуйтесь текущими названиями. Имена в комментариях и формулах, которые относятся к внешнему программному интерфейсу, полям данных и стандартным обозначениям, могут остаться английскими.

| Файл | Собственные основные имена до → после |
|---|---|
| [sravnenie_metodov.py](sravnenie_metodov/sravnenie_metodov.py) | `environment` → `sreda_vychisleniya`; `euler` → `shag_eylera`; `summary` → `svodka_vremeni`; `result` → `itog_rascheta`; `compare` → `sravnit_metody`; `other_timings` → `dopolnitelnye_zamery`; `full` → `polnye_zamery` |
| [dannye_gelios.py](gelios/dannye_gelios.py) | `finite_number` → `konechnoe_chislo`; `read_telemetry` → `chitat_telemetriyu`; `values_with_gaps` → `ryady_s_probelami`; `console_delta` → `delta_v_iz_konsoli`; `console_altitudes` → `vysoty_iz_konsoli`; `ascent_series` → `grafik_vyvedeniya` |
| [vyvedenie_zemlya.py](gelios/modeli/vyvedenie_zemlya.py) | `acceleration` → `uskorenie`; `rk4` → `shag_rk4`; `apoapsis` → `raschet_apotsentra`; `simulate` → `raschet_vyvedeniya` |
| [perehod_i_eksperiment.py](gelios/modeli/perehod_i_eksperiment.py) | `solve_kepler` → `reshit_uravnenie_keplera`; `theory_results` → `rezultaty_teorii`; `recorded_delta_v` → `delta_v_po_zapisi`; `ksp_analysis` → `analiz_ksp` |
| [model_vyvedeniya.py](gelios/modeli/model_vyvedeniya.py) | `Stage` → `Stupen`; `finite_positive` → `polozhitelnoe_chislo`; `load_config` → `chitat_nastroiki`; `pitch_angle` → `ugol_tangazha`; `derivatives` → `proizvodnye`; `rk4_step` → `shag_rk4`; `orbital_elements` → `parametry_orbity`; `run` → `raschet_po_nastroikam` |
| [model_orbity.py](gelios/modeli/model_orbity.py) | `Body` → `Planeta`; `Hohmann` → `PerehodGomana`; `hohmann` → `raschet_perehoda`; `deorbit_dv` → `raschet_shoda`; `describe` → `opisat_raschet`; `altitude_km` → `vysota_km`; `compare_telemetry` → `sravnit_telemetriyu` |
| [puti.py](gelios/puti.py) | `output_folder` → `papka_rezultatov` |
| [formula_tsiolkovskogo.py](skripty/formula_tsiolkovskogo.py) | `delta_v` → `raschet_delta_v` |
| [sravnenie_skorostei.py](skripty/sravnenie_skorostei.py) | `table_data` → `chitat_tablicu`; `plot_comparison` → `grafik_sravneniya` |
| [proverka_orbity.py](skripty/proverka_orbity.py) | `check` → `proverit_orbitu` |
| [polet_gelios.py](../05_eksperiment_ksp/avtopilot/polet_gelios.py) | `pitch` → `tangazh`; `crossing_time` → `vremya_peresecheniya`; `has_engine` → `est_dvigatel`; `engine_separator` → `nayti_razdelitel`; `check_shield` → `proverit_teplozashchitu`; `Mission` → `Missiya`; `select` → `vybrat_apparat`; `zapis` → `zapisat_telemetriyu`; `fuel` → `proverit_zapas`; `wait` → `ozhidat_sobytie`; `burn` → `vypolnit_razgon`; `check_orbit` → `proverit_orbitu`; `start_engine` → `zapustit_dvigatel`; `upper_stage` → `pereiti_na_verhnyuyu_stupen`; `ascent` → `vyvedenie`; `hohmann_transfer` → `perehod_gomana`; `deorbit` → `shod_s_orbity`; `retrograde` → `orientirovat_protiv_dvizheniya`; `separate` → `otdelit_stupen`; `parachutes` → `nayti_parashyuty`; `descend_until` → `ozhidat_snizheniya`; `entry` → `vhod_v_atmosferu`; `land` → `posadka`; `set_altitude` → `zadat_vysotu_raskrytiya` |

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
| `checked` | `s_proverkoi` | Режим с дополнительной проверкой и расширенной записью состояния (название параметра совместимости) |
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
