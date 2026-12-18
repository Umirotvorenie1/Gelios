"""Earth analytical Hohmann transfer and plots for the Gelios deck."""
from __future__ import annotations

import csv
import math
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from Model.gelios_orbit_model import BODIES, deorbit_dv, hohmann, altitude_km

OUT = ROOT / "Results" if (ROOT / "Results").is_dir() else ROOT / "outputs" / "Гелиос_проект" / "Results"
FIG = OUT / "figures"
FIG.mkdir(parents=True, exist_ok=True)
planet = BODIES["earth"]
MU, R_E = planet.mu_m3_s2, planet.radius_m
H1, H2, HP = 200_000.0, 800_000.0, 30_000.0
plan = hohmann(planet, H1, H2)
r1, r2 = plan.r1_m, plan.r2_m
a = (r1 + r2) / 2
e = (r2 - r1) / (r2 + r1)
vc1, vc2 = plan.v1_circular_m_s, plan.v2_circular_m_s
dv1, dv2 = plan.dv1_m_s, plan.dv2_m_s
transfer_s = plan.transfer_time_s
dv_return = deorbit_dv(planet, r2, HP)


def solve_kepler(mean_anomaly: float) -> float:
    E = mean_anomaly
    for _ in range(20):
        delta = (E - e * math.sin(E) - mean_anomaly) / (1 - e * math.cos(E))
        E -= delta
        if abs(delta) < 1e-13:
            break
    return E


times = np.linspace(0, transfer_s, 601)
mean = math.pi * times / transfer_s
eccentric = np.array([solve_kepler(float(M)) for M in mean])
radii = a * (1 - e * np.cos(eccentric))
altitudes_km = (radii - R_E) / 1000
speeds = np.sqrt(MU * (2 / radii - 1 / a))
vt1, vt2 = speeds[0], speeds[-1]

plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10})
plt.rcParams["axes.unicode_minus"] = False
fig, axs = plt.subplots(1, 2, figsize=(12, 4.6))
axs[0].plot(times / 60, altitudes_km, color="#176b87", lw=2.4)
axs[0].axhline(200, color="#d58b2a", ls="--", lw=1.3, label="Круговая орбита 200 км")
axs[0].axhline(800, color="#a84e46", ls="--", lw=1.3, label="Круговая орбита 800 км")
axs[0].set(title="Высота на переходном эллипсе", xlabel="Время от первого импульса, мин", ylabel="Высота над Землёй, км")
axs[0].legend(frameon=False, fontsize=8); axs[0].grid(alpha=.25)
axs[1].plot(times / 60, speeds, color="#cf792b", lw=2.4)
axs[1].scatter([0, transfer_s / 60], [vt1, vt2], color="#a84e46", zorder=3)
axs[1].annotate(f"{vt1:.1f} м/с", (0, vt1), xytext=(3, vt1 + 8), fontsize=8)
axs[1].annotate(f"{vt2:.1f} м/с", (transfer_s / 60, vt2), xytext=(transfer_s / 60 - 9, vt2 + 8), fontsize=8)
axs[1].set(title="Орбитальная скорость (vis-viva)", xlabel="Время от первого импульса, мин", ylabel="Скорость, м/с")
axs[1].grid(alpha=.25)
fig.suptitle(f"Расчётный эксперимент «Гелиос»: Земля, 200→800 км; t = {transfer_s/60:.2f} мин", fontsize=13)
fig.tight_layout()
fig.savefig(FIG / "earth_transfer_curves.png", dpi=220, bbox_inches="tight")
plt.close(fig)

# Position along the half-ellipse from periapsis to apoapsis.
theta = np.arctan2(np.sqrt(1 - e * e) * np.sin(eccentric), np.cos(eccentric) - e)
x = radii * np.cos(theta) / 1000
y = radii * np.sin(theta) / 1000
phi = np.linspace(0, 2 * math.pi, 700)
fig, ax = plt.subplots(figsize=(7.1, 5.2))
earth = plt.Circle((0, 0), R_E / 1000, facecolor="#d8edf4", edgecolor="#2f718e", alpha=.48, lw=1.5, label="Земля")
ax.add_patch(earth)
ax.plot(r1 * np.cos(phi) / 1000, r1 * np.sin(phi) / 1000, ls="--", color="#4c8d70", label="Опорная орбита 200 км")
ax.plot(r2 * np.cos(phi) / 1000, r2 * np.sin(phi) / 1000, ls="--", color="#d29a3d", label="Целевая орбита 800 км")
ax.plot(x, y, lw=2.6, color="#b34b43", label="Переходный полуэллипс")
ax.scatter([r1 / 1000, -r2 / 1000], [0, 0], color="#1c2730", zorder=4)
ax.annotate("Δv₁", (r1 / 1000, 0), xytext=(r1 / 1000 + 500, -350), arrowprops={"arrowstyle": "->"})
ax.annotate("Δv₂", (-r2 / 1000, 0), xytext=(-r2 / 1000 - 480, 350), arrowprops={"arrowstyle": "->"})
ax.set_aspect("equal", adjustable="box")
ax.set(xlabel="x, км от центра Земли", ylabel="y, км от центра Земли", title="Геометрия расчётного перехода Гомана")
ax.grid(alpha=.22); ax.legend(loc="upper right", fontsize=8, frameon=True)
fig.tight_layout(); fig.savefig(FIG / "earth_transfer_trajectory.png", dpi=220, bbox_inches="tight"); plt.close(fig)

