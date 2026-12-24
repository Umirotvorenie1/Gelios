#!/usr/bin/env python3
"""Контроль учебного орбитального расчёта и архивных данных KSP.

Только стандартная библиотека Python; без импорта основных моделей проекта,
без игры и без записи файлов. Численный подъём Земли этот листинг не решает.
"""

import argparse
import csv
import math
from pathlib import Path
import re


# Исходные параметры именно учебной задачи; радиусы и высоты в метрах.
PLANETY = (("Земля", 3.986004418e14, 6_371_000),
           ("Кербин", 3.5316e12, 600_000))
ETAPY = ("Первый импульс Гомана", "Второй импульс Гомана")


def proverit(uslovie, soobshchenie):
    if not uslovie:
        raise ValueError(soobshchenie)


def integral_simpsona(f, n=4000):
    """Квадратура по истинной аномалии от нуля до π."""
    proverit(n > 0 and n % 2 == 0, "Нужно положительное чётное n")
    dnu = math.pi / n
    summa = math.fsum((1 if i in (0, n) else 4 if i % 2 else 2) * f(i * dnu)
                     for i in range(n + 1))
    return dnu * summa / 3


def ellips(mu, rp, ra):
    # Скорости выводим из двух законов сохранения, а время — из площади.
    a, b = (rp + ra) / 2, math.sqrt(rp * ra)
    ell = math.sqrt(2 * mu / (1 / rp + 1 / ra))
    vp, va = ell / rp, ell / ra
    tau = math.pi * a * b / ell
    e, p = (ra - rp) / (ra + rp), ell**2 / mu
    tau_s = integral_simpsona(lambda nu: (p / (1 + e * math.cos(nu)))**2 / ell)
    eps = -mu / (2 * a)
    nevyazka = max(abs(v**2 / 2 - mu / r - eps) for v, r in ((vp, rp), (va, ra)))
    proverit(abs(tau_s - tau) < 1e-8, "Методы вычисления времени не согласуются")
    proverit(nevyazka < 1e-6, "Энергия в апсидах не согласуется")
    return vp, va, tau, tau_s, nevyazka


def perehod(mu, R, h1=200_000, h2=800_000):
    rp, ra = R + h1, R + h2
    vc1, vc2 = math.sqrt(mu / rp), math.sqrt(mu / ra)
    vp, va, tau, tau_s, nevyazka = ellips(mu, rp, ra)
    d1, d2 = vp - vc1, vc2 - va
    _, va_back, _, _, _ = ellips(mu, R + 30_000, ra)
    return d1, d2, tau, vc2 - va_back, tau_s - tau, nevyazka


def chitat_konsol(put):
    tekst = put.read_text(encoding="utf-8-sig")
    bloki = {}
    for blok in re.split(r"(?m)^Манёвр:\s*", tekst)[1:]:
        imya, _, dannye = blok.partition("\n")
        bloki[imya.strip()] = dannye

    def chislo(etap, shablon):
        sovpadenie = re.search(shablon, bloki[etap], re.M)
        proverit(sovpadenie is not None, f"Нет значения: {etap}, {shablon}")
        return float(sovpadenie.group(1).replace(",", "."))

    impuls = [chislo(etap, r"^Расчётный израсходованный [^:\n]+:\s*([0-9.,]+)\s*м/с\s*$")
              for etap in ETAPY]
    apsidy = []
    for etap in ("Циркуляризация 200 км", ETAPY[1]):
        ha, hp = (chislo(etap, rf"^{pole}:\s*([0-9.,-]+)\s*км\s*$")
                  for pole in ("Апоцентр", "Перицентр"))
        proverit(ha >= hp >= 0, f"Неверный порядок апсид: {etap}")
        apsidy.append((ha, hp))
    return impuls, apsidy


def integral_okna(stroki, etap):
    okno = [stroka for stroka in stroki if stroka["stage"] == etap]
    proverit(len(okno) >= 2, f"Недостаточно данных: {etap}")
    t, a = [], []
    for stroka in okno:
        ts, T, m = map(float, (stroka["t_s"], stroka["thrust_N"], stroka["mass_kg"]))
        proverit(all(map(math.isfinite, (ts, T, m))) and T >= 0 and m > 0,
                 f"Некорректный отсчёт: {etap}")
        t.append(ts)
        a.append(T / m)
    dt = [y - x for x, y in zip(t, t[1:])]
    proverit(all(0 < shag <= 1 for shag in dt), f"Разрыв или порядок времени: {etap}")
    integral = math.fsum(shag * (u + v) / 2 for shag, u, v in zip(dt, a, a[1:]))
    granitsy = (float(okno[0]["thrust_N"]), float(okno[-1]["thrust_N"]))
    return len(okno), t[0], t[-1], granitsy, integral


