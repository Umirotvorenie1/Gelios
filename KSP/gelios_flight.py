"""Полёт GELIOS_1. Все расстояния в метрах, время в секундах."""
import csv
import math
import sys
import time
from pathlib import Path

import krpc

# Один расчёт орбит для автономной программы и для полёта.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from Reports.Model.gelios_orbit_model import Body, deorbit_dv, hohmann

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


def pitch(height):
    """Тангаж от горизонта. До 1 км летим вверх, с 45 км — горизонтально."""
    if height <= 1000:
        return 90
    if height >= 45_000:
        return 0
    fraction = (height - 1000) / 44_000
    return 90 - 90 * math.sqrt(fraction)


def crossing_time(orbit, now, radius):
    """Ищем момент входа между текущим временем и перицентром."""
    left = now
    right = now + orbit.time_to_periapsis
    if orbit.radius_at(left) <= radius:
        return left
    if orbit.radius_at(right) > radius:
        raise RuntimeError("Перицентр выше атмосферы")
    while right - left > 0.2:
        middle = (left + right) / 2
        if orbit.radius_at(middle) > radius:
            left = middle
        else:
            right = middle
    return right


def has_engine(part):
    """Обходим каждую деталь за разделителем не больше одного раза."""
    pending = [part]
    visited = set()
    while pending:
        current = pending.pop()
        if current in visited:
            continue
        visited.add(current)
        title = current.title.lower()
        if "terrier" in title or "lv-909" in title:
            return True
        pending.extend(current.children)
    return False


def engine_separator(vessel):
    candidates = []
    for part in vessel.parts.all:
        separator = part.decoupler
        if separator is None or separator.decoupled:
            continue
        branch = separator.attached_part
        if branch is not None and has_engine(branch):
            candidates.append(part)
    named = [part for part in candidates if "td-12" in part.title.lower()]
    if named:
        candidates = named
    if len(candidates) != 1:
        raise RuntimeError("Нужен один разделитель над баком верхнего двигателя")
    return candidates[0].decoupler


def check_shield(vessel):
    names = ("heat shield", "heatshield", "тепловой щит", "теплозащит")
    for part in vessel.parts.all:
        if any(name in part.title.lower() for name in names):
            return
    raise RuntimeError("На аппарате не найден теплозащитный экран")


