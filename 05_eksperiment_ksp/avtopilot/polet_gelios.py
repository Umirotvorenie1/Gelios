"""Полёт виртуального аппарата GELIOS_1. Расстояния в метрах, время в секундах."""
import csv
import math
import sys
import time
from pathlib import Path

import krpc

# Один расчёт орбит для автономной программы и для полёта.
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "04_programma"))
from gelios.modeli.model_orbity import Planeta, raschet_shoda, raschet_perehoda

LOW, HIGH, ENTRY = 200_000, 800_000, 30_000
TOLERANCE = 1_000
DT, TIMEOUT = 0.1, 1800
FULL_OPEN, CRITICAL = 1200, 500
MAX_SPEED, MAX_PRESSURE = 250, 5000
FIELDS = (
    "t_s stage altitude_m vertical_speed_ms surface_speed_ms dynamic_pressure_pa "
    "orbital_speed_ms mass_kg apoapsis_m periapsis_m eccentricity thrust_N "
    "available_thrust_N electric_charge surface_altitude_m parachute_states "
    "parachute_safe_states"
).split()


def tangazh(vysota):
    """Тангаж от горизонта. До 1 км летим вверх, с 45 км — горизонтально."""
    if vysota <= 1000:
        return 90
    if vysota >= 45_000:
        return 0
    dolya = (vysota - 1000) / 44_000
    return 90 - 90 * math.sqrt(dolya)


def vremya_peresecheniya(orbita, seichas, radius):
    """Ищем момент входа между текущим временем и перицентром."""
    levaya_granitsa = seichas
    pravaya_granitsa = seichas + orbita.time_to_periapsis
    if not all(map(math.isfinite, (levaya_granitsa, pravaya_granitsa, radius))) or pravaya_granitsa < levaya_granitsa or radius <= 0:
        raise RuntimeError("Неверное время или радиус для расчёта входа")

    def vyshe_granitsy(ut):
        rasstoyanie = orbita.radius_at(ut)
        if not math.isfinite(rasstoyanie) or rasstoyanie <= 0:
            raise RuntimeError("Нет расчётного расстояния до центра планеты")
        return rasstoyanie > radius

    if not vyshe_granitsy(levaya_granitsa):
        return levaya_granitsa
    if vyshe_granitsy(pravaya_granitsa):
        raise RuntimeError("Перицентр выше атмосферы")
    while pravaya_granitsa - levaya_granitsa > 0.2:
        seredina = (levaya_granitsa + pravaya_granitsa) / 2
        if vyshe_granitsy(seredina):
            levaya_granitsa = seredina
        else:
            pravaya_granitsa = seredina
    return pravaya_granitsa


def est_dvigatel(detal):
    """Обходим каждую деталь за разделителем не больше одного раза."""
    ochered = [detal]
    posescheny = set()
    while ochered:
        tekushchii = ochered.pop()
        if tekushchii in posescheny:
            continue
        posescheny.add(tekushchii)
        nazvanie_detali = tekushchii.title.lower()
        if "terrier" in nazvanie_detali or "lv-909" in nazvanie_detali:
            return True
        ochered.extend(tekushchii.children)
    return False


def nayti_razdelitel(apparat):
    kandidaty = []
    for detal in apparat.parts.all:
        razdelitel = detal.decoupler
        if razdelitel is None or razdelitel.decoupled:
            continue
        vetv = razdelitel.attached_part
        if vetv is not None and est_dvigatel(vetv):
            kandidaty.append(detal)
    po_imeni = [detal for detal in kandidaty if "td-12" in detal.title.lower()]
    if po_imeni:
        kandidaty = po_imeni
    if len(kandidaty) != 1:
        raise RuntimeError("Нужен один разделитель над баком верхнего двигателя")
    return kandidaty[0].decoupler


def proverit_teplozashchitu(apparat):
    imena = ("heat shield", "heatshield", "тепловой щит", "теплозащит")
    for detal in apparat.parts.all:
        if any(imya in detal.title.lower() for imya in imena):
            return
    raise RuntimeError("На аппарате не найден теплозащитный экран")


