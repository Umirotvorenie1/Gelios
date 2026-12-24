#!/usr/bin/env python3
"""Учебный пример. Атмосфера неподвижна в инерциальной системе.
Начальная скорость на восток не задаёт вращения воздуха. В шаблоне JSON
не заполнены параметры ракеты и атмосферы. Калибровки по GELIOS_1 нет.

Двухступенчатая плоская модель с методом RK4 и конфигурацией в JSON
(текстовый формат структурированных данных).

Это модель материальной точки, а не воспроизведение аэродинамики KSP.
Шаблон не откалиброван: нужны измеренные параметры аппарата.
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
PARAMETRY_PLANET = {
    "earth": {"name": "Earth", "mu_m3_s2": 3.986004418e14, "radius_m": 6_371_000.0},
    "kerbin": {"name": "Kerbin", "mu_m3_s2": 3.5316e12, "radius_m": 600_000.0},
}


@dataclass(frozen=True)
class Stupen:
    """Параметры ступени; названия полей конфигурации и единицы сохранены."""
    name: str
    dry_mass_kg: float
    propellant_mass_kg: float
    thrust_n: float
    isp_s: float
    cd: float
    reference_area_m2: float


def polozhitelnoe_chislo(znachenie: Any, podpis: str, razreshit_nol: bool = False) -> float:
    if isinstance(znachenie, bool) or not isinstance(znachenie, (int, float)) or not math.isfinite(znachenie):
        raise ValueError(f"Не задано числовое значение {podpis}; заполните config JSON реальными параметрами ракеты.")
    if znachenie < 0 or (znachenie == 0 and not razreshit_nol):
        raise ValueError(f"{podpis} должно быть {'неотрицательным' if razreshit_nol else 'положительным'} числом.")
    return float(znachenie)


def chitat_nastroiki(put: Path) -> dict[str, Any]:
    dannye = json.loads(Path(put).read_text(encoding="utf-8-sig"))
    if not isinstance(dannye, dict):
        raise ValueError("Конфигурация JSON должна быть объектом с полями body, atmosphere, rocket, stages")
    for pole in ("body_constants", "atmosphere", "rocket"):
        if pole in dannye and not isinstance(dannye[pole], dict):
            raise ValueError(f"Конфигурация JSON: {pole} должен быть объектом")
    kod_planety = dannye.get("body")
    if not isinstance(kod_planety, str) or kod_planety not in PARAMETRY_PLANET:
        raise ValueError("В config укажите body: 'earth' или 'kerbin'.")
    planeta = dict(PARAMETRY_PLANET[kod_planety])
    nastroiki_planety = dannye.get("body_constants", {})
    planeta["mu_m3_s2"] = polozhitelnoe_chislo(nastroiki_planety.get("mu_m3_s2", planeta["mu_m3_s2"]), "body_constants.mu_m3_s2")
    planeta["radius_m"] = polozhitelnoe_chislo(nastroiki_planety.get("radius_m", planeta["radius_m"]), "body_constants.radius_m")

    atmosfera = dannye.get("atmosphere", {})
    rho0 = polozhitelnoe_chislo(atmosfera.get("rho0_kg_m3"), "atmosphere.rho0_kg_m3")
    masshtab_vysoty = polozhitelnoe_chislo(atmosfera.get("scale_height_m"), "atmosphere.scale_height_m")
    granitsa = polozhitelnoe_chislo(atmosfera.get("top_m"), "atmosphere.top_m")

    raketa = dannye.get("rocket", {})
    gruz = polozhitelnoe_chislo(raketa.get("payload_mass_kg"), "rocket.payload_mass_kg")
    nachalnaya_skorost = polozhitelnoe_chislo(raketa.get("initial_east_speed_m_s", 0.0), "rocket.initial_east_speed_m_s", razreshit_nol=True)
    dt = polozhitelnoe_chislo(raketa.get("time_step_s", 0.05), "rocket.time_step_s")
    maks_vremya = polozhitelnoe_chislo(raketa.get("max_time_s", 1200.0), "rocket.max_time_s")
    tangazh = raketa.get("pitch_program_deg", [[0, 0], [1000, 0], [45000, 90]])
    if not isinstance(tangazh, list) or not tangazh:
        raise ValueError("rocket.pitch_program_deg должен быть непустым списком [высота_м, угол_от_вертикали_град].")
    if any(not isinstance(p, list) or len(p) != 2 for p in tangazh):
        raise ValueError("Каждая точка rocket.pitch_program_deg должна быть парой [высота, угол]")
    tochki_tangazha = [(polozhitelnoe_chislo(p[0], "pitch altitude", razreshit_nol=True), polozhitelnoe_chislo(p[1], "pitch angle", razreshit_nol=True)) for p in tangazh]
    if any(tochki_tangazha[i][0] >= tochki_tangazha[i + 1][0] for i in range(len(tochki_tangazha) - 1)):
        raise ValueError("Высоты pitch_program_deg должны строго возрастать.")
    if any(ugol > 90 for _, ugol in tochki_tangazha):
        raise ValueError("Угол тангажа от вертикали должен находиться в диапазоне 0..90°.")

    stupeni = []
    dannye_stupenei = dannye.get("stages", [])
    if not isinstance(dannye_stupenei, list) or any(not isinstance(x, dict) for x in dannye_stupenei):
        raise ValueError("Конфигурация JSON: stages должен быть списком объектов")
    for i, ishodnoe in enumerate(dannye_stupenei, start=1):
        prefiks = f"stages[{i}]"
        stupeni.append(Stupen(
            name=str(ishodnoe.get("name", f"Stage {i}")),
            dry_mass_kg=polozhitelnoe_chislo(ishodnoe.get("dry_mass_kg"), prefiks + ".dry_mass_kg"),
            propellant_mass_kg=polozhitelnoe_chislo(ishodnoe.get("propellant_mass_kg"), prefiks + ".propellant_mass_kg"),
            thrust_n=polozhitelnoe_chislo(ishodnoe.get("thrust_n"), prefiks + ".thrust_n"),
            isp_s=polozhitelnoe_chislo(ishodnoe.get("isp_s"), prefiks + ".isp_s"),
            cd=polozhitelnoe_chislo(ishodnoe.get("cd"), prefiks + ".cd"),
            reference_area_m2=polozhitelnoe_chislo(ishodnoe.get("reference_area_m2"), prefiks + ".reference_area_m2"),
        ))
    if len(stupeni) != 2:
        raise ValueError("Для текущей версии модели требуется ровно две ступени, снизу вверх.")
    if any(abs(a[0] - b[0]) < 1e-9 and abs(a[1] - b[1]) < 1e-9 for a, b in zip(tochki_tangazha, tochki_tangazha[1:])):
        raise ValueError("Удалите дублирующиеся точки программы тангажа.")
    return {
        "body": planeta,
        "rho0": rho0,
        "scale_height": masshtab_vysoty,
        "atmosphere_top": granitsa,
        "payload_mass": gruz,
        "initial_east_speed": nachalnaya_skorost,
        "dt": dt,
        "max_time": maks_vremya,
        "pitch": tochki_tangazha,
        "stages": stupeni,
    }


def ugol_tangazha(vysota_m: float, tochki: list[tuple[float, float]]) -> float:
    if vysota_m <= tochki[0][0]:
        return math.radians(tochki[0][1])
    for (h0, a0), (h1, a1) in zip(tochki, tochki[1:]):
        if vysota_m <= h1:
            f = (vysota_m - h0) / (h1 - h0)
            return math.radians(a0 + f * (a1 - a0))
    return math.radians(tochki[-1][1])


def proizvodnye(sostoyanie: tuple[float, ...], nastroiki: dict[str, Any], stupen: Stupen) -> tuple[float, ...]:
    x, y, vx, vy, massa = sostoyanie
    planeta = nastroiki["body"]
    r = math.hypot(x, y)
    if r <= planeta["radius_m"] * 0.1 or massa <= 0:
        raise ValueError("Невалидное состояние модели: радиус или масса близки к нулю.")
    h = r - planeta["radius_m"]
    skorost = math.hypot(vx, vy)
    rho = nastroiki["rho0"] * math.exp(-max(h, 0.0) / nastroiki["scale_height"]) if 0 <= h < nastroiki["atmosphere_top"] else 0.0
    soprotivlenie = 0.5 * rho * skorost * skorost * stupen.cd * stupen.reference_area_m2
    ax_soprotivlenie = -soprotivlenie * vx / (skorost * massa) if skorost > 1e-9 else 0.0
    ay_soprotivlenie = -soprotivlenie * vy / (skorost * massa) if skorost > 1e-9 else 0.0
    ax_gravitatsiya = -planeta["mu_m3_s2"] * x / r**3
    ay_gravitatsiya = -planeta["mu_m3_s2"] * y / r**3
    theta = ugol_tangazha(h, nastroiki["pitch"])
    vverh_x, vverh_y = x / r, y / r
    vostok_x, vostok_y = -y / r, x / r
    tyaga_x = vverh_x * math.cos(theta) + vostok_x * math.sin(theta)
    tyaga_y = vverh_y * math.cos(theta) + vostok_y * math.sin(theta)
    ax = ax_gravitatsiya + ax_soprotivlenie + stupen.thrust_n * tyaga_x / massa
    ay = ay_gravitatsiya + ay_soprotivlenie + stupen.thrust_n * tyaga_y / massa
    mdot = -stupen.thrust_n / (stupen.isp_s * G0)
    return (vx, vy, ax, ay, mdot)


def shag_rk4(sostoyanie: tuple[float, ...], shag: float, nastroiki: dict[str, Any], stupen: Stupen) -> tuple[float, ...]:
    k1 = proizvodnye(sostoyanie, nastroiki, stupen)
    s2 = tuple(s + shag * k / 2 for s, k in zip(sostoyanie, k1))
    k2 = proizvodnye(s2, nastroiki, stupen)
    s3 = tuple(s + shag * k / 2 for s, k in zip(sostoyanie, k2))
    k3 = proizvodnye(s3, nastroiki, stupen)
    s4 = tuple(s + shag * k for s, k in zip(sostoyanie, k3))
    k4 = proizvodnye(s4, nastroiki, stupen)
    return tuple(s + shag * (a + 2*b + 2*c + d) / 6 for s, a, b, c, d in zip(sostoyanie, k1, k2, k3, k4))


def parametry_orbity(sostoyanie: tuple[float, ...], mu: float) -> dict[str, float | None]:
    x, y, vx, vy, _ = sostoyanie
    r = math.hypot(x, y)
    skorost_kvadrat = vx * vx + vy * vy
    energiya = skorost_kvadrat / 2.0 - mu / r
    moment_impulsa = x * vy - y * vx
    if energiya >= 0:
        return {"specific_energy_j_kg": energiya, "eccentricity": None, "periapsis_altitude_m": None, "apoapsis_altitude_m": None}
    a = -mu / (2.0 * energiya)
    e2 = max(0.0, 1.0 + 2.0 * energiya * moment_impulsa**2 / mu**2)
    e = math.sqrt(e2)
    return {"specific_energy_j_kg": energiya, "eccentricity": e, "semi_major_axis_m": a, "periapsis_radius_m": a * (1.0-e), "apoapsis_radius_m": a * (1.0+e)}


def raschet_po_nastroikam(nastroiki: dict[str, Any], put_csv: Path) -> dict[str, Any]:
    planeta = nastroiki["body"]
    nachalnaya_massa = nastroiki["payload_mass"] + sum(s.dry_mass_kg + s.propellant_mass_kg for s in nastroiki["stages"])
    sostoyanie = (planeta["radius_m"], 0.0, 0.0, nastroiki["initial_east_speed"], nachalnaya_massa)
    t = 0.0
    stroki = []
    for indeks, stupen in enumerate(nastroiki["stages"]):
        ostatok_topliva = stupen.propellant_mass_kg
        mdot = stupen.thrust_n / (stupen.isp_s * G0)
        while ostatok_topliva > 1e-8 and t < nastroiki["max_time"]:
            shag = min(nastroiki["dt"], ostatok_topliva / mdot, nastroiki["max_time"] - t)
            if shag <= 0:
                break
            sostoyanie = shag_rk4(sostoyanie, shag, nastroiki, stupen)
            t += shag
            ostatok_topliva = max(0.0, ostatok_topliva - mdot * shag)
            x, y, vx, vy, massa = sostoyanie
            r = math.hypot(x, y)
            h = r - planeta["radius_m"]
            if h < 0:
                raise RuntimeError(f"Траектория пересекла поверхность на t={t:.2f} с; параметры/управление требуют пересмотра.")
            skorost = math.hypot(vx, vy)
            rho = nastroiki["rho0"] * math.exp(-max(h, 0.0) / nastroiki["scale_height"]) if 0 <= h < nastroiki["atmosphere_top"] else 0.0
            q = 0.5 * rho * skorost * skorost
            elementy = parametry_orbity(sostoyanie, planeta["mu_m3_s2"])
            stroki.append({
                "t_s": t, "stage": stupen.name, "altitude_m": h, "speed_m_s": skorost,
                "vertical_speed_m_s": (x*vx+y*vy)/r, "mass_kg": massa,
                "dynamic_pressure_pa": q, "specific_energy_j_kg": elementy["specific_energy_j_kg"],
                "eccentricity": elementy.get("eccentricity"),
                "periapsis_altitude_m": (elementy["periapsis_radius_m"]-planeta["radius_m"]) if elementy.get("periapsis_radius_m") is not None else None,
                "apoapsis_altitude_m": (elementy["apoapsis_radius_m"]-planeta["radius_m"]) if elementy.get("apoapsis_radius_m") is not None else None,
            })
        # Отделение сухой ступени в модели учитывается лишь при наличии следующей.
        if ostatok_topliva <= 1e-8 and indeks < len(nastroiki["stages"]) - 1:
            sostoyanie = (*sostoyanie[:4], sostoyanie[4] - stupen.dry_mass_kg)
        elif ostatok_topliva > 1e-8:
            break

    if not stroki:
        raise RuntimeError("Расчёт не создал ни одной точки траектории.")
    put_csv.parent.mkdir(parents=True, exist_ok=True)
    with put_csv.open("w", newline="", encoding="utf-8-sig") as potok:
        pisatel = csv.DictWriter(potok, fieldnames=list(stroki[0]))
        pisatel.writeheader()
        pisatel.writerows(stroki)

    x, y, vx, vy, massa = sostoyanie
    r = math.hypot(x, y)
    h = r - planeta["radius_m"]
    elementy = parametry_orbity(sostoyanie, planeta["mu_m3_s2"])
    if elementy.get("periapsis_radius_m") is not None:
        elementy["periapsis_altitude_m"] = elementy.pop("periapsis_radius_m") - planeta["radius_m"]
        elementy["apoapsis_altitude_m"] = elementy.pop("apoapsis_radius_m") - planeta["radius_m"]
    status = "both_stages_burned_out" if indeks == len(nastroiki["stages"]) - 1 and ostatok_topliva <= 1e-8 else "time_limit_or_incomplete_burn"
    return {"body": planeta["name"], "status": status, "time_s": t, "altitude_m": h, "speed_m_s": math.hypot(vx, vy), "mass_kg": massa, **elementy, "csv": str(put_csv)}


def main() -> None:
    parser_argumentov = argparse.ArgumentParser(description=__doc__)
    parser_argumentov.add_argument("config", type=Path, help="JSON с параметрами ракеты и атмосферы")
    parser_argumentov.add_argument("--csv", type=Path, default=Path("model_vyvedeniya.csv"))
    argumenty = parser_argumentov.parse_args()
    nastroiki = chitat_nastroiki(argumenty.config)
    rezultat = raschet_po_nastroikam(nastroiki, argumenty.csv)
    print("Модель активного участка (плоская точечная модель; RK4)")
    for klyuch, znachenie in rezultat.items():
        if isinstance(znachenie, float):
            print(f"{klyuch}: {znachenie:.3f}")
        else:
            print(f"{klyuch}: {znachenie}")
    print("Результат не считается подтверждением выхода на устойчивую орбиту: проверяйте апоцентр, перицентр и эксцентриситет.")




# Совместимость с предыдущими версиями и ссылками. Новый код использует русские имена.
BODY_DEFAULTS = PARAMETRY_PLANET

Stage = Stupen

def finite_positive(value, label, allow_zero=False):
    """Совместимое старое имя; используйте polozhitelnoe_chislo."""
    return polozhitelnoe_chislo(value, label, allow_zero)

def load_config(path):
    """Совместимое старое имя; используйте chitat_nastroiki."""
    return chitat_nastroiki(path)

def pitch_angle(altitude_m, points):
    """Совместимое старое имя; используйте ugol_tangazha."""
    return ugol_tangazha(altitude_m, points)

def derivatives(state, cfg, stage):
    """Совместимое старое имя; используйте proizvodnye."""
    return proizvodnye(state, cfg, stage)

def rk4_step(state, step, cfg, stage):
    """Совместимое старое имя; используйте shag_rk4."""
    return shag_rk4(state, step, cfg, stage)

def orbital_elements(state, mu):
    """Совместимое старое имя; используйте parametry_orbity."""
    return parametry_orbity(state, mu)

def run(cfg, csv_path):
    """Совместимое старое имя; используйте raschet_po_nastroikam."""
    return raschet_po_nastroikam(cfg, csv_path)

if __name__ == "__main__":
    # Файл можно вызвать непосредственно как самостоятельный дополнительный шаблон.
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    from gelios.cli import vypolnit_cli
    vypolnit_cli(main)
