"""Оценка идеального изменения скорости по уравнению Циолковского."""
import sys
import _podgotovka
import argparse
from math import isfinite, log

def raschet_delta_v(m0, m1, isp):
    if not (all(map(isfinite, (m0, m1, isp))) and m0 >= m1 > 0 and isp > 0):
        raise ValueError("Нужно m0 ≥ m1 > 0 и Isp > 0.")
    rezultat = isp * 9.80665 * (log(m0) - log(m1))
    if not isfinite(rezultat):
        raise ValueError("Результат выходит за диапазон конечных чисел")
    return rezultat



# Совместимость с предыдущими версиями и ссылками. Новый код использует русские имена.
def delta_v(m0, m1, isp):
    """Совместимое старое имя; используйте raschet_delta_v."""
    return raschet_delta_v(m0, m1, isp)

if __name__ == "__main__":
    _podgotovka.kodirovka_vyvoda()
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("m0", type=float, help="Масса до работы двигателя, кг")
    p.add_argument("m1", type=float, help="Масса после работы двигателя, кг")
    p.add_argument("isp", type=float, help="Удельный импульс, с")
    a = p.parse_args()
    rezultat = _podgotovka.vypolnit_cli(raschet_delta_v, a.m0, a.m1, a.isp)
    print(f"Идеальное Δv = {rezultat:.3f} м/с")