class Missiya:
    """Состояние виртуальной миссии. Поля ship/flight/pilot — объекты внешнего API kRPC.
    Имена внешних свойств (deployed, safe_state, state и т. п.) сохраняются.
    """
    def __init__(self, center, file, checked):
        # center, file и checked — прежние аргументы публичного конструктора.
        self.center = center
        self.file = file
        self.checked = checked
        self.writer = csv.writer(file)
        self.writer.writerow(FIELDS + ["situation"] if checked else FIELDS)
        self.vybrat_apparat(center.active_vessel)
        self.body = self.ship.orbit.body
        self.planet = Planeta(self.body.name, self.body.gravitational_parameter,
                           self.body.equatorial_radius)
        self.touchdown = (center.VesselSituation.landed, center.VesselSituation.splashed)

    def vybrat_apparat(self, apparat):
        if apparat is None:
            raise RuntimeError("Активный аппарат не найден")
        self.ship = apparat
        self.flight = apparat.flight(apparat.orbit.body.reference_frame)
        self.pilot = apparat.auto_pilot
        print("Аппарат:", apparat.name)

    def zapisat_telemetriyu(self, etap):
        apparat, dannye_poleta = self.ship, self.flight
        orbita = apparat.orbit
        parashyuty = list(apparat.parts.parachutes)
        try:
            zaryad = apparat.resources.amount("ElectricCharge")
        except Exception:
            zaryad = 0
        stroka = [
            round(apparat.met, 2), etap, round(dannye_poleta.mean_altitude, 1),
            round(dannye_poleta.vertical_speed, 2), round(dannye_poleta.speed, 2),
            round(dannye_poleta.dynamic_pressure, 1), round(orbita.speed, 2),
            round(apparat.mass, 2), round(orbita.apoapsis_altitude, 1),
            round(orbita.periapsis_altitude, 1), round(orbita.eccentricity, 5),
            round(apparat.thrust, 1), round(apparat.available_thrust, 1), round(zaryad, 2),
            round(dannye_poleta.surface_altitude, 1),
            ";".join(str(p.state) for p in parashyuty) or "not_found",
            ";".join(str(p.safe_state) for p in parashyuty) or "not_available",
        ]
        if self.checked:
            stroka.append(str(apparat.situation))
        self.writer.writerow(stroka)
        self.file.flush()

    def proverit_zapas(self, trebuetsya=0):
        znacheniya = []
        try:
            for etap in self.ship.stages:
                try:
                    znachenie = float(etap.delta_v)
                except Exception as oshibka:
                    print("Пропущена ступень:", oshibka)
                    continue
                if math.isfinite(znachenie) and znachenie > 0:
                    znacheniya.append(znachenie)
        except Exception as oshibka:
            print("Ошибка проверки запаса:", oshibka)
            znacheniya = []
        dostupno = sum(znacheniya)
        print(f"Масса {self.ship.mass:.1f} кг. Требуется {trebuetsya:.1f} м/с")
        print("Запас Δv, м/с:", round(dostupno, 1) if znacheniya else "нет данных")
        for imya in ("LiquidFuel", "Oxidizer", "ElectricCharge"):
            try:
                resursy = self.ship.resources
                print(imya, round(resursy.amount(imya), 2), "/", resursy.max(imya))
            except Exception as oshibka:
                print(imya, oshibka)
        if dostupno < trebuetsya:
            raise RuntimeError("Недостаточно подтверждённого запаса Δv")

    def ozhidat_sobytie(self, ostatok_vremeni):
        """Функция remaining при каждом вызове заново читает остаток времени."""
        predel_vremeni = None
        while True:
            sekundy = ostatok_vremeni()
            if not math.isfinite(sekundy):
                raise RuntimeError("Неверное время до события")
            if sekundy <= 5:
                return
            if predel_vremeni is None:
                predel_vremeni = time.monotonic() + sekundy + 120
            if time.monotonic() >= predel_vremeni:
                raise TimeoutError("Не дождались орбитального события")
            if sekundy > 20:
                tsel = self.center.ut + sekundy - 10
                try:
                    self.center.warp_to(tsel, max_rails_rate=100000, max_physics_rate=2)
                except Exception as oshibka:
                    print("Ускорение прервано:", oshibka)
            time.sleep(0.5)

    def vypolnit_razgon(self, imya, uslovie, po_dvizheniyu=True):
        """Условие означает, что двигатель ещё должен работать."""
        print(imya)
        apparat = self.ship
        apparat.control.throttle = 0
        self.pilot.reference_frame = apparat.orbital_reference_frame
        self.pilot.target_direction = (0, 1, 0) if po_dvizheniyu else (0, -1, 0)
        self.pilot.engaged = True
        # Ограничиваем ожидание, затем проверяем фактическую угловую ошибку.
        self.pilot.wait(timeout=30)
        ugol = self.pilot.error
        if not math.isfinite(ugol) or abs(ugol) > 3:
            raise RuntimeError(f"Нет ориентации перед включением, ошибка {ugol}°")
        if not uslovie():
            apparat.control.throttle = 0
            return
        nachalo = time.monotonic()
        pred_vremya = self.center.ut
        delta_v = 0
        apparat.control.throttle = 1
        try:
            time.sleep(1)
            if apparat.available_thrust < 1:
                raise RuntimeError("Нет доступной тяги")
            while uslovie():
                if time.monotonic() - nachalo > TIMEOUT or apparat.available_thrust < 1:
                    raise RuntimeError("Потеря тяги или превышено время манёвра")
                seichas = self.center.ut
                delta_v += apparat.thrust / apparat.mass * max(0, seichas - pred_vremya)
                pred_vremya = seichas
                self.zapisat_telemetriyu(imya)
                time.sleep(DT)
        finally:
            apparat.control.throttle = 0
        print(f"Оценка Δv по тяге {delta_v:.1f} м/с")

    def proverit_orbitu(self, tsel=None):
        orbita = self.ship.orbit
        if not 0 <= orbita.eccentricity < 1:
            raise RuntimeError("Траектория не замкнута")
        if tsel is not None:
            apo, peri = orbita.apoapsis_altitude, orbita.periapsis_altitude
            print(f"Апоцентр {apo:.1f} м, перицентр {peri:.1f} м, e = {orbita.eccentricity:.6f}")
            print(f"Отклонения от цели {tsel:.0f} м: {apo-tsel:+.1f} и {peri-tsel:+.1f} м")
            # Защита от недобора высоты. Круговость таким условием не проверяется.
            if not (math.isfinite(apo) and math.isfinite(peri) and apo >= peri):
                raise RuntimeError("Некорректные высоты орбиты")
            if peri < tsel - 2 * TOLERANCE:
                raise RuntimeError("Перицентр ниже допуска")

    def zapustit_dvigatel(self, predel_s):
        self.ship.control.activate_next_stage()
        time.sleep(1)
        self.vybrat_apparat(self.center.active_vessel)
        predel_vremeni = time.monotonic() + predel_s
        while self.ship.available_thrust <= 1:
            if time.monotonic() >= predel_vremeni:
                raise RuntimeError("Двигатель не запустился")
            time.sleep(0.2)

    def pereiti_na_verhnyuyu_stupen(self):
        self.ship.control.throttle = 0
        time.sleep(1)
        self.ship.control.activate_next_stage()
        time.sleep(1)
        self.vybrat_apparat(self.center.active_vessel)
        self.zapustit_dvigatel(10)
        self.ship.control.throttle = 0

    def vyvedenie(self):
        if self.ship.situation != self.center.VesselSituation.pre_launch:
            raise RuntimeError("Ракета должна находиться на старте")
        for parashyut in self.nayti_parashyuty():
            if parashyut.part.stage > 0 or parashyut.armed or parashyut.deployed:
                raise RuntimeError("Проверьте парашюты и ступень 0")
        self.proverit_zapas()
        self.ship.control.sas = False
        self.ship.control.rcs = False
        self.pilot.reference_frame = self.ship.surface_reference_frame
        self.pilot.target_pitch_and_heading(90, 90)
        self.pilot.engaged = True
        self.ship.control.throttle = 1
        self.zapustit_dvigatel(15)
        verhnyaya_stupen = False
        nachalo = time.monotonic()
        while True:
            vysota = self.flight.mean_altitude
            apo = self.ship.orbit.apoapsis_altitude
            self.pilot.target_pitch_and_heading(tangazh(vysota), 90)
            if apo >= LOW:
                break
            if not verhnyaya_stupen and self.ship.available_thrust < 1:
                self.pereiti_na_verhnyuyu_stupen()
                verhnyaya_stupen = True
                self.ship.control.throttle = 1
            if vysota < 0 or time.monotonic() - nachalo > TIMEOUT:
                raise RuntimeError("Аварийное снижение или превышено время выведения")
            self.zapisat_telemetriyu("Выведение")
            time.sleep(DT)
        self.ship.control.throttle = 0
        if not verhnyaya_stupen:
            self.pereiti_na_verhnyuyu_stupen()
        self.ozhidat_sobytie(lambda: self.ship.orbit.time_to_apoapsis)
        self.proverit_orbitu()
        self.vypolnit_razgon("Циркуляризация 200 км",
                  lambda: self.ship.orbit.periapsis_altitude < LOW - TOLERANCE)
        self.proverit_orbitu(LOW)

    def perehod_gomana(self):
        self.proverit_orbitu()
        plan = raschet_perehoda(self.planet, LOW, HIGH)
        shod = raschet_shoda(self.planet, plan.r2_m, ENTRY)
        summa = plan.dv1_m_s + plan.dv2_m_s
        print(f"Переход {plan.dv1_m_s:.2f} + {plan.dv2_m_s:.2f} = {summa:.2f} м/с")
        print(f"Перелёт {plan.transfer_time_s / 60:.2f} мин, сход {shod:.2f} м/с")
        self.proverit_zapas(summa + shod + 30)
        self.ozhidat_sobytie(lambda: self.ship.orbit.time_to_periapsis)
        self.vypolnit_razgon("Первый импульс Гомана",
                  lambda: self.ship.orbit.apoapsis_altitude < HIGH - TOLERANCE)
        self.ozhidat_sobytie(lambda: self.ship.orbit.time_to_apoapsis)
        self.vypolnit_razgon("Второй импульс Гомана",
                  lambda: self.ship.orbit.periapsis_altitude < HIGH - TOLERANCE)
        self.proverit_orbitu(HIGH)

    def shod_s_orbity(self):
        self.proverit_orbitu()
        tormozhenie = raschet_shoda(self.planet, self.ship.orbit.apoapsis, ENTRY)
        self.proverit_zapas(tormozhenie + 20)
        self.ozhidat_sobytie(lambda: self.ship.orbit.time_to_apoapsis)
        self.vypolnit_razgon("Торможение для возвращения",
                  lambda: self.ship.orbit.periapsis_altitude > ENTRY, po_dvizheniyu=False)
        if self.ship.orbit.periapsis_altitude > ENTRY + 2000:
            raise RuntimeError("Не удалось снизить перицентр")

    def orientirovat_protiv_dvizheniya(self, predel_s=30):
        self.ship.control.throttle = 0
        self.pilot.reference_frame = self.ship.surface_velocity_reference_frame
        self.pilot.target_direction = (0, -1, 0)
        self.pilot.engaged = True
        try:
            self.pilot.wait(timeout=predel_s)
        except Exception as oshibka:
            print("Стабилизация продолжается:", oshibka)

    def otdelit_stupen(self):
        self.ship.control.throttle = 0
        razdelitel = nayti_razdelitel(self.ship)
        proverit_teplozashchitu(self.ship)
        otdelennyi = razdelitel.decouple()
        time.sleep(2)
        for kandidat in (self.center.active_vessel, self.ship, otdelennyi):
            try:
                if kandidat is None or not list(kandidat.parts.parachutes):
                    continue
            except Exception:
                continue
            proverit_teplozashchitu(kandidat)
            self.vybrat_apparat(kandidat)
            self.orientirovat_protiv_dvizheniya()
            print("Ступень отделена. Масса капсулы, кг:", self.ship.mass)
            return
        raise RuntimeError("Не найдена капсула с парашютом")

    def nayti_parashyuty(self):
        parashyuty = list(self.ship.parts.parachutes)
        if not parashyuty:
            raise RuntimeError("Отсутствуют парашюты")
        return parashyuty

    def ozhidat_snizheniya(self, uslovie_ozhidaniya, etap, predel, interval):
        while uslovie_ozhidaniya():
            seichas = time.monotonic()
            if seichas - self.entry_start > predel or self.ship.situation in self.touchdown:
                raise RuntimeError("Прерван этап " + etap)
            if seichas - self.last_log >= interval:
                print(etap, "высота, м:", self.flight.surface_altitude, "м/с:", self.flight.speed)
                self.zapisat_telemetriyu(etap)
                self.last_log = seichas
            time.sleep(0.25)

    def vhod_v_atmosferu(self):
        for parashyut in self.nayti_parashyuty():
            if parashyut.deployed:
                raise RuntimeError("Парашют раскрылся до спуска")
            zadat_vysotu_raskrytiya(parashyut)
            if not parashyut.armed:
                parashyut.arm()
        granitsa = self.body.atmosphere_depth
        if not math.isfinite(granitsa) or granitsa <= 0:
            raise RuntimeError("Не определена граница атмосферы")
        if self.flight.mean_altitude > granitsa:
            radius = self.planet.radius_m + granitsa
            peresechenie = vremya_peresecheniya(self.ship.orbit, self.center.ut, radius)
            self.ozhidat_sobytie(lambda: peresechenie - 90 - self.center.ut)
        self.orientirovat_protiv_dvizheniya()
        self.entry_start = time.monotonic()
        self.last_log = self.entry_start - 5

        def vne_atmosfery():
            vysota = self.flight.mean_altitude
            davlenie = self.flight.static_pressure
            vertikalnaya_skorost = self.flight.vertical_speed
            if not all(map(math.isfinite, (vysota, davlenie, vertikalnaya_skorost))):
                raise RuntimeError("Нет надежных показаний для отделения ступени")
            return not (vertikalnaya_skorost < 0 and (vysota <= granitsa or davlenie >= 0.01))

        self.ozhidat_snizheniya(vne_atmosfery, "Ожидание входа", 600, 5)
        print("Вход в атмосферу, м:", self.flight.mean_altitude, "Па:", self.flight.static_pressure)
        if self.checked:
            self.zapisat_telemetriyu("Перед отделением верхней ступени")
        self.otdelit_stupen()
        if self.checked:
            self.zapisat_telemetriyu("После отделения верхней ступени")
        self.ozhidat_snizheniya(lambda: self.flight.surface_altitude > 45_000,
                           "После сброса Terrier", 900, 5)
        self.orientirovat_protiv_dvizheniya(60)
        self.proverit_zapas()
        self.ozhidat_snizheniya(lambda: self.flight.surface_altitude > FULL_OPEN,
                           "Пассивный вход", TIMEOUT, 2)

    def posadka(self):
        self.ship.control.throttle = 0
        parashyuty = self.nayti_parashyuty()
        for parashyut in parashyuty:
            zadat_vysotu_raskrytiya(parashyut)
        popitki = [0] * len(parashyuty)
        vremya_povtora = [0.0] * len(parashyuty)
        predel_vremeni = time.monotonic() + TIMEOUT
        srezan = self.center.ParachuteState.cut
        otklyuchen = False
        while self.ship.situation not in self.touchdown:
            seichas = time.monotonic()
            tekushchii = self.nayti_parashyuty()
            if len(tekushchii) != len(parashyuty):
                parashyuty = tekushchii
                popitki = [0] * len(parashyuty)
                vremya_povtora = [0.0] * len(parashyuty)
            if not otklyuchen and any(p.deployed for p in parashyuty):
                self.pilot.engaged = False
                otklyuchen = True
            vysota = self.flight.surface_altitude
            for i, parashyut in enumerate(parashyuty):
                if parashyut.deployed or parashyut.state == srezan:
                    continue
                if (vysota <= FULL_OPEN and parashyut.safe_state == self.center.ParachuteSafeState.safe
                        and self.flight.speed <= MAX_SPEED and self.flight.dynamic_pressure <= MAX_PRESSURE
                        and popitki[i] < 2 and seichas >= vremya_povtora[i]):
                    popitki[i] += 1
                    vremya_povtora[i] = seichas + 3
                    try:
                        # deploy() — внешний метод kRPC: раскрыть парашют. Его имя сохраняем.
                        parashyut.deploy()
                    except Exception as oshibka:
                        print("Ошибка раскрытия:", oshibka)
            if vysota < CRITICAL and any(not p.deployed and p.state != srezan for p in parashyuty):
                raise RuntimeError("Ниже 500 м есть нераскрытый парашют")
            if all(p.state == srezan for p in parashyuty) or seichas > predel_vremeni:
                raise RuntimeError("Все купола отрезаны или истекло время посадки")
            self.zapisat_telemetriyu("Посадка")
            print("Снижение, м:", vysota, "скорость, м/с:", self.flight.speed)
            time.sleep(0.5)
        self.ship.control.throttle = 0
        self.pilot.engaged = False
        if self.checked:
            self.zapisat_telemetriyu("Касание поверхности")
        print("Посадка подтверждена:", self.ship.situation)


    # Старые имена методов сохранены для совместимости; сам контроллер вызывает русские имена.
    def select(self, ship):
        """Совместимое старое имя; используйте vybrat_apparat."""
        return self.vybrat_apparat(ship)

    def zapis(self, stage):
        """Совместимое старое имя; используйте zapisat_telemetriyu."""
        return self.zapisat_telemetriyu(stage)

    def fuel(self, required=0):
        """Совместимое старое имя; используйте proverit_zapas."""
        return self.proverit_zapas(required)

    def wait(self, remaining):
        """Совместимое старое имя; используйте ozhidat_sobytie."""
        return self.ozhidat_sobytie(remaining)

    def burn(self, name, condition, prograde=True):
        """Совместимое старое имя; используйте vypolnit_razgon."""
        return self.vypolnit_razgon(name, condition, prograde)

    def check_orbit(self, target=None):
        """Совместимое старое имя; используйте proverit_orbitu."""
        return self.proverit_orbitu(target)

    def start_engine(self, timeout):
        """Совместимое старое имя; используйте zapustit_dvigatel."""
        return self.zapustit_dvigatel(timeout)

    def upper_stage(self):
        """Совместимое старое имя; используйте pereiti_na_verhnyuyu_stupen."""
        return self.pereiti_na_verhnyuyu_stupen()

    def ascent(self):
        """Совместимое старое имя; используйте vyvedenie."""
        return self.vyvedenie()

    def hohmann_transfer(self):
        """Совместимое старое имя; используйте perehod_gomana."""
        return self.perehod_gomana()

    def deorbit(self):
        """Совместимое старое имя; используйте shod_s_orbity."""
        return self.shod_s_orbity()

    def retrograde(self, timeout=30):
        """Совместимое старое имя; используйте orientirovat_protiv_dvizheniya."""
        return self.orientirovat_protiv_dvizheniya(timeout)

    def separate(self):
        """Совместимое старое имя; используйте otdelit_stupen."""
        return self.otdelit_stupen()

    def parachutes(self):
        """Совместимое старое имя; используйте nayti_parashyuty."""
        return self.nayti_parashyuty()

    def descend_until(self, waiting, stage, limit, interval):
        """Совместимое старое имя; используйте ozhidat_snizheniya."""
        return self.ozhidat_snizheniya(waiting, stage, limit, interval)

    def entry(self):
        """Совместимое старое имя; используйте vhod_v_atmosferu."""
        return self.vhod_v_atmosferu()

    def land(self):
        """Совместимое старое имя; используйте posadka."""
        return self.posadka()



