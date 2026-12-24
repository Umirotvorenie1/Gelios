"""Проверка идеальной циркуляризации и орбиты по высотам из консоли."""
import argparse
import math
from pathlib import Path
import numpy as np
import _podgotovka
from gelios.modeli.vyvedenie_zemlya import raschet_vyvedeniya, R, MU
from gelios.modeli.model_orbity import PLANETY
from gelios.dannye_gelios import delta_v_iz_konsoli, vysoty_iz_konsoli
from gelios.puti import KONSOL
from gelios.proishozhdenie import SHA_KONSOLI_213607, proverit_istochnik_213607


def proverit_orbitu(put_k_konsoli=KONSOL, tolko_teoriya=False):
    stroki, dv = raschet_vyvedeniya()
    sostoyanie = stroki[-1][2]
    polozhenie, skorost = sostoyanie[:2], sostoyanie[2:4]
    r = np.linalg.norm(polozhenie)
    radialnaya = polozhenie @ skorost / r
    eksentrisitet = np.linalg.norm(((skorost @ skorost - MU/r)*polozhenie - (polozhenie @ skorost)*skorost)/MU)
    print(f"Земля: h={r-R:.6f} м, до импульса {np.linalg.norm(stroki[-2][2][2:4]):.6f} м/с")
    print(f"Δv={dv:.6f}, v={np.linalg.norm(skorost):.6f}, vr={radialnaya:.3g} м/с, e={eksentrisitet:.3g}")
    if not (abs(radialnaya) < 1e-8 and eksentrisitet < 1e-10):
        raise ValueError("Циркуляризация не прошла проверку радиальной скорости и эксцентриситета")
    period = 2*math.pi*math.sqrt(r**3/MU)
    # Отдельная проверка в вакууме. Сохраняем исходную модель выведения.
    def proizvodnye(y):
        return np.r_[y[2:], -MU*y[:2]/np.linalg.norm(y[:2])**3]
    y = sostoyanie[:4].copy()
    shag = period/2048
    otklonenie = 0.
    for _ in range(2048):
        a = proizvodnye(y)
        b = proizvodnye(y + shag*a/2)
        c = proizvodnye(y + shag*b/2)
        d = proizvodnye(y + shag*c)
        y += shag*(a + 2*b + 2*c + d)/6
        otklonenie = max(otklonenie, abs(np.linalg.norm(y[:2])-r))
    oshibka = np.linalg.norm(y[:2]-polozhenie)
    print(f"Вакуум, один виток {period:.3f} с, макс. |Δr|={otklonenie:.6g} м, невязка положения={oshibka:.6g} м")
    if not (otklonenie < 0.01 and oshibka < 0.01):
        raise ValueError("Вакуумный виток не прошёл контроль невязки")
    if tolko_teoriya:
        return
    konsol = Path(put_k_konsoli).read_text(encoding="utf-8-sig")
    ha, hp = vysoty_iz_konsoli("Второй импульс Гомана", konsol)
    summa = sum(delta_v_iz_konsoli(etap, konsol) for etap in
                ("Первый импульс Гомана", "Второй импульс Гомана"))
    if not (math.isfinite(ha) and math.isfinite(hp) and ha >= hp >= 0):
        raise ValueError("Не допустимы высоты апсид: апоцентр должен быть не ниже перицентра, обе высоты конечны и неотрицательны")
    proverit_istochnik_213607(put_k_konsoli, SHA_KONSOLI_213607, "консоль")
    eksentrisitet = (ha - hp) / (2 * PLANETY["kerbin"].radius_m / 1000 + ha + hp)
    print(f"Кербин: Δv={summa:.1f} м/с, a-R={(ha+hp)/2:.2f} км, e={eksentrisitet:.8f}")
    if not (abs(summa - 500.4) < 1e-8 and abs(ha - 810.19) < 1e-8 and abs(hp - 802.97) < 1e-8):
        raise ValueError("Архивная консоль не прошла проверку контрольных значений")




# Совместимость с предыдущими версиями и ссылками. Новый код использует русские имена.
def check(console_path=KONSOL, theory_only=False):
    """Совместимое старое имя; используйте proverit_orbitu."""
    return proverit_orbitu(console_path, theory_only)

if __name__ == "__main__":
    _podgotovka.kodirovka_vyvoda()
    parser_argumentov = argparse.ArgumentParser(description=__doc__)
    parser_argumentov.add_argument("--theory-only", action="store_true", help="Только земной расчёт, без исторической консоли")
    parser_argumentov.add_argument("--console", type=Path, default=KONSOL)
    argumenty = parser_argumentov.parse_args()
    _podgotovka.vypolnit_cli(proverit_orbitu, argumenty.console, argumenty.theory_only)
