#!/usr/bin/env python3
"""Идеальные орбиты двух тел: расчёт движения в модели «Гелиос».

Для Земли выполняется основной расчёт; для Кербина используются параметры
игры KSP, чтобы сопоставлять результаты в одинаковых условиях.
Сторонние библиотеки не нужны.
"""

from __future__ import annotations

import argparse
import csv
import math
from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from ..dannye_gelios import konechnoe_chislo, chitat_telemetriyu


@dataclass(frozen=True)
class Planeta:
    """Параметры планеты; имена полей и единицы сохранены в общем интерфейсе."""
    name: str
    mu_m3_s2: float
    radius_m: float


PLANETY = {
    "earth": Planeta("Earth", 3.986004418e14, 6_371_000.0),
    # Параметры стандартного Кербина в KSP, доступные через kRPC.
    "kerbin": Planeta("Kerbin", 3.5316e12, 600_000.0),
}


@dataclass(frozen=True)
class PerehodGomana:
    """Расчётные величины перехода; символы и суффиксы СИ сохранены."""
    body: Planeta
    h1_m: float
    h2_m: float
    r1_m: float
    r2_m: float
    v1_circular_m_s: float
    v2_circular_m_s: float
    dv1_m_s: float
    dv2_m_s: float
    transfer_time_s: float


def proverit_parametry_planety(planeta: Planeta):
    if not (math.isfinite(planeta.mu_m3_s2) and planeta.mu_m3_s2 > 0 and
            math.isfinite(planeta.radius_m) and planeta.radius_m > 0):
        raise ValueError("Гравитационный параметр и радиус планеты должны быть конечными положительными числами")


def raschet_perehoda(planeta: Planeta, h1_m: float, h2_m: float) -> PerehodGomana:
    proverit_parametry_planety(planeta)
    if not (math.isfinite(h1_m) and math.isfinite(h2_m) and 0 <= h1_m < h2_m):
        raise ValueError("Высоты должны удовлетворять 0 <= h1 < h2.")
    r1 = planeta.radius_m + h1_m
    r2 = planeta.radius_m + h2_m
    a = (r1 + r2) / 2.0
    if not all(map(math.isfinite, (r1, r2, a))):
        raise ValueError("Радиусы и полуось вышли за область конечных чисел")
    vc1 = math.sqrt(planeta.mu_m3_s2 / r1)
    vc2 = math.sqrt(planeta.mu_m3_s2 / r2)
    vt1 = math.sqrt(planeta.mu_m3_s2 * (2.0 / r1 - 1.0 / a))
    vt2 = math.sqrt(planeta.mu_m3_s2 * (2.0 / r2 - 1.0 / a))
    return PerehodGomana(
        body=planeta,
        h1_m=h1_m,
        h2_m=h2_m,
        r1_m=r1,
        r2_m=r2,
        v1_circular_m_s=vc1,
        v2_circular_m_s=vc2,
        dv1_m_s=vt1 - vc1,
        dv2_m_s=vc2 - vt2,
        transfer_time_s=math.pi * math.sqrt(a**3 / planeta.mu_m3_s2),
    )


def raschet_shoda(planeta: Planeta, radius_apotsentra_m: float, vysota_peritsentra_m: float) -> float:
    """Модуль идеального тормозящего импульса для перехода к эллипсу схода."""
    proverit_parametry_planety(planeta)
    rp = planeta.radius_m + vysota_peritsentra_m
    ra = radius_apotsentra_m
    if not (math.isfinite(ra) and math.isfinite(rp) and 0 <= vysota_peritsentra_m and rp < ra):
        raise ValueError("Высота перицентра должна быть неотрицательной и ниже апоцентра.")
    a = (ra + rp) / 2.0
    if not math.isfinite(a):
        raise ValueError("Полуось вышла за область конечных чисел")
    krugovaya_skorost = math.sqrt(planeta.mu_m3_s2 / ra)
    skorost_shoda_v_apotsentre = math.sqrt(planeta.mu_m3_s2 * (2.0 / ra - 1.0 / a))
    return krugovaya_skorost - skorost_shoda_v_apotsentre


