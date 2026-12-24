"""Чтение сохранённого лога и простые графики проекта."""
import csv
import math
import re
from pathlib import Path

from .puti import REZULTATY, ISHODNYI_CSV, KONSOL, papka_rezultatov, sohranit_nabor


# Исходная схема исторического CSV -> читаемые заголовки копии.
POLYA_TELEMETRII_RU = {
    "t_s": "vremya_s",
    "stage": "etap",
    "altitude_m": "vysota_m",
    "vertical_speed_ms": "vertikalnaya_skorost_m_s",
    "surface_speed_ms": "skorost_otnositelno_poverhnosti_m_s",
    "dynamic_pressure_pa": "dinamicheskoe_davlenie_pa",
    "orbital_speed_ms": "orbitalnaya_skorost_m_s",
    "mass_kg": "massa_kg",
    "apoapsis_m": "apotsentr_m",
    "periapsis_m": "peritsentr_m",
    "eccentricity": "ekstsentrisitet",
    "thrust_N": "tyaga_n",
    "available_thrust_N": "dostupnaya_tyaga_n",
    "electric_charge": "elektricheskii_zaryad",
    "surface_altitude_m": "vysota_nad_poverhnostyu_m",
    "parachute_states": "sostoyaniya_parashyutov",
    "parachute_safe_states": "bezopasnost_parashyutov",
}
POLYA_ISHODNYE = {ru: en for en, ru in POLYA_TELEMETRII_RU.items()}


def perevesti_zagolovok_csv(put_istochnika, put_kopii):
    """Создать отдельную копию с русскими заголовками, не меняя строки данных.

    Заголовки kRPC простые ASCII-имена, поэтому достаточно заменить только
    первую строку. Кодировка, окончания строк и все байты наблюдений сохраняются.
    Исходный файл и уже существующая копия никогда не перезаписываются.
    """
    put_istochnika = Path(put_istochnika)
    put_kopii = Path(put_kopii)
    zagolovok, konec_stroki, dannye = put_istochnika.read_bytes().partition(b"\n")
    if not konec_stroki:
        raise ValueError("В CSV нет строки заголовка с окончанием строки")
    bom = b"\xef\xbb\xbf" if zagolovok.startswith(b"\xef\xbb\xbf") else b""
    cr = b"\r" if zagolovok.endswith(b"\r") else b""
    imena = zagolovok[len(bom):len(zagolovok)-len(cr)].decode("ascii").split(",")
    if not set(POLYA_TELEMETRII_RU).issubset(imena):
        raise ValueError("Нет полного набора исходных заголовков телеметрии")
    novye_imena = [POLYA_TELEMETRII_RU.get(imya, imya) for imya in imena]
    if len(set(novye_imena)) != len(novye_imena):
        raise ValueError("Неоднозначные имена столбцов телеметрии")
    with put_kopii.open("xb") as fail:
        fail.write(bom + ",".join(novye_imena).encode("ascii") + cr + konec_stroki + dannye)


def konechnoe_chislo(znachenie, podpis):
    try:
        chislo = float(znachenie)
    except (ValueError, TypeError) as oshibka:
        raise ValueError(f"{podpis}: требуется число, получено {znachenie!r}") from oshibka
    if not math.isfinite(chislo):
        raise ValueError(f"{podpis}: число должно быть конечным, получено {znachenie!r}")
    return chislo


# Только разумные для этих полей ограничения: вертикальная скорость и
# высота перицентра могут быть отрицательными, высота сама по себе знаковая.
CHISLOVYE_POLYA = frozenset(POLYA_TELEMETRII_RU) - {"stage", "parachute_states", "parachute_safe_states"}
NEOTRITSATELNYE_POLYA = {
    "t_s", "surface_speed_ms", "orbital_speed_ms", "dynamic_pressure_pa",
    "eccentricity", "thrust_N", "available_thrust_N", "electric_charge",
}


