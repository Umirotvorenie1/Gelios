"""Учебный расчёт выведения на орбиту Земли 200 км."""
import argparse
import csv
import math
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

from ..puti import REZULTATY, papka_rezultatov

R, MU, G0 = 6_371_000., 3.986004418e14, 9.80665
CUTOFF_APOAPSIS, DT = 200_740., 0.25
M0, DRY, THRUST, ISP, CDA = 100_000., 7_000., 1_550_000., 385., 4.
RHO0, H = 1.225, 8500.
FLOW = THRUST / (ISP * G0)

def uskorenie(t, sostoyanie, dvigatel_vkl, vremya_povorota):
    polozhenie, skorost, massa = sostoyanie[:2], sostoyanie[2:4], sostoyanie[4]
    r = np.linalg.norm(polozhenie)
    radialnaya = polozhenie / r
    kasatelnaya = np.array([-radialnaya[1], radialnaya[0]])
    ugol = math.radians(12. + 78. * max(0., min(1., (vremya_povorota - t) / (vremya_povorota - 8))))
    plotnost = RHO0 * math.exp(-max(0., r - R) / H)
    soprotivlenie = -0.5 * plotnost * CDA * np.linalg.norm(skorost) * skorost
    tyaga = THRUST * (math.sin(ugol) * radialnaya + math.cos(ugol) * kasatelnaya) if dvigatel_vkl else 0.
    uskorenie_vektor = -MU / r**2 * radialnaya + (tyaga + soprotivlenie) / massa
    return np.r_[skorost, uskorenie_vektor, -FLOW if dvigatel_vkl else 0.]

def shag_rk4(t, sostoyanie, dt, dvigatel_vkl, vremya_povorota):
    def proizvodnaya(t0, sostoyanie0):
        return uskorenie(t0, sostoyanie0, dvigatel_vkl, vremya_povorota)
    k1 = proizvodnaya(t, sostoyanie)
    k2 = proizvodnaya(t + dt / 2, sostoyanie + dt * k1 / 2)
    k3 = proizvodnaya(t + dt / 2, sostoyanie + dt * k2 / 2)
    k4 = proizvodnaya(t + dt, sostoyanie + dt * k3)
    return sostoyanie + dt * (k1 + 2*k2 + 2*k3 + k4) / 6

def raschet_apotsentra(sostoyanie):
    sostoyanie = np.asarray(sostoyanie, dtype=float)
    if sostoyanie.ndim != 1 or len(sostoyanie) < 4 or not np.all(np.isfinite(sostoyanie[:4])):
        raise ValueError("Для апоцентра нужны конечные координаты и компоненты скорости")
    polozhenie, skorost = sostoyanie[:2], sostoyanie[2:4]
    r = np.linalg.norm(polozhenie)
    if not math.isfinite(r) or r <= 0:
        raise ValueError("Радиус состояния должен быть конечным и положительным")
    energiya = skorost @ skorost / 2 - MU / r
    if not math.isfinite(energiya) or energiya >= 0:
        raise ValueError("Апоцентр связанной орбиты существует только при отрицательной удельной энергии")
    ell = polozhenie[0]*skorost[1] - polozhenie[1]*skorost[0]
    a = -MU / (2 * energiya)
    e = math.sqrt(max(0., 1 + 2 * energiya * ell**2 / MU**2))
    return a * (1 + e) - R

def raschet_vyvedeniya(vremya_povorota=115., dt=DT):
    if not math.isfinite(dt) or dt <= 0:
        raise ValueError("Шаг dt должен быть конечным положительным числом")
    if not math.isfinite(vremya_povorota) or vremya_povorota <= 8:
        raise ValueError("Время завершения поворота turn должно быть больше 8 с")
    sostoyanie = np.array([R, 0., 0., 0., M0])
    t = 0.
    stroki = [(0., "Разгон", sostoyanie.copy())]
    while sostoyanie[4] > DRY + FLOW * dt:
        konets_shaga = shag_rk4(t, sostoyanie, dt, True, vremya_povorota)
        if raschet_apotsentra(konets_shaga) >= CUTOFF_APOAPSIS:
            niz, verh = 0., dt
            for _ in range(25):
                seredina = (niz + verh) / 2
                if raschet_apotsentra(shag_rk4(t, sostoyanie, seredina, True, vremya_povorota)) >= CUTOFF_APOAPSIS:
                    verh = seredina
                else:
                    niz = seredina
            sostoyanie = shag_rk4(t, sostoyanie, verh, True, vremya_povorota)
            t += verh
            stroki.append((t, "Отсечка", sostoyanie.copy()))
            break
        t += dt
        sostoyanie = konets_shaga
        stroki.append((t, "Разгон", sostoyanie.copy()))
        if np.linalg.norm(sostoyanie[:2]) < R - 1:
            raise ValueError("Разгон не обеспечил подъём")
    else:
        raise ValueError("Не достигнут заданный апоцентр")

    for _ in range(math.ceil(3000 / dt)):
        konets_shaga = shag_rk4(t, sostoyanie, dt, False, vremya_povorota)
        if konets_shaga[:2] @ konets_shaga[2:4] <= 0.:
            niz, verh = 0., dt
            for _ in range(25):
                seredina = (niz + verh) / 2
                otschet = shag_rk4(t, sostoyanie, seredina, False, vremya_povorota)
                if otschet[:2] @ otschet[2:4] <= 0:
                    verh = seredina
                else:
                    niz = seredina
            sostoyanie = shag_rk4(t, sostoyanie, verh, False, vremya_povorota)
            t += verh
            stroki.append((t, "Апоцентр", sostoyanie.copy()))
            break
        t += dt
        sostoyanie = konets_shaga
        stroki.append((t, "Пассивный подъём", sostoyanie.copy()))
    else:
        raise ValueError("Не найден апоцентр")
    polozhenie = sostoyanie[:2]
    r = np.linalg.norm(polozhenie)
    kasatelnaya = np.array([-polozhenie[1], polozhenie[0]]) / r
    krugovaya_skorost = math.sqrt(MU / r) * kasatelnaya
    dv = np.linalg.norm(krugovaya_skorost - sostoyanie[2:4])
    sostoyanie[4] *= math.exp(-dv / (ISP * G0))
    if sostoyanie[4] < DRY:
        raise ValueError("Запаса массы топлива недостаточно для циркуляризации")
    sostoyanie[2:4] = krugovaya_skorost
    stroki.append((t, "Круговая орбита", sostoyanie.copy()))
    return stroki, dv