def read_csv(path: Path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))

telemetry = ROOT / "Results" / "telemetria_213607.csv"
if not telemetry.is_file():
    telemetry = ROOT / "work" / "varct-final-reference" / "telemetria_213607.csv"
flight = read_csv(telemetry)
fig, ax = plt.subplots(figsize=(10.4, 4.6))
segments = {}
for row in flight:
    segments.setdefault(row["stage"], []).append(row)
burn1 = segments["Первый импульс Гомана"]
burn2 = segments["Второй импульс Гомана"]

def recorded_delta_v(burn):
    t = np.array([float(row["t_s"]) for row in burn])
    acc = np.array([float(row["thrust_N"]) / float(row["mass_kg"]) for row in burn])
    return float(np.sum(np.diff(t) * (acc[1:] + acc[:-1]) / 2))

ksp_dv1, ksp_dv2 = map(recorded_delta_v, (burn1, burn2))
ksp_time = float(burn2[0]["t_s"]) - float(burn1[-1]["t_s"])
# Сопоставляем только оценки одного опыта с расчётом для того же тела.
kerbin = hohmann(BODIES["kerbin"], H1, H2)
import re
console = (OUT / "Консоль_213607.txt").read_text(encoding="utf-8-sig")

def estimate(stage):
    block = console.split("Манёвр: " + stage, 1)[1].split("Манёвр:", 1)[0]
    return float(re.search(r"израсходованный .*?: ([0-9.,]+) м/с", block)[1].replace(",", "."))

c1 = estimate("Первый импульс Гомана")
c2 = estimate("Второй импульс Гомана")
with (OUT / "earth_ksp_comparison.csv").open("w", encoding="utf-8-sig", newline="") as file:
    w = csv.writer(file, delimiter=";")
    w.writerow(["Тело", "Источник", "I, м/с", "II, м/с", "Сумма, м/с", "Время, мин", "Смысл"])
    def line(body, source, first, second, minutes, meaning, digits=3):
        def number(x, places):
            return f"{x:.{places}f}".replace(".", ",")
        w.writerow([body, source, number(first, digits), number(second, digits),
                    number(first + second, digits), number(minutes, 3) if minutes else "", meaning])
    line("Земля", "Расчёт", dv1, dv2, transfer_s / 60, "Отдельный учебный пример")
    line("Кербин", "Расчёт", kerbin.dv1_m_s, kerbin.dv2_m_s,
         kerbin.transfer_time_s / 60, "Мгновенные импульсы и половина периода")
    line("Кербин", "Консоль 213607", c1, c2, None, "Оценки по тяге в том же запуске", 1)
    windows = []
    for burn in (burn1, burn2):
        a0, a1 = burn[0], burn[-1]
        windows.append(f"{a0['t_s']}–{a1['t_s']} с ({float(a0['thrust_N'])/1000:g} и "
                       f"{float(a1['thrust_N'])/1000:g} кН на границах)".replace(".", ","))
    line("Кербин", "CSV 213607", ksp_dv1, ksp_dv2, ksp_time / 60,
         "Только интеграл T/m в окнах " + " и ".join(windows)
         + ". Время между концом первого окна и началом второго. Полный вклад тяги неизвестен.")

for stage, rows in segments.items():
    t = np.array([float(z["t_s"]) for z in rows]) / 60
    h = np.array([float(z["altitude_m"]) for z in rows]) / 1000
    ax.plot(t, h, lw=1.2, marker=".", ms=3, label=stage)
ax.set(title="Высота по телеметрии успешного полёта KSP", xlabel="Время миссии по CSV, мин", ylabel="Высота, км")
ax.grid(alpha=.25); ax.legend(ncol=3, fontsize=7, frameon=False, loc="upper center", bbox_to_anchor=(.5, -.18))
fig.tight_layout(); fig.savefig(FIG / "ksp_mission_profile.png", dpi=220, bbox_inches="tight"); plt.close(fig)