def chitat_telemetriyu(put=ISHODNYI_CSV, trebuemye_polya=("stage", "t_s")):
    """Проверить структуру и часы CSV; вернуть исходные строковые значения."""
    put = Path(put)
    with put.open(encoding="utf-8-sig", newline="") as fail:
        chitatel = csv.DictReader(fail, strict=True)
        try:
            imena = [POLYA_ISHODNYE.get(imya, imya) for imya in (chitatel.fieldnames or ())]
        except csv.Error as oshibka:
            raise ValueError(f"{put.name}: ошибка заголовка CSV: {oshibka}") from oshibka
        if any(not imya.strip() for imya in imena) or len(set(imena)) != len(imena):
            raise ValueError(f"{put.name}: пустые или неоднозначные поля телеметрии")
        chitatel.fieldnames = imena
        trebuemye_polya = {POLYA_ISHODNYE.get(pole, pole) for pole in trebuemye_polya}
        otsutstvuyut = trebuemye_polya - set(imena)
        if otsutstvuyut:
            raise ValueError(f"{put.name}: отсутствуют поля {', '.join(sorted(otsutstvuyut))}")
        stroki = []
        pred_vremya = None
        try:
            for stroka in chitatel:
                nomer = f"{put.name}, строка {chitatel.line_num}"
                if None in stroka:
                    raise ValueError(f"{nomer}: лишние поля CSV ({stroka[None]!r})")
                for pole, znachenie in stroka.items():
                    if znachenie is None:
                        raise ValueError(f"{nomer}: отсутствует значение поля {pole}")
                    if pole in trebuemye_polya and not znachenie.strip():
                        raise ValueError(f"{nomer}: пустое обязательное поле {pole}")
                # При наличии известного числового поля его непустое значение
                # должно быть конечным и соответствовать смыслу величины.
                chisla = {}
                for pole in CHISLOVYE_POLYA.intersection(stroka):
                    if not stroka[pole].strip() and pole not in trebuemye_polya and pole != "t_s":
                        continue
                    chislo = konechnoe_chislo(stroka[pole], f"{nomer}, {pole}")
                    if (pole in NEOTRITSATELNYE_POLYA and chislo < 0) or (pole == "mass_kg" and chislo <= 0):
                        raise ValueError(f"{nomer}, {pole}: недопустимое отрицательное или нулевое значение")
                    chisla[pole] = chislo
                if "t_s" in chisla:
                    t = chisla["t_s"]
                    if pred_vremya is not None and t <= pred_vremya:
                        raise ValueError(f"{nomer}, t_s: время должно строго возрастать (предыдущее {pred_vremya}, текущее {t})")
                    pred_vremya = t
                if "apoapsis_m" in chisla and "periapsis_m" in chisla and chisla["apoapsis_m"] < chisla["periapsis_m"]:
                    raise ValueError(f"{nomer}: apoapsis_m ниже periapsis_m")
                stroki.append(stroka)
        except csv.Error as oshibka:
            raise ValueError(f"{put.name}, строка {chitatel.line_num}: ошибка CSV: {oshibka}") from oshibka
    if not stroki:
        raise ValueError(f"{put.name}: нет измерений")
    return stroki


def ryady_s_probelami(stroki, polya, maks_probel_s=1.0):
    """Вставить разрывы только между записями, не изменяя исходный CSV.

    Передайте порог времени конкретного этапа или None, если он не задан.
    Возвращаются ряды для полилинии, не новые наблюдения.
    """
    pred_vremya = None
    rezultat = [[] for _ in polya]
    for i, stroka in enumerate(stroki, 1):
        t = konechnoe_chislo(stroka.get("t_s"), f"отсчёт {i}, t_s")
        if t < 0:
            raise ValueError(f"Отсчёт {i}, t_s: отрицательное время")
        if pred_vremya is not None:
            if t <= pred_vremya:
                raise ValueError(f"Отсчёт {i}, t_s: время должно строго возрастать")
            if maks_probel_s is not None and t - pred_vremya > maks_probel_s:
                for ryad in rezultat:
                    ryad.append(math.nan)
        for pole, ryad in zip(polya, rezultat):
            chislo = konechnoe_chislo(stroka.get(pole), f"отсчёт {i}, {pole}")
            if pole in NEOTRITSATELNYE_POLYA and chislo < 0:
                raise ValueError(f"Отсчёт {i}, {pole}: отрицательное значение")
            ryad.append(chislo)
        pred_vremya = t
    return rezultat


