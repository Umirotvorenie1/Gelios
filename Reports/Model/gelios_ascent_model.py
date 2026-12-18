#!/usr/bin/env python3
"""Учебный пример. Атмосфера неподвижна в инерциальной системе.
Начальная скорость на восток не задаёт вращения воздуха. В шаблоне JSON
не заполнены параметры ракеты и атмосферы. Калибровки по GELIOS_1 нет.

Two-stage planar rocket ascent model using RK4 and a JSON vehicle config.

This is a point-mass approximation, not a clone of KSP's aerodynamics. Run it
only after filling the calibration template with measured vehicle data.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Any


G0 = 9.80665
BODY_DEFAULTS = {
    "earth": {"name": "Earth", "mu_m3_s2": 3.986004418e14, "radius_m": 6_371_000.0},
    "kerbin": {"name": "Kerbin", "mu_m3_s2": 3.5316e12, "radius_m": 600_000.0},
}


@dataclass(frozen=True)
class Stage:
    name: str
    dry_mass_kg: float
    propellant_mass_kg: float
    thrust_n: float
    isp_s: float
    cd: float
    reference_area_m2: float


def finite_positive(value: Any, label: str, allow_zero: bool = False) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError(f"Не задано числовое значение {label}; заполните config JSON реальными параметрами ракеты.")
    if value < 0 or (value == 0 and not allow_zero):
        raise ValueError(f"{label} должно быть {'неотрицательным' if allow_zero else 'положительным'} числом.")
    return float(value)


def load_config(path: Path) -> dict[str, Any]:
    data = json.loads(path.read_text(encoding="utf-8"))
    body_key = data.get("body")
    if body_key not in BODY_DEFAULTS:
        raise ValueError("В config укажите body: 'earth' или 'kerbin'.")
    body = dict(BODY_DEFAULTS[body_key])
    custom_body = data.get("body_constants", {})
    body["mu_m3_s2"] = finite_positive(custom_body.get("mu_m3_s2", body["mu_m3_s2"]), "body_constants.mu_m3_s2")
    body["radius_m"] = finite_positive(custom_body.get("radius_m", body["radius_m"]), "body_constants.radius_m")

    atmosphere = data.get("atmosphere", {})
    rho0 = finite_positive(atmosphere.get("rho0_kg_m3"), "atmosphere.rho0_kg_m3")
    scale_height = finite_positive(atmosphere.get("scale_height_m"), "atmosphere.scale_height_m")
    top = finite_positive(atmosphere.get("top_m"), "atmosphere.top_m")

    rocket = data.get("rocket", {})
    payload = finite_positive(rocket.get("payload_mass_kg"), "rocket.payload_mass_kg")
    initial_east = finite_positive(rocket.get("initial_east_speed_m_s", 0.0), "rocket.initial_east_speed_m_s", allow_zero=True)
    dt = finite_positive(rocket.get("time_step_s", 0.05), "rocket.time_step_s")
    max_time = finite_positive(rocket.get("max_time_s", 1200.0), "rocket.max_time_s")
    pitch = rocket.get("pitch_program_deg", [[0, 0], [1000, 0], [45000, 90]])
    if not isinstance(pitch, list) or not pitch:
        raise ValueError("rocket.pitch_program_deg должен быть непустым списком [высота_м, угол_от_вертикали_град].")
    pitch_points = [(finite_positive(p[0], "pitch altitude", allow_zero=True), finite_positive(p[1], "pitch angle", allow_zero=True)) for p in pitch]
    if any(pitch_points[i][0] >= pitch_points[i + 1][0] for i in range(len(pitch_points) - 1)):
        raise ValueError("Высоты pitch_program_deg должны строго возрастать.")
    if any(angle > 90 for _, angle in pitch_points):
        raise ValueError("Угол тангажа от вертикали должен находиться в диапазоне 0..90°.")

    stages = []
    for i, raw in enumerate(data.get("stages", []), start=1):
        prefix = f"stages[{i}]"
        stages.append(Stage(
            name=str(raw.get("name", f"Stage {i}")),
            dry_mass_kg=finite_positive(raw.get("dry_mass_kg"), prefix + ".dry_mass_kg"),
            propellant_mass_kg=finite_positive(raw.get("propellant_mass_kg"), prefix + ".propellant_mass_kg"),
            thrust_n=finite_positive(raw.get("thrust_n"), prefix + ".thrust_n"),
            isp_s=finite_positive(raw.get("isp_s"), prefix + ".isp_s"),
            cd=finite_positive(raw.get("cd"), prefix + ".cd"),
            reference_area_m2=finite_positive(raw.get("reference_area_m2"), prefix + ".reference_area_m2"),
        ))
    if len(stages) != 2:
        raise ValueError("Для текущей версии модели требуется ровно две ступени, снизу вверх.")
    if any(abs(a[0] - b[0]) < 1e-9 and abs(a[1] - b[1]) < 1e-9 for a, b in zip(pitch_points, pitch_points[1:])):
        raise ValueError("Удалите дублирующиеся точки программы тангажа.")
    return {
        "body": body,
        "rho0": rho0,
        "scale_height": scale_height,
        "atmosphere_top": top,
        "payload_mass": payload,
        "initial_east_speed": initial_east,
        "dt": dt,
        "max_time": max_time,
        "pitch": pitch_points,
        "stages": stages,
    }


def pitch_angle(altitude_m: float, points: list[tuple[float, float]]) -> float:
    if altitude_m <= points[0][0]:
        return math.radians(points[0][1])
    for (h0, a0), (h1, a1) in zip(points, points[1:]):
        if altitude_m <= h1:
            f = (altitude_m - h0) / (h1 - h0)
            return math.radians(a0 + f * (a1 - a0))
    return math.radians(points[-1][1])


def derivatives(state: tuple[float, ...], cfg: dict[str, Any], stage: Stage) -> tuple[float, ...]:
    x, y, vx, vy, mass = state
    body = cfg["body"]
    r = math.hypot(x, y)
    if r <= body["radius_m"] * 0.1 or mass <= 0:
        raise ValueError("Невалидное состояние модели: радиус или масса близки к нулю.")
    h = r - body["radius_m"]
    speed = math.hypot(vx, vy)
    rho = cfg["rho0"] * math.exp(-max(h, 0.0) / cfg["scale_height"]) if 0 <= h < cfg["atmosphere_top"] else 0.0
    drag = 0.5 * rho * speed * speed * stage.cd * stage.reference_area_m2
    ax_drag = -drag * vx / (speed * mass) if speed > 1e-9 else 0.0
    ay_drag = -drag * vy / (speed * mass) if speed > 1e-9 else 0.0
    ax_grav = -body["mu_m3_s2"] * x / r**3
    ay_grav = -body["mu_m3_s2"] * y / r**3
    theta = pitch_angle(h, cfg["pitch"])
    up_x, up_y = x / r, y / r
    east_x, east_y = -y / r, x / r
    thrust_x = up_x * math.cos(theta) + east_x * math.sin(theta)
    thrust_y = up_y * math.cos(theta) + east_y * math.sin(theta)
    ax = ax_grav + ax_drag + stage.thrust_n * thrust_x / mass
    ay = ay_grav + ay_drag + stage.thrust_n * thrust_y / mass
    mdot = -stage.thrust_n / (stage.isp_s * G0)
    return (vx, vy, ax, ay, mdot)


def rk4_step(state: tuple[float, ...], step: float, cfg: dict[str, Any], stage: Stage) -> tuple[float, ...]:
    k1 = derivatives(state, cfg, stage)
    s2 = tuple(s + step * k / 2 for s, k in zip(state, k1))
    k2 = derivatives(s2, cfg, stage)
    s3 = tuple(s + step * k / 2 for s, k in zip(state, k2))
    k3 = derivatives(s3, cfg, stage)
    s4 = tuple(s + step * k for s, k in zip(state, k3))
    k4 = derivatives(s4, cfg, stage)
    return tuple(s + step * (a + 2*b + 2*c + d) / 6 for s, a, b, c, d in zip(state, k1, k2, k3, k4))


def orbital_elements(state: tuple[float, ...], mu: float) -> dict[str, float | None]:
    x, y, vx, vy, _ = state
    r = math.hypot(x, y)
    speed2 = vx * vx + vy * vy
    energy = speed2 / 2.0 - mu / r
    angular_momentum = x * vy - y * vx
    if energy >= 0:
        return {"specific_energy_j_kg": energy, "eccentricity": None, "periapsis_altitude_m": None, "apoapsis_altitude_m": None}
    a = -mu / (2.0 * energy)
    e2 = max(0.0, 1.0 + 2.0 * energy * angular_momentum**2 / mu**2)
    e = math.sqrt(e2)
    return {"specific_energy_j_kg": energy, "eccentricity": e, "semi_major_axis_m": a, "periapsis_radius_m": a * (1.0-e), "apoapsis_radius_m": a * (1.0+e)}


def run(cfg: dict[str, Any], csv_path: Path) -> dict[str, Any]:
    body = cfg["body"]
    initial_mass = cfg["payload_mass"] + sum(s.dry_mass_kg + s.propellant_mass_kg for s in cfg["stages"])
    state = (body["radius_m"], 0.0, 0.0, cfg["initial_east_speed"], initial_mass)
    t = 0.0
    rows = []
    for index, stage in enumerate(cfg["stages"]):
        remaining_propellant = stage.propellant_mass_kg
        mdot = stage.thrust_n / (stage.isp_s * G0)
        while remaining_propellant > 1e-8 and t < cfg["max_time"]:
            step = min(cfg["dt"], remaining_propellant / mdot, cfg["max_time"] - t)
            if step <= 0:
                break
            state = rk4_step(state, step, cfg, stage)
            t += step
            remaining_propellant = max(0.0, remaining_propellant - mdot * step)
            x, y, vx, vy, mass = state
            r = math.hypot(x, y)
            h = r - body["radius_m"]
            if h < 0:
                raise RuntimeError(f"Траектория пересекла поверхность на t={t:.2f} с; параметры/управление требуют пересмотра.")
            speed = math.hypot(vx, vy)
            rho = cfg["rho0"] * math.exp(-max(h, 0.0) / cfg["scale_height"]) if 0 <= h < cfg["atmosphere_top"] else 0.0
            q = 0.5 * rho * speed * speed
            elements = orbital_elements(state, body["mu_m3_s2"])
            rows.append({
                "t_s": t, "stage": stage.name, "altitude_m": h, "speed_m_s": speed,
                "vertical_speed_m_s": (x*vx+y*vy)/r, "mass_kg": mass,
                "dynamic_pressure_pa": q, "specific_energy_j_kg": elements["specific_energy_j_kg"],
                "eccentricity": elements.get("eccentricity"),
                "periapsis_altitude_m": (elements["periapsis_radius_m"]-body["radius_m"]) if elements.get("periapsis_radius_m") is not None else None,
                "apoapsis_altitude_m": (elements["apoapsis_radius_m"]-body["radius_m"]) if elements.get("apoapsis_radius_m") is not None else None,
            })
        # Drop a dry stage only if a later stage is attached to continue the flight.
        if remaining_propellant <= 1e-8 and index < len(cfg["stages"]) - 1:
            state = (*state[:4], state[4] - stage.dry_mass_kg)
        elif remaining_propellant > 1e-8:
            break

    if not rows:
        raise RuntimeError("Расчёт не создал ни одной точки траектории.")
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    with csv_path.open("w", newline="", encoding="utf-8-sig") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

    x, y, vx, vy, mass = state
    r = math.hypot(x, y)
    h = r - body["radius_m"]
    elements = orbital_elements(state, body["mu_m3_s2"])
    if elements.get("periapsis_radius_m") is not None:
        elements["periapsis_altitude_m"] = elements.pop("periapsis_radius_m") - body["radius_m"]
        elements["apoapsis_altitude_m"] = elements.pop("apoapsis_radius_m") - body["radius_m"]
    status = "both_stages_burned_out" if index == len(cfg["stages"]) - 1 and remaining_propellant <= 1e-8 else "time_limit_or_incomplete_burn"
    return {"body": body["name"], "status": status, "time_s": t, "altitude_m": h, "speed_m_s": math.hypot(vx, vy), "mass_kg": mass, **elements, "csv": str(csv_path)}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("config", type=Path, help="JSON с параметрами ракеты и атмосферы")
    parser.add_argument("--csv", type=Path, default=Path("gelios_ascent_model.csv"))
    args = parser.parse_args()
    cfg = load_config(args.config)
    result = run(cfg, args.csv)
    print("Модель активного участка (плоская точечная модель; RK4)")
    for key, value in result.items():
        if isinstance(value, float):
            print(f"{key}: {value:.3f}")
        else:
            print(f"{key}: {value}")
    print("Результат не считается подтверждением выхода на устойчивую орбиту: проверяйте апоцентр, перицентр и эксцентриситет.")


if __name__ == "__main__":
    main()