def opisat_raschet(rezultat: PerehodGomana, vysota_shoda_m: float | None) -> str:
    b = rezultat.body
    stroki_vyvoda = [
        f"Тело: {b.name}",
        f"μ = {b.mu_m3_s2:.9g} м³/с²; R = {b.radius_m / 1000:.3f} км",
        f"Орбита 1: h₁ = {rezultat.h1_m / 1000:.1f} км; r₁ = {rezultat.r1_m / 1000:.3f} км",
        f"Орбита 2: h₂ = {rezultat.h2_m / 1000:.1f} км; r₂ = {rezultat.r2_m / 1000:.3f} км",
        f"Круговые скорости: v₁ = {rezultat.v1_circular_m_s:.3f} м/с; v₂ = {rezultat.v2_circular_m_s:.3f} м/с",
        f"Импульс 1: Δv₁ = {rezultat.dv1_m_s:.3f} м/с",
        f"Импульс 2: Δv₂ = {rezultat.dv2_m_s:.3f} м/с",
        f"Суммарный импульс перехода: {rezultat.dv1_m_s + rezultat.dv2_m_s:.3f} м/с",
        f"Время полёта по переходной полуэллиптической орбите: {rezultat.transfer_time_s / 60:.3f} мин",
    ]
    if vysota_shoda_m is not None:
        dv_back = raschet_shoda(b, rezultat.r2_m, vysota_shoda_m)
        stroki_vyvoda.append(
            f"Импульс схода с орбиты к перицентру {vysota_shoda_m/1000:.1f} км: "
            f"{dv_back:.3f} м/с"
        )
    return "\n".join(stroki_vyvoda)


def vysota_km(metry: str, tsel: float = 0) -> str:
    """Округляем десятичные метры из CSV до целого метра перед выводом."""
    km = (Decimal(metry) - Decimal(str(tsel))) / 1000
    return format(km.quantize(Decimal("0.001"), rounding=ROUND_HALF_UP), "+.3f" if tsel else ".3f")


def sravnit_telemetriyu(put: Path, planeta: Planeta, tselevaya_vysota_m: float) -> str:
    """Сравнить орбитальную скорость в последнем отсчёте выбранного этапа KSP."""
    stroki = chitat_telemetriyu(put, ("stage", "t_s", "altitude_m", "orbital_speed_ms",
                                 "thrust_N", "apoapsis_m", "periapsis_m"))
    etapy = {200000: "Циркуляризация 200 км", 800000: "Второй импульс Гомана"}
    if planeta != PLANETY["kerbin"] or tselevaya_vysota_m not in etapy:
        raise ValueError("Для журнала KSP выберите Кербин и цель 200 или 800 км.")
    etap = etapy[tselevaya_vysota_m]
    vybrannye = [r for r in stroki if r.get("stage") == etap]
    if not vybrannye:
        raise ValueError(f"В журнале нет этапа «{etap}»")
    stroka = vybrannye[-1]
    znacheniya = {pole: konechnoe_chislo(stroka.get(pole), f"{etap}: {pole}") for pole in
              ("t_s", "altitude_m", "orbital_speed_ms", "thrust_N", "apoapsis_m", "periapsis_m")}
    vysota = znacheniya["altitude_m"]
    izmerennaya_skorost = znacheniya["orbital_speed_ms"]
    if vysota < 0 or izmerennaya_skorost < 0 or znacheniya["thrust_N"] < 0:
        raise ValueError("Высота, скорость и тяга не могут быть отрицательными в выбранном отсчёте")
    r = planeta.radius_m + vysota
    krugovaya_skorost = math.sqrt(planeta.mu_m3_s2 / r)
    raznost_skorosti = izmerennaya_skorost - krugovaya_skorost
    stroki_vyvoda = [
        f"Телеметрия: {put}",
        f"Последний отсчёт этапа «{etap}»: t = {float(stroka['t_s']):.2f} с; h = {vysota/1000:.3f} км",
        f"Тяга в этой строке: {float(stroka['thrust_N'])/1000:.1f} кН. Это отсчёт внутри этапа.",
        f"Скорость KSP: {izmerennaya_skorost:.3f} м/с; круговая скорость модели на этой высоте: {krugovaya_skorost:.3f} м/с",
        f"Разность скорости: {raznost_skorosti:+.3f} м/с ({raznost_skorosti/krugovaya_skorost*100:+.3f}%)",
        f"Орбита в момент отсчёта по kRPC: апоцентр {vysota_km(stroka['apoapsis_m'])} км; перицентр {vysota_km(stroka['periapsis_m'])} км",
        f"Отклонение от заданной высоты {tselevaya_vysota_m/1000:.1f} км: апоцентр {vysota_km(stroka['apoapsis_m'], tselevaya_vysota_m)} км; перицентр {vysota_km(stroka['periapsis_m'], tselevaya_vysota_m)} км",
    ]
    return "\n".join(stroki_vyvoda)