def main(output_dir=REZULTATY):
    vyvod = papka_rezultatov(output_dir, "teoriya")
    stroki, dv = raschet_vyvedeniya()
    t = np.array([stroka[0] for stroka in stroki])
    sostoyaniya = np.array([stroka[2] for stroka in stroki])
    polozheniya, vektory = sostoyaniya[:, :2], sostoyaniya[:, 2:4]
    h = (np.linalg.norm(polozheniya, axis=1) - R) / 1000
    v = np.linalg.norm(vektory, axis=1) / 1000
    duga = R * np.arctan2(polozheniya[:, 1], polozheniya[:, 0]) / 1000
    with (vyvod / "vyvedenie_zemlya.csv").open("w", newline="", encoding="utf-8-sig") as fail:
        pisatel = csv.writer(fail)
        pisatel.writerow(["t_s", "phase", "x_m", "y_m", "altitude_km", "speed_km_s", "ground_arc_km", "mass_kg"])
        for i, (_, faza, sostoyanie) in enumerate(stroki):
            pisatel.writerow([t[i], faza, *sostoyanie[:2], h[i], v[i], duga[i], sostoyanie[4]])
    otsechka = next(i for i, (_, faza, _) in enumerate(stroki) if faza == "Отсечка")
    plt.rcParams.update({"font.family":"DejaVu Sans", "font.size":11})
    fig, axes = plt.subplots(1, 3, figsize=(12, 3.85), layout="constrained")
    for ax, x, y, zagolovok, podpis_x, podpis_y in [
        (axes[0], t, h, "Высота", "Время, с", "Высота, км"),
        (axes[1], t, v, "Скорость", "Время, с", "Скорость, км/с"),
        (axes[2], duga, h, "Траектория выведения", "Дальность по поверхности, км", "Высота, км"),
    ]:
        ax.plot(x[:otsechka+1], y[:otsechka+1], color="#116B8C", label="Тяга")
        ax.plot(x[otsechka:-1], y[otsechka:-1], color="#CA782A", label="Пассивный подъём")
        ax.scatter(x[-1], y[-1], color="#962E58", label="Круговая орбита", zorder=4)
        ax.set(title=zagolovok, xlabel=podpis_x, ylabel=podpis_y)
        ax.grid(alpha=.22)
    axes[1].plot(t[-2:], v[-2:], color="#962E58", ls=":", lw=2)
    axes[0].legend(fontsize=8, loc="lower right")
    fig.savefig(vyvod / "grafiki" / "vyvedenie_zemlya.png", dpi=210)
    plt.close(fig)
    print(f"cutoff={t[otsechka]:.2f}s h={h[otsechka]:.3f}km v={v[otsechka]:.3f}km/s; "
          f"orbit={t[-1]:.2f}s h={h[-1]:.3f}km v={v[-1]:.4f}km/s "
          f"dv={dv:.2f}m/s mass={sostoyaniya[-1,4]:.1f}kg")
    utochnennyi, _ = raschet_vyvedeniya(dt=DT / 2)
    print(f"dt/2: t={utochnennyi[-1][0]:.3f}s h={(np.linalg.norm(utochnennyi[-1][2][:2])-R)/1000:.5f}km")



# Совместимость с предыдущими версиями и ссылками. Новый код использует русские имена.
def acceleration(t, state, powered, turn):
    """Совместимое старое имя; используйте uskorenie."""
    return uskorenie(t, state, powered, turn)

def rk4(t, s, dt, powered, turn):
    """Совместимое старое имя; используйте shag_rk4."""
    return shag_rk4(t, s, dt, powered, turn)

def apoapsis(s):
    """Совместимое старое имя; используйте raschet_apotsentra."""
    return raschet_apotsentra(s)

def simulate(turn=115.0, dt=DT):
    """Совместимое старое имя; используйте raschet_vyvedeniya."""
    return raschet_vyvedeniya(turn, dt)

if __name__ == "__main__":
    parser_argumentov = argparse.ArgumentParser(description=__doc__)
    parser_argumentov.add_argument("--output-dir", type=Path, default=REZULTATY)
    main(parser_argumentov.parse_args().output_dir)