fig, ax = plt.subplots(figsize=(9.6, 4.3))
labels = ["Циркуляризация", "Второй разгон"]
targets = [(200, 200), (800, 800)]
measured = []
height_pairs = []
for stage in ("Циркуляризация 200 км", "Второй импульс Гомана"):
    last = segments[stage][-1]
    height_pairs.append(altitude_km(last["apoapsis_m"]) + " × " + altitude_km(last["periapsis_m"]) + " км")
    measured.append((float(last["apoapsis_m"]) / 1000, float(last["periapsis_m"]) / 1000))
for i, (lab, target, actual) in enumerate(zip(labels, targets, measured)):
    y = 1 - i
    ax.plot(target, [y, y], marker="|", ms=22, mew=2.2, color="#d38b2b", label="расчётная цель" if i == 0 else None)
    ax.plot(actual, [y, y], marker="o", ms=7, color="#267d9d", label="последняя строка CSV этапа" if i == 0 else None)
    ax.text(actual[0], y + .14, height_pairs[i].replace(".", ","), fontsize=10)
ax.set_ylim(-.35, 1.4)
ax.set_yticks([1, 0], labels); ax.set_xlim(150, 1040); ax.set_xlabel("Высота апоцентра / перицентра, км")
ax.set_title("Цели и последние отсчёты под тягой (апоцентр × перицентр)")
ax.grid(axis="x", alpha=.25); ax.legend(frameon=False, loc="center right")
fig.tight_layout(); fig.savefig(FIG / "ksp_orbits.png", dpi=220, bbox_inches="tight"); plt.close(fig)

entry = [r for r in flight if r["stage"] in ("Пассивный вход", "Посадка")]
fig, axs = plt.subplots(1, 2, figsize=(10.2, 4.1))
ascent = segments["Выведение"]
for ax, rows, title in [(axs[0], ascent, "Выведение"), (axs[1], entry, "Возвращение")]:
    hq = np.array([float(r["altitude_m"]) for r in rows]) / 1000
    q = np.array([float(r["dynamic_pressure_pa"]) for r in rows]) / 1000
    ax.plot(hq, q, color="#247d9b" if title == "Выведение" else "#cf792b", lw=1.6)
    imax = int(np.argmax(q))
    ax.scatter([hq[imax]], [q[imax]], color="#ad4942", zorder=3)
    ax.set(title=title, xlabel="Высота, км", ylabel="Динамическое давление Q, кПа")
    ax.grid(alpha=.22)
fig.suptitle("Аэродинамическая нагрузка по телеметрии KSP")
fig.tight_layout(); fig.savefig(FIG / "ksp_dynamic_pressure.png", dpi=220, bbox_inches="tight"); plt.close(fig)

fig, ax = plt.subplots(figsize=(10, 4.4))
t = np.array([float(r["t_s"]) for r in entry])
h = np.array([float(r["altitude_m"]) for r in entry]) / 1000
v = np.array([float(r["surface_speed_ms"]) for r in entry])
ax.plot(t, h, color="#216b86", lw=2, label="высота, км")
ax.set(xlabel="Время миссии, с", ylabel="Высота, км", title="Атмосферный вход и снижение по записи KSP")
ax2 = ax.twinx(); ax2.plot(t, v, color="#cf792b", lw=1.8, label="скорость, м/с"); ax2.set_ylabel("Скорость, м/с")
for match, title, color in [(next(r for r in entry if "deployed" in r["parachute_states"] and "semi_deployed" not in r["parachute_states"]), "первый deployed", "#398b69")]:
    tm = float(match["t_s"]); hm = float(match["altitude_m"]) / 1000
    ax.axvline(tm, color=color, ls="--", lw=1.2); ax.annotate(f"{title}: {hm:.3f} км".replace(".", ","), (tm, hm), xytext=(tm - 40, hm + 22), arrowprops={"arrowstyle":"->"}, fontsize=8)
ax.grid(alpha=.22)
fig.tight_layout(); fig.savefig(FIG / "ksp_entry_parachute.png", dpi=220, bbox_inches="tight"); plt.close(fig)

with (OUT / "earth_hohmann_results.csv").open("w", encoding="utf-8-sig", newline="") as f:
    w = csv.writer(f); w.writerow(["Показатель", "Значение", "Единица"])
    w.writerows([
        ["Радиус Земли", R_E, "м"], ["Гравитационный параметр Земли", MU, "м³/с²"],
        ["Круговая скорость на 200 км", vc1, "м/с"], ["Круговая скорость на 800 км", vc2, "м/с"],
        ["Импульс первого перехода", dv1, "м/с"], ["Импульс второго перехода", dv2, "м/с"],
        ["Суммарный импульс перехода", dv1 + dv2, "м/с"], ["Время перехода", transfer_s, "с"],
        ["Импульс схода к перицентру 30 км", dv_return, "м/с"],
    ])
print(f"Earth: dv1={dv1:.3f} m/s; dv2={dv2:.3f} m/s; total={dv1+dv2:.3f} m/s; t={transfer_s/60:.3f} min; return={dv_return:.3f} m/s")