def main() -> None:
    parser_argumentov = argparse.ArgumentParser(description=__doc__)
    parser_argumentov.add_argument("--body", choices=[*PLANETY, "both"], default="both")
    parser_argumentov.add_argument("--h1-km", type=float, default=200.0, help="Высота начальной орбиты")
    parser_argumentov.add_argument("--h2-km", type=float, default=800.0, help="Высота конечной орбиты")
    parser_argumentov.add_argument("--entry-km", type=float, default=30.0, help="Целевая высота перицентра схода")
    parser_argumentov.add_argument("--telemetry", type=Path, help="Необязательный CSV, записанный скриптом kRPC")
    parser_argumentov.add_argument("--telemetry-target-km", type=float, default=200.0)
    argumenty = parser_argumentov.parse_args()

    vybrannye = list(PLANETY.items()) if argumenty.body == "both" else [(argumenty.body, PLANETY[argumenty.body])]
    for i, (_, planeta) in enumerate(vybrannye):
        if i:
            print("\n" + "=" * 64 + "\n")
        rezultat = raschet_perehoda(planeta, argumenty.h1_km * 1000.0, argumenty.h2_km * 1000.0)
        print(opisat_raschet(rezultat, argumenty.entry_km * 1000.0))
    if argumenty.telemetry:
        planeta = PLANETY["kerbin"] if argumenty.body == "both" else PLANETY[argumenty.body]
        print("\n" + "=" * 64 + "\n")
        print(sravnit_telemetriyu(argumenty.telemetry, planeta, argumenty.telemetry_target_km * 1000.0))




# Совместимость с предыдущими версиями и ссылками. Новый код использует русские имена.
BODIES = PLANETY

Body = Planeta

Hohmann = PerehodGomana

def hohmann(body, h1_m, h2_m):
    """Совместимое старое имя; используйте raschet_perehoda."""
    return raschet_perehoda(body, h1_m, h2_m)

def deorbit_dv(body, apoapsis_radius_m, periapsis_altitude_m):
    """Совместимое старое имя; используйте raschet_shoda."""
    return raschet_shoda(body, apoapsis_radius_m, periapsis_altitude_m)

def describe(result, return_periapsis_m):
    """Совместимое старое имя; используйте opisat_raschet."""
    return opisat_raschet(result, return_periapsis_m)

def altitude_km(metres, target=0):
    """Совместимое старое имя; используйте vysota_km."""
    return vysota_km(metres, target)

def compare_telemetry(path, body, h_target_m):
    """Совместимое старое имя; используйте sravnit_telemetriyu."""
    return sravnit_telemetriyu(path, body, h_target_m)

if __name__ == "__main__":
    from ..cli import vypolnit_cli
    vypolnit_cli(main)
