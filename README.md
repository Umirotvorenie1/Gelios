# Введение в авиационную и ракетно-космическую технику

### Команда «Гелиос» · МАИ · М8О-114БВ-26
### Миссия «Орбитальный манёвр „Гелиос“»

Руководитель проекта — Тимохин Максим Юрьевич, доцент, кандидат физико-математических наук.

[Презентация PowerPoint, 17 слайдов](Gelios.pptx) · [Слайды PDF](Gelios.pdf) · [Доклад по 17 слайдам, 6 мин 22 с](Reports/Talk.docx) · [Доклад PDF](Reports/Talk.pdf) · [Общий технический отчёт](Reports/Report.pdf) · [Видео и сценарий](VIDEO/README.md)

## Индивидуальные отчёты

| Участник | Word | PDF |
|---|---|---|
| Максименко Серафим Юрьевич | [Serafim_Report.docx](Reports/Serafim_Report.docx) | [Открыть](Reports/Serafim_Report.pdf) |
| Байтимиров Донат Салаватович | [Donat_Report.docx](Reports/Donat_Report.docx) | [Открыть](Reports/Donat_Report.pdf) |

Остальные версии отчётов в Reports относятся к предыдущей редакции.

## Описание миссии

Вывести аппарат на опорную орбиту 200 км, двумя разгонами перейти на орбиту 800 км и вернуть капсулу. Для Земли и Кербина маршрут рассчитан отдельно. Полёт в Kerbal Space Program сравнивается с прогнозом для Кербина.

[Общий отчёт в Word](Reports/Report.docx) · [Физическая модель Земли](Reports/Физическая_модель_Земля.pdf) · [Расчёт и полёт](Reports/Results/earth_ksp_comparison.csv) · [Телеметрия 213607](Reports/Results/telemetria_213607.csv) · [Консоль 213607](Reports/Results/Консоль_213607.txt)

## Программы и данные

| Программа | Что получает | Что выдаёт |
|---|---|---|
| [GELIOS_Impulse.py](GELIOS_Impulse.py) | Параметры планеты и высоты орбит | Скорости, два импульса, время перелёта и торможение для схода |
| [GELIOS_Model_Comp.py](GELIOS_Model_Comp.py) | [Модель Земли](Reports/Model/earth_ascent.py), [расчёт орбит](Reports/Model/gelios_orbit_model.py), журнал полёта | [Таблицы](Reports/Results) и [графики](Reports/Results/figures) |
| [GELIOS_trajectory.py](GELIOS_trajectory.py) | Те же модели и данные | Повторный расчёт выведения и переходного эллипса |
| [GELIOS_height.py](GELIOS_height.py) и [GELIOS_speed.py](GELIOS_speed.py) | Начальный участок полёта из CSV | [Высота](Reports/Results/figures/ksp_ascent_height.png) и [скорость](Reports/Results/figures/ksp_ascent_speed.png) |
| [GELIOS_speed_comparison.py](GELIOS_speed_comparison.py) | [Оценки по экрану и расчёт Кербина](Reports/Results/Сравнение_расчёта_с_KSP.csv) | [Разности скоростей](Reports/Results/figures/comparison_ksp.png) |
| [GELIOS_Cialkovskiy.py](GELIOS_Cialkovskiy.py) | Начальная и конечная массы, удельный импульс | Идеальное изменение скорости по формуле Циолковского |

### Повторение расчётов

Проверенная среда — Windows и Python 3.13.7. Команды запускаются из папки с этим README. Для расчётов и построения графиков игра не требуется.

```powershell
python -m pip install -r requirements.txt
python GELIOS_Impulse.py --body both
python GELIOS_Model_Comp.py
python GELIOS_height.py
python GELIOS_speed.py
python GELIOS_speed_comparison.py
python test_gelios.py -v
```

## VIDEO

[Видео v0.9, 06:31](https://github.com/Umirotvorenie1/Gelios/releases/tag/v0.9) · [Сценарий Word](VIDEO/Script.docx) · [Сценарий PDF](VIDEO/Script.pdf)

В рабочем монтаже осталось заменить четыре заставки живыми записями. Время дано от начала ролика.

| Интервал | В кадре | Тема |
|---|---|---|
| 00:05–00:17 | Серафим и Донат | Знакомство с командой |
| 00:26–00:42 | Серафим | Два разгона и параметры планеты |
| 02:20–02:34 | Донат | На что смотреть в записи KSP |
| 06:03–06:21 | Донат и Серафим | Итог полёта |

## KSP

[Аппарат GELIOS_1.craft](KSP/GELIOS_1.craft) · [Подготовка игры](KSP/README.md) · [Автопилот](KSP/gelios_flight.py) · [Расширенная запись](KSP/gelios_flight_checked.py)

Исходный полёт выполнен в KSP 1.12.3.3173. Нужны сервер и клиент kRPC 0.8.0. Файл аппарата помещают в `saves/<сохранение>/Ships/VAB/`. Перед запуском `python KSP/gelios_flight.py` откройте аппарат на стартовой площадке и включите сервер kRPC. Сокращённый автопилот подготовлен после полёта 213607. В игре изменения не проверялись.