def zadat_vysotu_raskrytiya(parashyut):
    try:
        parashyut.deploy_altitude = FULL_OPEN
    except Exception as oshibka:
        print("Не удалось задать высоту раскрытия:", oshibka)


def main(checked=False):
    soedinenie = krpc.connect(name="Gelios")
    imya_faila = time.strftime("telemetria_%Y%m%d_%H%M%S.csv")
    try:
        with open(imya_faila, "x", newline="", encoding="utf-8") as fail:
            missiya = Missiya(soedinenie.space_center, fail, checked)
            try:
                missiya.vyvedenie()
                missiya.perehod_gomana()
                missiya.shod_s_orbity()
                missiya.vhod_v_atmosferu()
                missiya.posadka()
            except KeyboardInterrupt:
                print("Полёт остановлен пользователем")
                raise SystemExit(130)
            except Exception as oshibka:
                print("Ошибка:", oshibka)
                raise
            finally:
                try:
                    missiya.ship.control.throttle = 0
                except Exception as oshibka:
                    print("Проверьте тягу вручную:", oshibka)
                print("Журнал:", imya_faila)
    finally:
        soedinenie.close()




# Совместимость с предыдущими версиями и ссылками. Новый код использует русские имена.
Mission = Missiya

def pitch(height):
    """Совместимое старое имя; используйте tangazh."""
    return tangazh(height)

def crossing_time(orbit, now, radius):
    """Совместимое старое имя; используйте vremya_peresecheniya."""
    return vremya_peresecheniya(orbit, now, radius)

def has_engine(part):
    """Совместимое старое имя; используйте est_dvigatel."""
    return est_dvigatel(part)

def engine_separator(vessel):
    """Совместимое старое имя; используйте nayti_razdelitel."""
    return nayti_razdelitel(vessel)

def check_shield(vessel):
    """Совместимое старое имя; используйте proverit_teplozashchitu."""
    return proverit_teplozashchitu(vessel)

def set_altitude(chute):
    """Совместимое старое имя; используйте zadat_vysotu_raskrytiya."""
    return zadat_vysotu_raskrytiya(chute)

if __name__ == "__main__":
    main()
