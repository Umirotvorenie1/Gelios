"""Учебный расчёт выведения на орбиту Земли 200 км."""
import csv
import math
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

R, MU, G0 = 6_371_000., 3.986004418e14, 9.80665
CUTOFF_APOAPSIS, DT = 200_740., 0.25
M0, DRY, THRUST, ISP, CDA = 100_000., 7_000., 1_550_000., 385., 4.
RHO0, H = 1.225, 8500.
FLOW = THRUST / (ISP * G0)

def acceleration(t, state, powered, turn):
    pos, vel, mass = state[:2], state[2:4], state[4]
    r = np.linalg.norm(pos)
    radial = pos / r
    tangent = np.array([-radial[1], radial[0]])
    angle = math.radians(12. + 78. * max(0., min(1., (turn - t) / (turn - 8))))
    density = RHO0 * math.exp(-max(0., r - R) / H)
    drag = -0.5 * density * CDA * np.linalg.norm(vel) * vel
    thrust = THRUST * (math.sin(angle) * radial + math.cos(angle) * tangent) if powered else 0.
    acc = -MU / r**2 * radial + (thrust + drag) / mass
    return np.r_[vel, acc, -FLOW if powered else 0.]

def rk4(t, s, dt, powered, turn):
    def f(t0, s0):
        return acceleration(t0, s0, powered, turn)
    k1 = f(t, s)
    k2 = f(t + dt / 2, s + dt * k1 / 2)
    k3 = f(t + dt / 2, s + dt * k2 / 2)
    k4 = f(t + dt, s + dt * k3)
    return s + dt * (k1 + 2*k2 + 2*k3 + k4) / 6

def apoapsis(s):
    pos, vel = s[:2], s[2:4]
    energy = vel @ vel / 2 - MU / np.linalg.norm(pos)
    ell = pos[0]*vel[1] - pos[1]*vel[0]
    a = -MU / (2 * energy)
    e = math.sqrt(max(0., 1 + 2 * energy * ell**2 / MU**2))
    return a * (1 + e) - R

def simulate(turn=115., dt=DT):
    state = np.array([R, 0., 0., 0., M0])
    t = 0.
    rows = [(0., "Разгон", state.copy())]
    while state[4] > DRY + FLOW * dt:
        end = rk4(t, state, dt, True, turn)
        if apoapsis(end) >= CUTOFF_APOAPSIS:
            lo, hi = 0., dt
            for _ in range(25):
                mid = (lo + hi) / 2
                if apoapsis(rk4(t, state, mid, True, turn)) >= CUTOFF_APOAPSIS:
                    hi = mid
                else:
                    lo = mid
            state = rk4(t, state, hi, True, turn)
            t += hi
            rows.append((t, "Отсечка", state.copy()))
            break
        t += dt
        state = end
        rows.append((t, "Разгон", state.copy()))
        if np.linalg.norm(state[:2]) < R - 1:
            raise ValueError("Разгон не обеспечил подъём")
    else:
        raise ValueError("Не достигнут заданный апоцентр")

    for _ in range(math.ceil(3000 / dt)):
        end = rk4(t, state, dt, False, turn)
        if end[:2] @ end[2:4] <= 0.:
            lo, hi = 0., dt
            for _ in range(25):
                mid = (lo + hi) / 2
                sample = rk4(t, state, mid, False, turn)
                if sample[:2] @ sample[2:4] <= 0:
                    hi = mid
                else:
                    lo = mid
            t += hi
            state = sample
            rows.append((t, "Апоцентр", state.copy()))
            break
        t += dt
        state = end
        rows.append((t, "Пассивный подъём", state.copy()))
    else:
        raise ValueError("Не найден апоцентр")
    pos = state[:2]
    r = np.linalg.norm(pos)
    tangent = np.array([-pos[1], pos[0]]) / r
    circular_velocity = math.sqrt(MU / r) * tangent
    dv = np.linalg.norm(circular_velocity - state[2:4])
    state[4] *= math.exp(-dv / (ISP * G0))
    if state[4] < DRY:
        raise ValueError("Запаса массы топлива недостаточно для циркуляризации")
    state[2:4] = circular_velocity
    rows.append((t, "Круговая орбита", state.copy()))
    return rows, dv

def main():
    root = Path(__file__).resolve().parents[1]
    out = root / "Results"
    out.mkdir(exist_ok=True)
    (out / "figures").mkdir(exist_ok=True)
    rows, dv = simulate()
    t = np.array([row[0] for row in rows])
    states = np.array([row[2] for row in rows])
    positions, vectors = states[:, :2], states[:, 2:4]
    h = (np.linalg.norm(positions, axis=1) - R) / 1000
    v = np.linalg.norm(vectors, axis=1) / 1000
    arc = R * np.arctan2(positions[:, 1], positions[:, 0]) / 1000
    with (out / "earth_ascent.csv").open("w", newline="", encoding="utf-8-sig") as file:
        writer = csv.writer(file)
        writer.writerow(["t_s", "phase", "x_m", "y_m", "altitude_km", "speed_km_s", "ground_arc_km", "mass_kg"])
        for i, (_, phase, s) in enumerate(rows):
            writer.writerow([t[i], phase, *s[:2], h[i], v[i], arc[i], s[4]])
    cutoff = next(i for i, (_, phase, _) in enumerate(rows) if phase == "Отсечка")
    plt.rcParams.update({"font.family":"DejaVu Sans", "font.size":11})
    fig, axes = plt.subplots(1, 3, figsize=(12, 3.85), layout="constrained")
    for ax, x, y, title, xlabel, ylabel in [
        (axes[0], t, h, "Высота", "Время, с", "Высота, км"),
        (axes[1], t, v, "Скорость", "Время, с", "Скорость, км/с"),
        (axes[2], arc, h, "Траектория выведения", "Дальность по поверхности, км", "Высота, км"),
    ]:
        ax.plot(x[:cutoff+1], y[:cutoff+1], color="#116B8C", label="Тяга")
        ax.plot(x[cutoff:-1], y[cutoff:-1], color="#CA782A", label="Пассивный подъём")
        ax.scatter(x[-1], y[-1], color="#962E58", label="Круговая орбита", zorder=4)
        ax.set(title=title, xlabel=xlabel, ylabel=ylabel)
        ax.grid(alpha=.22)
    axes[1].plot(t[-2:], v[-2:], color="#962E58", ls=":", lw=2)
    axes[0].legend(fontsize=8, loc="lower right")
    fig.savefig(out / "figures" / "earth_ascent.png", dpi=210)
    print(f"cutoff={t[cutoff]:.2f}s h={h[cutoff]:.3f}km v={v[cutoff]:.3f}km/s; "
          f"orbit={t[-1]:.2f}s h={h[-1]:.3f}km v={v[-1]:.4f}km/s "
          f"dv={dv:.2f}m/s mass={states[-1,4]:.1f}kg")
    fine, _ = simulate(dt=DT / 2)
    print(f"dt/2: t={fine[-1][0]:.3f}s h={(np.linalg.norm(fine[-1][2][:2])-R)/1000:.5f}km")

if __name__ == "__main__":
    main()