def delta_v_iz_konsoli(etap, tekst):
    """Из исторической выдержки консоли: оценка Δv для указанного этапа."""
    bloki = re.split(r"(?m)^Манёвр:\s*", tekst)
    for blok in bloki[1:]:
        imya, _, dannye = blok.partition("\n")
        if imya.strip() != etap:
            continue
        sovpadenie = re.search(r"(?m)^Расчётный израсходованный [^:\n]+:\s*([0-9.,]+)\s*м/с\s*$", dannye)
        if sovpadenie:
            return konechnoe_chislo(sovpadenie[1].replace(",", "."), etap)
    raise ValueError(f"В консоли нет оценки расхода скорости для этапа «{etap}»")


def vysoty_iz_konsoli(etap, tekst):
    bloki = re.split(r"(?m)^Манёвр:\s*", tekst)
    for blok in bloki[1:]:
        imya, _, dannye = blok.partition("\n")
        if imya.strip() != etap:
            continue
        vyvod = []
        for podpis in ("Апоцентр", "Перицентр"):
            sovpadenie = re.search(rf"(?m)^{podpis}:\s*([0-9.,-]+)\s*км\s*$", dannye)
            if not sovpadenie:
                raise ValueError(f"В консоли отсутствует {podpis} этапа «{etap}»")
            vyvod.append(konechnoe_chislo(sovpadenie[1].replace(",", "."), podpis))
        return tuple(vyvod)
    raise ValueError(f"В консоли отсутствует этап «{etap}»")


def grafik_vyvedeniya(pole, imya_grafika, podpis_y, papka_vyvoda=REZULTATY, telemetriya=ISHODNYI_CSV):
    import matplotlib.pyplot as plt
    stroki = [r for r in chitat_telemetriyu(telemetriya, ("stage", "t_s", pole)) if r["stage"] == "Выведение"]
    if not stroki:
        raise ValueError("В телеметрии отсутствует этап «Выведение»")
    vremena, znacheniya = ryady_s_probelami(stroki, ("t_s", pole))
    fig, ax = plt.subplots()
    ax.plot(vremena, znacheniya, color="#176b87")
    ax.set(xlabel="Время полёта, с", ylabel=podpis_y)
    ax.set_title("Начало выведения в KSP. Разрыв линии означает пропуск записи", fontsize=11)
    ax.grid(alpha=.22)
    fig.tight_layout()
    try:
        with sohranit_nabor(papka_vyvoda) as vremennaya:
            papka = papka_rezultatov(vremennaya, "eksperiment")
            fig.savefig(papka / "grafiki" / imya_grafika, dpi=190)
    finally:
        plt.close(fig)

# Совместимость с предыдущими версиями и ссылками. Новый код использует русские имена.
def finite_number(value, label):
    """Совместимое старое имя; используйте konechnoe_chislo."""
    return konechnoe_chislo(value, label)

def read_telemetry(path=ISHODNYI_CSV, required=('stage', 't_s')):
    """Совместимое старое имя; используйте chitat_telemetriyu."""
    return chitat_telemetriyu(path, required)

def values_with_gaps(rows, fields, max_gap_s=1.0):
    """Совместимое старое имя; используйте ryady_s_probelami."""
    return ryady_s_probelami(rows, fields, max_gap_s)

def console_delta(stage, text):
    """Совместимое старое имя; используйте delta_v_iz_konsoli."""
    return delta_v_iz_konsoli(stage, text)

def console_altitudes(stage, text):
    """Совместимое старое имя; используйте vysoty_iz_konsoli."""
    return vysoty_iz_konsoli(stage, text)

def ascent_series(field, target, ylabel, output_dir=REZULTATY, telemetry=ISHODNYI_CSV):
    """Совместимое старое имя; используйте grafik_vyvedeniya."""
    return grafik_vyvedeniya(field, target, ylabel, output_dir, telemetry)
