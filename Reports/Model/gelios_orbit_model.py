#!/usr/bin/env python3
"""Ideal two-body orbit calculations for the Gelios project.

Supports the approved Earth calculation and a Kerbin calculation for a
like-for-like comparison with stock KSP. No third-party packages required.
"""

from __future__ import annotations

import argparse
import csv
import math
from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from typing import TextIO


@dataclass(frozen=True)
class Body:
    name: str
    mu_m3_s2: float
    radius_m: float


BODIES = {
    "earth": Body("Earth", 3.986004418e14, 6_371_000.0),
    # Stock KSP Kerbin constants, matching the values reported by kRPC.
    "kerbin": Body("Kerbin", 3.5316e12, 600_000.0),
}


@dataclass(frozen=True)
class Hohmann:
    body: Body
    h1_m: float
    h2_m: float
    r1_m: float
    r2_m: float
    v1_circular_m_s: float
    v2_circular_m_s: float
    dv1_m_s: float
    dv2_m_s: float
    transfer_time_s: float


def hohmann(body: Body, h1_m: float, h2_m: float) -> Hohmann:
    if h1_m < 0 or h2_m <= h1_m:
        raise ValueError("Высоты должны удовлетворять 0 <= h1 < h2.")
    r1 = body.radius_m + h1_m
    r2 = body.radius_m + h2_m
    a = (r1 + r2) / 2.0
    vc1 = math.sqrt(body.mu_m3_s2 / r1)
    vc2 = math.sqrt(body.mu_m3_s2 / r2)
    vt1 = math.sqrt(body.mu_m3_s2 * (2.0 / r1 - 1.0 / a))
    vt2 = math.sqrt(body.mu_m3_s2 * (2.0 / r2 - 1.0 / a))
    return Hohmann(
        body=body,
        h1_m=h1_m,
        h2_m=h2_m,
        r1_m=r1,
        r2_m=r2,
        v1_circular_m_s=vc1,
        v2_circular_m_s=vc2,
        dv1_m_s=vt1 - vc1,
        dv2_m_s=vc2 - vt2,
        transfer_time_s=math.pi * math.sqrt(a**3 / body.mu_m3_s2),
    )


def deorbit_dv(body: Body, apoapsis_radius_m: float, periapsis_altitude_m: float) -> float:
    """Retrograde impulse from circular orbit at apoapsis to an entry ellipse."""
    rp = body.radius_m + periapsis_altitude_m
    ra = apoapsis_radius_m
    if periapsis_altitude_m < 0 or rp >= ra:
        raise ValueError("Перицентр должен быть выше поверхности и ниже апоцентра.")
    a = (ra + rp) / 2.0
    v_circular = math.sqrt(body.mu_m3_s2 / ra)
    v_return_at_apoapsis = math.sqrt(body.mu_m3_s2 * (2.0 / ra - 1.0 / a))
    return v_circular - v_return_at_apoapsis


def describe(result: Hohmann, return_periapsis_m: float | None) -> str:
    b = result.body
    lines = [
        f"Тело: {b.name}",
        f"μ = {b.mu_m3_s2:.9g} м³/с²; R = {b.radius_m / 1000:.3f} км",
        f"Орбита 1: h₁ = {result.h1_m / 1000:.1f} км; r₁ = {result.r1_m / 1000:.3f} км",
        f"Орбита 2: h₂ = {result.h2_m / 1000:.1f} км; r₂ = {result.r2_m / 1000:.3f} км",
        f"Круговые скорости: v₁ = {result.v1_circular_m_s:.3f} м/с; v₂ = {result.v2_circular_m_s:.3f} м/с",
        f"Импульс 1: Δv₁ = {result.dv1_m_s:.3f} м/с",
        f"Импульс 2: Δv₂ = {result.dv2_m_s:.3f} м/с",
        f"Суммарный импульс перехода: {result.dv1_m_s + result.dv2_m_s:.3f} м/с",
        f"Время полёта по переходной полуэллиптической орбите: {result.transfer_time_s / 60:.3f} мин",
    ]
    if return_periapsis_m is not None:
        dv_back = deorbit_dv(b, result.r2_m, return_periapsis_m)
        lines.append(
            f"Импульс схода с орбиты к перицентру {return_periapsis_m/1000:.1f} км: "
            f"{dv_back:.3f} м/с"
        )
    return "\n".join(lines)


