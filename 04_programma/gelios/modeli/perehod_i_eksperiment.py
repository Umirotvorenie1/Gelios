"""Теоретический переход и анализ ранее записанного игрового эксперимента.
Импорт не читает данные, не записывает файлы и не запускает игру.
"""
from __future__ import annotations

import argparse
import csv
import math
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

from .model_orbity import PLANETY, raschet_shoda, raschet_perehoda, vysota_km
from ..dannye_gelios import delta_v_iz_konsoli, chitat_telemetriyu, ryady_s_probelami
from ..puti import REZULTATY, ISHODNYI_CSV, KONSOL, papka_rezultatov, sohranit_nabor
from ..proishozhdenie import SHA_TELEMETRII_213607, SHA_KONSOLI_213607, proverit_istochnik_213607

H1, H2, HP = 200_000.0, 800_000.0, 30_000.0


def reshit_uravnenie_keplera(srednyaya_anomaliya: float, e: float) -> float:
    E = srednyaya_anomaliya
    for _ in range(20):
        raznost = (E - e * math.sin(E) - srednyaya_anomaliya) / (1 - e * math.cos(E))
        E -= raznost
        if abs(raznost) < 1e-13:
            break
    return E


def rezultaty_teorii(papka_vyvoda=REZULTATY):
    vyvod = papka_rezultatov(papka_vyvoda, "teoriya")
    FIG = vyvod / "grafiki"
    planeta = PLANETY["earth"]
    MU, R_E = planeta.mu_m3_s2, planeta.radius_m
    plan = raschet_perehoda(planeta, H1, H2)
    r1, r2 = plan.r1_m, plan.r2_m
    a = (r1 + r2) / 2
    e = (r2 - r1) / (r2 + r1)
    vc1, vc2 = plan.v1_circular_m_s, plan.v2_circular_m_s
    dv1, dv2 = plan.dv1_m_s, plan.dv2_m_s
    vremya_perehoda_s = plan.transfer_time_s
    dv_return = raschet_shoda(planeta, r2, HP)
    vremena = np.linspace(0, vremya_perehoda_s, 601)
    srednyaya_anomaliya = math.pi * vremena / vremya_perehoda_s
    eks_anomalii = np.array([reshit_uravnenie_keplera(float(M), e) for M in srednyaya_anomaliya])
    radiusy = a * (1 - e * np.cos(eks_anomalii))
    vysoty_km = (radiusy - R_E) / 1000
    skorosti = np.sqrt(MU * (2 / radiusy - 1 / a))
    vt1, vt2 = skorosti[0], skorosti[-1]

    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10})
    plt.rcParams["axes.unicode_minus"] = False
    fig, axs = plt.subplots(1, 2, figsize=(12, 4.6))
    axs[0].plot(vremena / 60, vysoty_km, color="#176b87", lw=2.4)
    axs[0].axhline(200, color="#d58b2a", ls="--", lw=1.3, label="Круговая орбита 200 км")
    axs[0].axhline(800, color="#a84e46", ls="--", lw=1.3, label="Круговая орбита 800 км")
    axs[0].set(title="Высота на переходном эллипсе", xlabel="Время от первого импульса, мин", ylabel="Высота над Землёй, км")
    axs[0].legend(frameon=False, fontsize=8); axs[0].grid(alpha=.25)
    axs[1].plot(vremena / 60, skorosti, color="#cf792b", lw=2.4)
    axs[1].scatter([0, vremya_perehoda_s / 60], [vt1, vt2], color="#a84e46", zorder=3)
    axs[1].annotate(f"{vt1:.1f} м/с", (0, vt1), xytext=(3, vt1 + 8), fontsize=8)
    axs[1].annotate(f"{vt2:.1f} м/с", (vremya_perehoda_s / 60, vt2), xytext=(vremya_perehoda_s / 60 - 9, vt2 + 8), fontsize=8)
    axs[1].set(title="Орбитальная скорость (vis-viva)", xlabel="Время от первого импульса, мин", ylabel="Скорость, м/с")
    axs[1].grid(alpha=.25)
    fig.suptitle(f"Расчётный эксперимент «Гелиос»: Земля, 200→800 км; t = {vremya_perehoda_s/60:.2f} мин", fontsize=13)
    fig.tight_layout()
    fig.savefig(FIG / "parametry_perehoda_zemlya.png", dpi=220, bbox_inches="tight")
    plt.close(fig)

    # Положение вдоль полуэллипса от перицентра до апоцентра.
    theta = np.arctan2(np.sqrt(1 - e * e) * np.sin(eks_anomalii), np.cos(eks_anomalii) - e)
    x = radiusy * np.cos(theta) / 1000
    y = radiusy * np.sin(theta) / 1000
    phi = np.linspace(0, 2 * math.pi, 700)
    fig, ax = plt.subplots(figsize=(7.1, 5.2))
    earth = plt.Circle((0, 0), R_E / 1000, facecolor="#d8edf4", edgecolor="#2f718e", alpha=.48, lw=1.5, label="Земля")
    ax.add_patch(earth)
    ax.plot(r1 * np.cos(phi) / 1000, r1 * np.sin(phi) / 1000, ls="--", color="#4c8d70", label="Опорная орбита 200 км")
    ax.plot(r2 * np.cos(phi) / 1000, r2 * np.sin(phi) / 1000, ls="--", color="#d29a3d", label="Целевая орбита 800 км")
    ax.plot(x, y, lw=2.6, color="#b34b43", label="Переходный полуэллипс")
    ax.scatter([r1 / 1000, -r2 / 1000], [0, 0], color="#1c2730", zorder=4)
    ax.annotate("Точка 1", (r1 / 1000, 0), xytext=(r1 / 1000 + 500, -350), arrowprops={"arrowstyle": "->"})
    ax.annotate("Точка 2", (-r2 / 1000, 0), xytext=(-r2 / 1000 - 480, 350), arrowprops={"arrowstyle": "->"})
    ax.set_aspect("equal", adjustable="box")
    ax.set(xlabel="x, км от центра Земли", ylabel="y, км от центра Земли", title="Геометрия расчётного перехода Гомана")
    ax.grid(alpha=.22); ax.legend(loc="upper right", fontsize=8, frameon=True)
    fig.tight_layout(); fig.savefig(FIG / "traektoriya_perehoda_zemlya.png", dpi=220, bbox_inches="tight"); plt.close(fig)

    with (vyvod / "raschet_perehoda_zemlya.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f); w.writerow(["Показатель", "Значение", "Единица"])
        w.writerows([
            ["Радиус Земли", R_E, "м"], ["Гравитационный параметр Земли", MU, "м³/с²"],
            ["Круговая скорость на 200 км", vc1, "м/с"], ["Круговая скорость на 800 км", vc2, "м/с"],
            ["Импульс первого перехода", dv1, "м/с"], ["Импульс второго перехода", dv2, "м/с"],
            ["Суммарный импульс перехода", dv1 + dv2, "м/с"], ["Время перехода", vremya_perehoda_s, "с"],
            ["Импульс схода к перицентру 30 км", dv_return, "м/с"],
        ])
    print(f"Earth: dv1={dv1:.3f} m/s; dv2={dv2:.3f} m/s; total={dv1+dv2:.3f} m/s; t={vremya_perehoda_s/60:.3f} min; return={dv_return:.3f} m/s")


def delta_v_po_zapisi(razgon):
    t = np.array([float(stroka["t_s"]) for stroka in razgon])
    massa = np.array([float(stroka["mass_kg"]) for stroka in razgon])
    tyaga = np.array([float(stroka["thrust_N"]) for stroka in razgon])
    if np.any(~np.isfinite(massa)) or np.any(massa <= 0) or np.any(~np.isfinite(tyaga)) or np.any(tyaga < 0):
        raise ValueError("Некорректная масса или тяга в окне измерений")
    uskorenie_vektor = tyaga / massa
    if len(t) < 2 or not np.all(np.isfinite(t)) or not np.all(np.isfinite(uskorenie_vektor)) or not np.all((np.diff(t) > 0) & (np.diff(t) <= 1)):
        raise ValueError("Разрыв или неверные значения внутри окна тяги. Проверьте телеметрию.")
    return float(np.sum(np.diff(t) * (uskorenie_vektor[1:] + uskorenie_vektor[:-1]) / 2))


def analiz_ksp(papka_vyvoda=REZULTATY, telemetriya=ISHODNYI_CSV, put_k_konsoli=KONSOL):
    """Анализ единственного архивного полёта 213607; не выполняет новую миссию."""
    polet = chitat_telemetriyu(telemetriya, ("stage", "t_s", "altitude_m", "mass_kg", "thrust_N",
                                      "apoapsis_m", "periapsis_m", "surface_speed_ms",
                                      "dynamic_pressure_pa", "parachute_states"))
    konsol = Path(put_k_konsoli).read_text(encoding="utf-8-sig")
    segmenty = {}
    for stroka in polet:
        segmenty.setdefault(stroka["stage"], []).append(stroka)
    obyazatelnye_etapy = ("Выведение", "Циркуляризация 200 км", "Первый импульс Гомана",
                       "Второй импульс Гомана", "Пассивный вход", "Посадка")
    otsutstvuyut = set(obyazatelnye_etapy) - set(segmenty)
    if otsutstvuyut:
        raise ValueError("В телеметрии отсутствуют этапы: " + ", ".join(sorted(otsutstvuyut)))
    razgon1 = segmenty["Первый импульс Гомана"]
    razgon2 = segmenty["Второй импульс Гомана"]
    earth = raschet_perehoda(PLANETY["earth"], H1, H2)
    dv1, dv2, vremya_perehoda_s = earth.dv1_m_s, earth.dv2_m_s, earth.transfer_time_s
    c1 = delta_v_iz_konsoli("Первый импульс Гомана", konsol)
    c2 = delta_v_iz_konsoli("Второй импульс Гомана", konsol)
    poryadok = list(dict.fromkeys(stroka["stage"] for stroka in polet))
    ozhidaemye_etapy = ["Выведение", "Циркуляризация 200 км", "Первый импульс Гомана",
                       "Второй импульс Гомана", "Торможение для возвращения",
                       "После сброса Terrier", "Пассивный вход", "Посадка"]
    # Исторический опыт имеет известную последовательность этапов; произвольные
    # источники не подкладываются в опубликованную сводку этого опыта.
    perehody = [polet[0]["stage"]] + [b["stage"] for a, b in zip(polet, polet[1:]) if a["stage"] != b["stage"]]
    if poryadok != ozhidaemye_etapy or perehody != poryadok:
        raise ValueError("Нарушена хронология этапов архивного опыта 213607")
    proverit_istochnik_213607(telemetriya, SHA_TELEMETRII_213607, "телеметрия")
    proverit_istochnik_213607(put_k_konsoli, SHA_KONSOLI_213607, "консоль")
    with sohranit_nabor(papka_vyvoda) as vremennaya:
        _sformirovat_ksp(vremennaya, polet, segmenty, razgon1, razgon2, dv1, dv2, vremya_perehoda_s, c1, c2)


def _sformirovat_ksp(papka_vyvoda, polet, segmenty, razgon1, razgon2, dv1, dv2, vremya_perehoda_s, c1, c2):
    vyvod = papka_rezultatov(papka_vyvoda, "sravnenie")
    FIG = papka_rezultatov(papka_vyvoda, "eksperiment") / "grafiki"
    delta_v1_ksp, delta_v2_ksp = map(delta_v_po_zapisi, (razgon1, razgon2))
    vremya_ksp = float(razgon2[0]["t_s"]) - float(razgon1[-1]["t_s"])
    if not math.isfinite(vremya_ksp) or vremya_ksp <= 0:
        raise ValueError("Нарушена хронология между окнами двигателей")
    # Сопоставляем только оценки одного опыта с расчётом для того же тела.
    kerbin = raschet_perehoda(PLANETY["kerbin"], H1, H2)
    with (vyvod / "sravnenie_rascheta_i_ksp.csv").open("w", encoding="utf-8-sig", newline="") as fail:
        w = csv.writer(fail, delimiter=";")
        w.writerow(["Тело", "Источник", "I, м/с", "II, м/с", "Сумма, м/с", "Время, мин", "Смысл"])
        def stroka_vyvoda(planeta, istochnik, pervoe, vtoroe, minuty, smysl, znaki=3):
            def format_chisla(x, znaki):
                return f"{x:.{znaki}f}".replace(".", ",")
            w.writerow([planeta, istochnik, format_chisla(pervoe, znaki), format_chisla(vtoroe, znaki),
                        format_chisla(pervoe + vtoroe, znaki), format_chisla(minuty, 3) if minuty else "", smysl])
        stroka_vyvoda("Земля", "Расчёт", dv1, dv2, vremya_perehoda_s / 60, "Основной расчет земной миссии")
        stroka_vyvoda("Кербин", "Расчёт", kerbin.dv1_m_s, kerbin.dv2_m_s,
             kerbin.transfer_time_s / 60, "Мгновенные импульсы и половина периода")
        stroka_vyvoda("Кербин", "Консоль 213607", c1, c2, None, "Оценки по тяге в том же запуске", 1)
        okna = []
        for razgon in (razgon1, razgon2):
            a0, a1 = razgon[0], razgon[-1]
            okna.append(f"{a0['t_s']}–{a1['t_s']} с ({float(a0['thrust_N'])/1000:g} и "
                           f"{float(a1['thrust_N'])/1000:g} кН на границах)".replace(".", ","))
        stroka_vyvoda("Кербин", "CSV 213607", delta_v1_ksp, delta_v2_ksp, vremya_ksp / 60,
             "Только интеграл T/m в окнах " + " и ".join(okna)
             + ". Время между концом первого окна и началом второго. Полный вклад тяги неизвестен.")

    fig, ax = plt.subplots(figsize=(10.4, 4.6))
    # Не соединяем точки выведения через пропуск 116,66–121,00 с.
    for etap, stroki in segmenty.items():
        # Только для выведения известен обычный шаг ~0,1 с; для других фаз
        # показываем отдельные наблюдения без предположения о частоте записи.
        t, h = ryady_s_probelami(stroki, ("t_s", "altitude_m"), maks_probel_s=1 if etap == "Выведение" else None)
        ax.plot(np.array(t) / 60, np.array(h) / 1000, lw=1.2,
                linestyle="-" if etap == "Выведение" else "none", marker=".", ms=3, label=etap)
    ax.set(title="Высота по телеметрии успешного полёта KSP", xlabel="Время миссии по CSV, мин", ylabel="Высота, км")
    ax.grid(alpha=.25); ax.legend(ncol=3, fontsize=7, frameon=False, loc="upper center", bbox_to_anchor=(.5, -.18))
    fig.tight_layout(); fig.savefig(FIG / "profil_missii_ksp.png", dpi=220, bbox_inches="tight"); plt.close(fig)

    fig, ax = plt.subplots(figsize=(9.6, 4.3))
    podpisi = ["Циркуляризация", "Второй разгон"]
    tseli = [(200, 200), (800, 800)]
    izmerennye = []
    pary_vysot = []
    for etap in ("Циркуляризация 200 км", "Второй импульс Гомана"):
        poslednii = segmenty[etap][-1]
        pary_vysot.append(vysota_km(poslednii["apoapsis_m"]) + " × " + vysota_km(poslednii["periapsis_m"]) + " км")
        izmerennye.append((float(poslednii["apoapsis_m"]) / 1000, float(poslednii["periapsis_m"]) / 1000))
    for i, (lab, tsel, fakt) in enumerate(zip(podpisi, tseli, izmerennye)):
        y = 1 - i
        ax.plot(tsel, [y, y], marker="|", ms=22, mew=2.2, color="#d38b2b", label="расчётная цель" if i == 0 else None)
        ax.plot(fakt, [y, y], marker="o", ms=7, color="#267d9d", label="последняя строка CSV этапа" if i == 0 else None)
        ax.text(fakt[0], y + .14, pary_vysot[i].replace(".", ","), fontsize=10)
    ax.set_ylim(-.35, 1.4)
    ax.set_yticks([1, 0], podpisi); ax.set_xlim(150, 1040); ax.set_xlabel("Высота апоцентра / перицентра, км")
    ax.set_title("Цели и последние отсчёты под тягой (апоцентр × перицентр)")
    ax.grid(axis="x", alpha=.25); ax.legend(frameon=False, loc="center right")
    fig.tight_layout(); fig.savefig(FIG / "orbity_ksp.png", dpi=220, bbox_inches="tight"); plt.close(fig)

    # Все сохранённые наблюдения атмосферного возвращения, включая три записи
    # сразу после отделения Terrier. Торможение на высокой орбите не входит.
    etapy_vozvrata = ("После сброса Terrier", "Пассивный вход", "Посадка")
    vozvrashchenie = [r for r in polet if r["stage"] in etapy_vozvrata]
    fig, axs = plt.subplots(1, 2, figsize=(10.2, 4.5))
    vyvedenie = segmenty["Выведение"]
    for ax, stroki, zagolovok in [(axs[0], vyvedenie, "Выведение"),
                                 (axs[1], vozvrashchenie, "После сброса Terrier,\nпассивный вход и посадка")]:
        hq = np.array([float(r["altitude_m"]) for r in stroki]) / 1000
        q = np.array([float(r["dynamic_pressure_pa"]) for r in stroki]) / 1000
        nachalo = zagolovok == "Выведение"
        if nachalo:
            hq, q = map(np.array, ryady_s_probelami(stroki, ("altitude_m", "dynamic_pressure_pa")))
            hq, q = hq / 1000, q / 1000
        # Для редких записей возвращения показываем точки, а не непрерывную кривую.
        ax.plot(hq, q, color="#247d9b" if nachalo else "#cf792b", lw=1.6,
                linestyle="-" if nachalo else "none", marker=None if nachalo else ".", ms=4)
        indeks_max = int(np.nanargmax(q))
        podpis_max = "Макс. отсчёт: " + f"{q[indeks_max]:.4f}".replace(".", ",") + " кПа"
        ax.scatter([hq[indeks_max]], [q[indeks_max]], color="#ad4942", zorder=3, label=podpis_max)
        ax.set(title=zagolovok, xlabel="Высота, км", ylabel="Динамическое давление Q, кПа")
        ax.grid(alpha=.22); ax.legend(frameon=False, loc="upper right", fontsize=8)
    fig.suptitle("Динамическое давление по сохранённой телеметрии KSP\nМаксимумы определены только по показанным отсчётам")
    fig.tight_layout(); fig.savefig(FIG / "dinamicheskoe_davlenie_ksp.png", dpi=220, bbox_inches="tight"); plt.close(fig)

    fig, ax = plt.subplots(figsize=(10.6, 4.7))
    t = np.array([float(r["t_s"]) for r in vozvrashchenie])
    h = np.array([float(r["altitude_m"]) for r in vozvrashchenie]) / 1000
    v = np.array([float(r["surface_speed_ms"]) for r in vozvrashchenie])
    ax.plot(t, h, color="#216b86", linestyle="none", marker=".", ms=5, label="высота, км")
    ax.set(xlabel="Время миссии, с", ylabel="Высота, км",
           title="После сброса Terrier, пассивный вход и посадка: сохранённые отсчёты KSP")
    ax.set_ylabel("Высота, км", color="#216b86")
    ax2 = ax.twinx()
    ax2.plot(t, v, color="#cf792b", linestyle="none", marker=".", ms=5)
    ax2.set_ylabel("Скорость относительно поверхности, м/с", color="#cf792b")
    for sostoyanie, zagolovok, color, smeshchenie in [
            (".semi_deployed", "Первый отсчёт\nчастичного раскрытия", "#585858", (9, 18)),
            (".deployed", "Первый отсчёт\nполного раскрытия", "#398b69", (12, 12))]:
        sovpadenie = next((r for r in vozvrashchenie if r["parachute_states"].endswith(sostoyanie)), None)
        if sovpadenie is None:
            raise ValueError(f"Нет отсчёта состояния парашюта {sostoyanie}")
        tm = float(sovpadenie["t_s"]); hm = float(sovpadenie["altitude_m"]) / 1000
        ax.axvline(tm, color=color, ls="--", lw=1.2)
        ax.annotate(f"{zagolovok}\n{hm:.3f} км".replace(".", ","), (tm, hm),
                    xytext=(tm + smeshchenie[0], hm + smeshchenie[1]),
                    arrowprops={"arrowstyle":"->"}, fontsize=8, color=color)
    ax.grid(alpha=.22)
    fig.tight_layout(); fig.savefig(FIG / "vhod_i_parashyut_ksp.png", dpi=220, bbox_inches="tight"); plt.close(fig)



# Совместимость с предыдущими версиями и ссылками. Новый код использует русские имена.
def solve_kepler(mean_anomaly, e):
    """Совместимое старое имя; используйте reshit_uravnenie_keplera."""
    return reshit_uravnenie_keplera(mean_anomaly, e)

def theory_results(output_dir=REZULTATY):
    """Совместимое старое имя; используйте rezultaty_teorii."""
    return rezultaty_teorii(output_dir)

def recorded_delta_v(burn):
    """Совместимое старое имя; используйте delta_v_po_zapisi."""
    return delta_v_po_zapisi(burn)

def ksp_analysis(output_dir=REZULTATY, telemetry=ISHODNYI_CSV, console_path=KONSOL):
    """Совместимое старое имя; используйте analiz_ksp."""
    return analiz_ksp(output_dir, telemetry, console_path)

if __name__ == "__main__":
    parser_argumentov = argparse.ArgumentParser(description=__doc__)
    parser_argumentov.add_argument("--mode", choices=("theory", "ksp"), default="theory")
    parser_argumentov.add_argument("--output-dir", type=Path, default=REZULTATY)
    parser_argumentov.add_argument("--telemetry", type=Path, default=ISHODNYI_CSV)
    parser_argumentov.add_argument("--console", type=Path, default=KONSOL)
    argumenty = parser_argumentov.parse_args()
    if argumenty.mode == "theory":
        rezultaty_teorii(argumenty.output_dir)
    else:
        analiz_ksp(argumenty.output_dir, argumenty.telemetry, argumenty.console)