class Mission:
    def __init__(self, center, file, checked):
        self.center = center
        self.file = file
        self.checked = checked
        self.writer = csv.writer(file)
        self.writer.writerow(FIELDS + ["situation"] if checked else FIELDS)
        self.select(center.active_vessel)
        self.body = self.ship.orbit.body
        self.planet = Body(self.body.name, self.body.gravitational_parameter,
                           self.body.equatorial_radius)
        self.touchdown = (center.VesselSituation.landed, center.VesselSituation.splashed)

    def select(self, ship):
        if ship is None:
            raise RuntimeError("Активный аппарат не найден")
        self.ship = ship
        self.flight = ship.flight(ship.orbit.body.reference_frame)
        self.pilot = ship.auto_pilot
        print("Аппарат:", ship.name)

    def zapis(self, stage):
        ship, flight = self.ship, self.flight
        orbit = ship.orbit
        chutes = list(ship.parts.parachutes)
        try:
            charge = ship.resources.amount("ElectricCharge")
        except Exception:
            charge = 0
        row = [
            round(ship.met, 2), stage, round(flight.mean_altitude, 1),
            round(flight.vertical_speed, 2), round(flight.speed, 2),
            round(flight.dynamic_pressure, 1), round(orbit.speed, 2),
            round(ship.mass, 2), round(orbit.apoapsis_altitude, 1),
            round(orbit.periapsis_altitude, 1), round(orbit.eccentricity, 5),
            round(ship.thrust, 1), round(ship.available_thrust, 1), round(charge, 2),
            round(flight.surface_altitude, 1),
            ";".join(str(p.state) for p in chutes) or "not_found",
            ";".join(str(p.safe_state) for p in chutes) or "not_available",
        ]
        if self.checked:
            row.append(str(ship.situation))
        self.writer.writerow(row)
        self.file.flush()

    def fuel(self, required=0):
        values = []
        try:
            for stage in self.ship.stages:
                try:
                    value = float(stage.delta_v)
                except Exception as error:
                    print("Пропущена ступень:", error)
                    continue
                if math.isfinite(value) and value > 0:
                    values.append(value)
        except Exception as error:
            print("Ошибка проверки запаса:", error)
            values = []
        available = sum(values)
        print(f"Масса {self.ship.mass:.1f} кг. Требуется {required:.1f} м/с")
        print("Запас Δv, м/с:", round(available, 1) if values else "нет данных")
        for name in ("LiquidFuel", "Oxidizer", "ElectricCharge"):
            try:
                resources = self.ship.resources
                print(name, round(resources.amount(name), 2), "/", resources.max(name))
            except Exception as error:
                print(name, error)
        if available < required:
            raise RuntimeError("Недостаточно подтверждённого запаса Δv")

    def wait(self, remaining):
        """Функция remaining при каждом вызове заново читает остаток времени."""
        seconds = remaining()
        while seconds > 5:
            if seconds > 20:
                target = self.center.ut + seconds - 10
                try:
                    self.center.warp_to(target, max_rails_rate=100000, max_physics_rate=2)
                except Exception as error:
                    print("Ускорение прервано:", error)
            if remaining() > 5:
                time.sleep(0.5)
            seconds = remaining()

    def burn(self, name, condition, prograde=True):
        """Условие означает, что двигатель ещё должен работать."""
        print(name)
        ship = self.ship
        ship.control.throttle = 0
        self.pilot.reference_frame = ship.orbital_reference_frame
        self.pilot.target_direction = (0, 1, 0) if prograde else (0, -1, 0)
        self.pilot.engaged = True
        # Ограничиваем ожидание, затем проверяем фактическую угловую ошибку.
        self.pilot.wait(timeout=30)
        angle = self.pilot.error
        if not math.isfinite(angle) or abs(angle) > 3:
            raise RuntimeError(f"Нет ориентации перед включением, ошибка {angle}°")
        if not condition():
            ship.control.throttle = 0
            return
        start = time.monotonic()
        previous = self.center.ut
        delta_v = 0
        ship.control.throttle = 1
        try:
            time.sleep(1)
            if ship.available_thrust < 1:
                raise RuntimeError("Нет доступной тяги")
            while condition():
                if time.monotonic() - start > TIMEOUT or ship.available_thrust < 1:
                    raise RuntimeError("Потеря тяги или превышено время манёвра")
                now = self.center.ut
                delta_v += ship.thrust / ship.mass * max(0, now - previous)
                previous = now
                self.zapis(name)
                time.sleep(DT)
        finally:
            ship.control.throttle = 0
        print(f"Оценка Δv по тяге {delta_v:.1f} м/с")

    def check_orbit(self, target=None):
        orbit = self.ship.orbit
        if orbit.eccentricity >= 1:
            raise RuntimeError("Траектория не замкнута")
        if target is not None:
            apo, peri = orbit.apoapsis_altitude, orbit.periapsis_altitude
            print(f"Апоцентр {apo:.1f} м, перицентр {peri:.1f} м, e = {orbit.eccentricity:.6f}")
            print(f"Отклонения от цели {target:.0f} м: {apo-target:+.1f} и {peri-target:+.1f} м")
            # Защита от недобора высоты. Круговость таким условием не проверяется.
            if orbit.periapsis_altitude < target - 2 * TOLERANCE:
                raise RuntimeError("Перицентр ниже допуска")

    def start_engine(self, timeout):
        self.ship.control.activate_next_stage()
        time.sleep(1)
        self.select(self.center.active_vessel)
        deadline = time.monotonic() + timeout
        while self.ship.available_thrust <= 1:
            if time.monotonic() >= deadline:
                raise RuntimeError("Двигатель не запустился")
            time.sleep(0.2)

    def upper_stage(self):
        self.ship.control.throttle = 0
        time.sleep(1)
        self.ship.control.activate_next_stage()
        time.sleep(1)
        self.select(self.center.active_vessel)
        self.start_engine(10)
        self.ship.control.throttle = 0

    def ascent(self):
        if self.ship.situation != self.center.VesselSituation.pre_launch:
            raise RuntimeError("Ракета должна находиться на старте")
        for chute in self.parachutes():
            if chute.part.stage > 0 or chute.armed or chute.deployed:
                raise RuntimeError("Проверьте парашюты и ступень 0")
        self.fuel()
        self.ship.control.sas = False
        self.ship.control.rcs = False
        self.pilot.reference_frame = self.ship.surface_reference_frame
        self.pilot.target_pitch_and_heading(90, 90)
        self.pilot.engaged = True
        self.ship.control.throttle = 1
        self.start_engine(15)
        upper = False
        start = time.monotonic()
        while True:
            height = self.flight.mean_altitude
            apo = self.ship.orbit.apoapsis_altitude
            self.pilot.target_pitch_and_heading(pitch(height), 90)
            if apo >= LOW:
                break
            if not upper and self.ship.available_thrust < 1:
                self.upper_stage()
                upper = True
                self.ship.control.throttle = 1
            if height < 0 or time.monotonic() - start > TIMEOUT:
                raise RuntimeError("Аварийное снижение или превышено время выведения")
            self.zapis("Выведение")
            time.sleep(DT)
        self.ship.control.throttle = 0
        if not upper:
            self.upper_stage()
        self.wait(lambda: self.ship.orbit.time_to_apoapsis)
        self.check_orbit()
        self.burn("Циркуляризация 200 км",
                  lambda: self.ship.orbit.periapsis_altitude < LOW - TOLERANCE)
        self.check_orbit(LOW)

    def hohmann_transfer(self):
        self.check_orbit()
        plan = hohmann(self.planet, LOW, HIGH)
        back = deorbit_dv(self.planet, plan.r2_m, ENTRY)
        total = plan.dv1_m_s + plan.dv2_m_s
        print(f"Переход {plan.dv1_m_s:.2f} + {plan.dv2_m_s:.2f} = {total:.2f} м/с")
        print(f"Перелёт {plan.transfer_time_s / 60:.2f} мин, сход {back:.2f} м/с")
        self.fuel(total + back + 30)
        self.wait(lambda: self.ship.orbit.time_to_periapsis)
        self.burn("Первый импульс Гомана",
                  lambda: self.ship.orbit.apoapsis_altitude < HIGH - TOLERANCE)
        self.wait(lambda: self.ship.orbit.time_to_apoapsis)
        self.burn("Второй импульс Гомана",
                  lambda: self.ship.orbit.periapsis_altitude < HIGH - TOLERANCE)
        self.check_orbit(HIGH)

    def deorbit(self):
        self.check_orbit()
        braking = deorbit_dv(self.planet, self.ship.orbit.apoapsis, ENTRY)
        self.fuel(braking + 20)
        self.wait(lambda: self.ship.orbit.time_to_apoapsis)
        self.burn("Торможение для возвращения",
                  lambda: self.ship.orbit.periapsis_altitude > ENTRY, prograde=False)
        if self.ship.orbit.periapsis_altitude > ENTRY + 2000:
            raise RuntimeError("Не удалось снизить перицентр")

    def retrograde(self, timeout=30):
        self.ship.control.throttle = 0
        self.pilot.reference_frame = self.ship.surface_velocity_reference_frame
        self.pilot.target_direction = (0, -1, 0)
        self.pilot.engaged = True
        try:
            self.pilot.wait(timeout=timeout)
        except Exception as error:
            print("Стабилизация продолжается:", error)

    def separate(self):
        self.ship.control.throttle = 0
        separator = engine_separator(self.ship)
        check_shield(self.ship)
        separated = separator.decouple()
        time.sleep(2)
        for candidate in (self.center.active_vessel, self.ship, separated):
            try:
                if candidate is None or not list(candidate.parts.parachutes):
                    continue
            except Exception:
                continue
            check_shield(candidate)
            self.select(candidate)
            self.retrograde()
            print("Ступень отделена. Масса капсулы, кг:", self.ship.mass)
            return
        raise RuntimeError("Не найдена капсула с парашютом")

    def parachutes(self):
        chutes = list(self.ship.parts.parachutes)
        if not chutes:
            raise RuntimeError("Отсутствуют парашюты")
        return chutes

    def descend_until(self, waiting, stage, limit, interval):
        while waiting():
            now = time.monotonic()
            if now - self.entry_start > limit or self.ship.situation in self.touchdown:
                raise RuntimeError("Прерван этап " + stage)
            if now - self.last_log >= interval:
                print(stage, "высота, м:", self.flight.surface_altitude, "м/с:", self.flight.speed)
                self.zapis(stage)
                self.last_log = now
            time.sleep(0.25)

    def entry(self):
        for chute in self.parachutes():
            if chute.deployed:
                raise RuntimeError("Парашют раскрылся до спуска")
            set_altitude(chute)
            if not chute.armed:
                chute.arm()
        boundary = self.body.atmosphere_depth
        if boundary <= 0:
            raise RuntimeError("Не определена граница атмосферы")
        if self.checked:
            if self.flight.mean_altitude > boundary:
                radius = self.planet.radius_m + boundary
                crossing = crossing_time(self.ship.orbit, self.center.ut, radius)
                self.wait(lambda: crossing - 90 - self.center.ut)
        elif self.ship.orbit.time_to_periapsis > 130:
            self.wait(lambda: self.ship.orbit.time_to_periapsis - 120)
        self.retrograde()
        self.entry_start = time.monotonic()
        self.last_log = self.entry_start - 5

        def outside():
            return self.flight.mean_altitude > boundary and self.flight.static_pressure < 0.01

        self.descend_until(outside, "Ожидание входа", 600, 5)
        print("Вход в атмосферу, м:", self.flight.mean_altitude, "Па:", self.flight.static_pressure)
        if self.checked:
            self.zapis("Перед отделением верхней ступени")
        self.separate()
        if self.checked:
            self.zapis("После отделения верхней ступени")
        self.descend_until(lambda: self.flight.surface_altitude > 45_000,
                           "После сброса Terrier", 900, 5)
        self.retrograde(60)
        self.fuel()
        self.descend_until(lambda: self.flight.surface_altitude > FULL_OPEN,
                           "Пассивный вход", TIMEOUT, 2)

    def land(self):
        self.ship.control.throttle = 0
        chutes = self.parachutes()
        for chute in chutes:
            set_altitude(chute)
        attempts = [0] * len(chutes)
        retry_at = [0.0] * len(chutes)
        deadline = time.monotonic() + TIMEOUT
        cut = self.center.ParachuteState.cut
        released = False
        while self.ship.situation not in self.touchdown:
            now = time.monotonic()
            current = self.parachutes()
            if len(current) != len(chutes):
                chutes = current
                attempts = [0] * len(chutes)
                retry_at = [0.0] * len(chutes)
            if not released and any(p.deployed for p in chutes):
                self.pilot.engaged = False
                released = True
            height = self.flight.surface_altitude
            for i, chute in enumerate(chutes):
                if chute.deployed or chute.state == cut:
                    continue
                if (height <= FULL_OPEN and chute.safe_state == self.center.ParachuteSafeState.safe
                        and self.flight.speed <= MAX_SPEED and self.flight.dynamic_pressure <= MAX_PRESSURE
                        and attempts[i] < 2 and now >= retry_at[i]):
                    attempts[i] += 1
                    retry_at[i] = now + 3
                    try:
                        chute.deploy()
                    except Exception as error:
                        print("Ошибка раскрытия:", error)
            if height < CRITICAL and any(not p.deployed and p.state != cut for p in chutes):
                raise RuntimeError("Ниже 500 м есть нераскрытый парашют")
            if all(p.state == cut for p in chutes) or now > deadline:
                raise RuntimeError("Все купола отрезаны или истекло время посадки")
            self.zapis("Посадка")
            print("Снижение, м:", height, "скорость, м/с:", self.flight.speed)
            time.sleep(0.5)
        self.ship.control.throttle = 0
        self.pilot.engaged = False
        if self.checked:
            self.zapis("Касание поверхности")
        print("Посадка подтверждена:", self.ship.situation)


def set_altitude(chute):
    try:
        chute.deploy_altitude = FULL_OPEN
    except Exception as error:
        print("Не удалось задать высоту раскрытия:", error)


def main(checked=False):
    connection = krpc.connect(name="Gelios")
    filename = time.strftime("telemetria_%Y%m%d_%H%M%S.csv")
    try:
        with open(filename, "x", newline="", encoding="utf-8") as file:
            mission = Mission(connection.space_center, file, checked)
            try:
                mission.ascent()
                mission.hohmann_transfer()
                mission.deorbit()
                mission.entry()
                mission.land()
            except KeyboardInterrupt:
                print("Полёт остановлен пользователем")
                raise SystemExit(130)
            except Exception as error:
                print("Ошибка:", error)
                raise
            finally:
                try:
                    mission.ship.control.throttle = 0
                except Exception as error:
                    print("Проверьте тягу вручную:", error)
                print("Журнал:", filename)
    finally:
        connection.close()


if __name__ == "__main__":
    main()