def altitude_km(metres: str, target: float = 0) -> str:
    """Округляем десятичные метры из CSV до целого метра перед выводом."""
    km = (Decimal(metres) - Decimal(str(target))) / 1000
    return format(km.quantize(Decimal("0.001"), rounding=ROUND_HALF_UP), "+.3f" if target else ".3f")


def compare_telemetry(path: Path, body: Body, h_target_m: float) -> str:
    """Сравнить орбитальную скорость в последнем отсчёте выбранного этапа KSP."""
    with path.open("r", newline="", encoding="utf-8-sig") as stream:
        rows = list(csv.DictReader(stream))
    if not rows:
        raise ValueError(f"В телеметрии нет строк: {path}")
    stages = {200000: "Циркуляризация 200 км", 800000: "Второй импульс Гомана"}
    if body != BODIES["kerbin"] or h_target_m not in stages:
        raise ValueError("Для журнала KSP выберите Кербин и цель 200 или 800 км.")
    stage = stages[h_target_m]
    selected = [r for r in rows if r.get("stage") == stage]
    if not selected:
        raise ValueError(f"В журнале нет этапа «{stage}»")
    row = selected[-1]
    altitude = float(row["altitude_m"])
    measured_speed = float(row["orbital_speed_ms"])
    r = body.radius_m + altitude
    circular_speed = math.sqrt(body.mu_m3_s2 / r)
    speed_error = measured_speed - circular_speed
    lines = [
        f"Телеметрия: {path}",
        f"Последний отсчёт этапа «{stage}»: t = {float(row['t_s']):.2f} с; h = {altitude/1000:.3f} км",
        f"Тяга в этой строке: {float(row['thrust_N'])/1000:.1f} кН. Это отсчёт внутри этапа.",
        f"Скорость KSP: {measured_speed:.3f} м/с; круговая скорость модели на этой высоте: {circular_speed:.3f} м/с",
        f"Разность скорости: {speed_error:+.3f} м/с ({speed_error/circular_speed*100:+.3f}%)",
        f"Орбита в момент отсчёта по kRPC: апоцентр {altitude_km(row['apoapsis_m'])} км; перицентр {altitude_km(row['periapsis_m'])} км",
        f"Отклонение от заданной высоты {h_target_m/1000:.1f} км: апоцентр {altitude_km(row['apoapsis_m'], h_target_m)} км; перицентр {altitude_km(row['periapsis_m'], h_target_m)} км",
    ]
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--body", choices=[*BODIES, "both"], default="both")
    parser.add_argument("--h1-km", type=float, default=200.0, help="Высота начальной орбиты")
    parser.add_argument("--h2-km", type=float, default=800.0, help="Высота конечной орбиты")
    parser.add_argument("--entry-km", type=float, default=30.0, help="Целевая высота перицентра схода")
    parser.add_argument("--telemetry", type=Path, help="Необязательный CSV, записанный скриптом kRPC")
    parser.add_argument("--telemetry-target-km", type=float, default=200.0)
    args = parser.parse_args()

    selected = list(BODIES.items()) if args.body == "both" else [(args.body, BODIES[args.body])]
    for i, (_, body) in enumerate(selected):
        if i:
            print("\n" + "=" * 64 + "\n")
        result = hohmann(body, args.h1_km * 1000.0, args.h2_km * 1000.0)
        print(describe(result, args.entry_km * 1000.0))
    if args.telemetry:
        body = BODIES["kerbin"] if args.body == "both" else BODIES[args.body]
        print("\n" + "=" * 64 + "\n")
        print(compare_telemetry(args.telemetry, body, args.telemetry_target_km * 1000.0))


if __name__ == "__main__":
    main()
