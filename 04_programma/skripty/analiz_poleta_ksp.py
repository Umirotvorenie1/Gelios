"""Автономный анализ записанного опыта 213607, без запуска KSP."""
import argparse
from pathlib import Path
import _podgotovka
from gelios.modeli.perehod_i_eksperiment import analiz_ksp
from gelios.puti import REZULTATY, ISHODNYI_CSV, KONSOL

def novyi_polet(telemetriya, konsol):
    from gelios.dannye_gelios import chitat_telemetriyu, delta_v_iz_konsoli, vysoty_iz_konsoli
    from gelios.modeli.model_orbity import PLANETY, raschet_perehoda

    stroki = chitat_telemetriyu(telemetriya, ("stage", "t_s"))
    tekst = konsol.read_text(encoding="utf-8-sig")
    etapy = ["Первый импульс Гомана", "Второй импульс Гомана"]
    summa = 0
    for etap in etapy:
        dv = delta_v_iz_konsoli(etap, tekst)
        summa += dv
        n = sum(1 for stroka in stroki if stroka["stage"] == etap)
        print(f"{etap}: {dv:.3f} м/с, записей CSV: {n}")
    apo, peri = vysoty_iz_konsoli(etapy[1], tekst)
    plan = raschet_perehoda(PLANETY["kerbin"], 200000, 800000)
    teoriya = plan.dv1_m_s + plan.dv2_m_s
    print(f"Орбита: {apo} × {peri} км")
    print(f"Консоль: {summa:.3f} м/с, расчёт: {teoriya:.3f} м/с")
    print(f"Расхождение: {100 * abs(summa - teoriya) / teoriya:.2f} %")


if __name__ == "__main__":
    _podgotovka.kodirovka_vyvoda()
    parser_argumentov = argparse.ArgumentParser(description=__doc__)
    parser_argumentov.add_argument("--output-dir", type=Path, default=REZULTATY)
    parser_argumentov.add_argument("--telemetry", type=Path, default=ISHODNYI_CSV)
    parser_argumentov.add_argument("--console", type=Path, default=KONSOL)
    parser_argumentov.add_argument("--new-flight", action="store_true", help="Сводка нового полёта без изменения архива")
    argumenty = parser_argumentov.parse_args()
    if argumenty.new_flight:
        if argumenty.telemetry == ISHODNYI_CSV or argumenty.console == KONSOL:
            parser_argumentov.error("Укажите --telemetry и --console одного нового полёта")
        _podgotovka.vypolnit_cli(novyi_polet, argumenty.telemetry, argumenty.console)
    else:
        _podgotovka.vypolnit_cli(analiz_ksp, argumenty.output_dir, argumenty.telemetry, argumenty.console)
