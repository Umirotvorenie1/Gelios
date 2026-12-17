"""Оценка идеального изменения скорости по уравнению Циолковского."""
import sys
import argparse
from math import log

def delta_v(m0, m1, isp):
    if not (m0 >= m1 > 0 and isp > 0):
        raise ValueError("Нужно m0 ≥ m1 > 0 и Isp > 0.")
    return isp * 9.80665 * log(m0 / m1)

if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("m0", type=float, help="Масса до работы двигателя, кг")
    p.add_argument("m1", type=float, help="Масса после работы двигателя, кг")
    p.add_argument("isp", type=float, help="Удельный импульс, с")
    a = p.parse_args()
    print(f"Идеальное Δv = {delta_v(a.m0, a.m1, a.isp):.3f} м/с")