def proverka_proekta(koren):
    print("Проверка идеальных орбит (через момент импульса и площадь эллипса):")
    for imya, mu, R in PLANETY:
        d1, d2, tau, back, dt, deps = perehod(mu, R)
        print(f"{imya}: Δv1={d1:.9f}; Δv2={d2:.9f}; сумма={d1+d2:.9f} м/с; "
              f"t={tau:.9f} с; сход={back:.9f} м/с")
        print(f"  невязка Симпсона: {dt:.3e} с; невязка энергии: {deps:.3e} м²/с²")

    # Читаем сохранённые данные. Русская копия должна отличаться лишь заголовком.
    papka = koren / "05_eksperiment_ksp" / "telemetriya"
    put = papka / "telemetriya_213607_ishodnik.csv"
    with put.open(encoding="utf-8-sig", newline="") as f:
        stroki = list(csv.DictReader(f))
    with put.open(encoding="utf-8-sig", newline="") as f:
        original = list(csv.reader(f))
    with (papka / "telemetriya_213607_ru.csv").open(encoding="utf-8-sig", newline="") as f:
        po_russki = list(csv.reader(f))
    proverit(len(stroki) == 2086 and len(original[0]) == len(po_russki[0]) == 17,
             "Не совпадает размер исходной телеметрии")
    proverit(original[0] != po_russki[0] and original[1:] == po_russki[1:],
             "Русская копия изменила данные")
    print(f"Исходник и русская копия: {len(stroki)} строк данных совпадают.")

    okna = [integral_okna(stroki, etap) for etap in ETAPY]
    for etap, (n, t0, t1, (T0, T1), dv) in zip(ETAPY, okna):
        print(f"{etap}: {n} строк; {t0:.2f}–{t1:.2f} с; "
              f"тяга на границах {T0:.0f}/{T1:.0f} Н; интеграл окна={dv:.9f} м/с")
    summa_csv = sum(okno[-1] for okno in okna)
    pereryv = okna[1][1] - okna[0][2]
    proverit(pereryv > 0, "Окна расположены в неверном порядке")
    print(f"Сумма только записанных окон: {summa_csv:.9f} м/с; интервал {pereryv:.2f} с")

    impuls, apsidy = chitat_konsol(papka / "konsol_213607.txt")
    _, mu, R = PLANETY[1]
    d1, d2, *_ = perehod(mu, R)
    nominal = d1 + d2
    summa_konsoli = sum(impuls)
    ha, hp = apsidy[-1]
    e = (ha - hp) / (2 * R / 1000 + ha + hp)
    print(f"Консоль: {summa_konsoli:.1f} м/с; разность {summa_konsoli-nominal:+.9f} м/с; "
          f"{100*(summa_konsoli-nominal)/nominal:+.8f}%; e={e:.9f}")

    # Только иллюстрация чувствительности к геометрии, НЕ восстановленный перелёт.
    h1, h2 = (500 * (ha + hp) for ha, hp in apsidy)
    d1_s, d2_s, *_ = perehod(mu, R, h1, h2)
    print(f"Условные круги по полуосям {h1/1000:.2f}/{h2/1000:.2f} км: "
          f"сумма {d1_s+d2_s:.9f} м/с (иллюстрация чувствительности, не измерение)")

    # Оба набора величин происходят из одного движка: внутренняя проверка, не валидация.
    nevyazki = []
    for stroka in stroki:
        r = R + float(stroka["altitude_m"])
        a = R + (float(stroka["apoapsis_m"]) + float(stroka["periapsis_m"])) / 2
        v = math.sqrt(mu * (2 / r - 1 / a))
        nevyazki.append(abs(float(stroka["orbital_speed_ms"]) - v))
    print(f"Внутренняя согласованность vis-viva/данных движка: {max(nevyazki):.8f} м/с (максимум).")
    print("Полный игровой опыт и земное выведение здесь не воспроизводятся.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project-dir", type=Path, default=Path(__file__).resolve().parents[1],
                        help="Корневая папка Gelios с исходной телеметрией")
    proverka_proekta(parser.parse_args().project_dir)


if __name__ == "__main__":
    main()
