"""Сравнение RK4 и явного метода Эйлера на модели выведения с Земли."""
import hashlib
import os
import platform
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path

os.environ["MPLBACKEND"] = "Agg"
sys.dont_write_bytecode = True
koren = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(koren / "04_programma"))
from gelios.modeli import vyvedenie_zemlya as model_zemli
import numpy as np
from gelios.modeli.model_orbity import PLANETY, raschet_perehoda


def sreda_vychisleniya():
    print("Python", platform.python_version(), "NumPy", np.__version__, platform.system(), platform.machine())
    if sys.platform == "win32":
        import winreg
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DESCRIPTION\System\CentralProcessor\0") as k:
            print(winreg.QueryValueEx(k, "ProcessorNameString")[0])
    print("vyvedenie_zemlya.py SHA256", hashlib.sha256(Path(model_zemli.__file__).read_bytes()).hexdigest())


def shag_eylera(t, s, dt, dvigatel_vkl, vremya_povorota):
    # acceleration возвращает производные координат, скорости и массы.
    return s + dt * model_zemli.uskorenie(t, s, dvigatel_vkl, vremya_povorota)


def svodka_vremeni(vremena):
    print(f"n={len(vremena)}; медиана {statistics.median(vremena):.6f} с; "
          f"мин. {min(vremena):.6f} с; макс. {max(vremena):.6f} с")
    print("Секунды:", " ".join(f"{x:.6f}" for x in vremena), flush=True)


def itog_rascheta(stroki, dv):
    t, _, sostoyanie = stroki[-1]
    return np.linalg.norm(sostoyanie[:2]) - model_zemli.R, t, dv


def sravnit_metody():
    ishodnyi_metod = model_zemli.shag_rk4
    dt = model_zemli.DT
    varianty = [
        ("RK4", ishodnyi_metod, dt), ("Эйлер", shag_eylera, dt),
        ("RK4", ishodnyi_metod, dt / 2), ("Эйлер", shag_eylera, dt / 2),
    ]
    vremena = {klyuch: [] for klyuch in varianty}
    znacheniya = {}
    orientir = itog_rascheta(*model_zemli.raschet_vyvedeniya(dt=dt / 4))
    print("Ориентир RK4, шаг", dt / 4, "с. Апогей, м / время, с / импульс, м/с:", *orientir)
    try:
        # Один прогрев каждого режима, затем 11 запусков с чередованием порядка.
        for i in range(12):
            for klyuch in (varianty if i % 2 else reversed(varianty)):
                _, metod, shag = klyuch
                model_zemli.shag_rk4 = metod   # Только в памяти этого процесса.
                nachalo = time.perf_counter()
                stroki, dv = model_zemli.raschet_vyvedeniya(dt=shag)
                zatracheno = time.perf_counter() - nachalo
                if i:
                    vremena[klyuch].append(zatracheno)
                znacheniya[klyuch] = itog_rascheta(stroki, dv)
    finally:
        model_zemli.shag_rk4 = ishodnyi_metod
    for klyuch in varianty:
        h, t, dv = znacheniya[klyuch]
        print(f"{klyuch[0]}, шаг {klyuch[2]} с. Апогей {h:.9f} м, модельное время {t:.6f} с, "
              f"циркуляризация {dv:.7f} м/с, |Δh| к ориентиру {abs(h - orientir[0]):.9f} м")
        svodka_vremeni(vremena[klyuch])
    print("Изменение апогея при уменьшении шага вдвое:")
    for imya, metod in (("RK4", ishodnyi_metod), ("Эйлер", shag_eylera)):
        grubyi = znacheniya[imya, metod, dt][0]
        utochnennyi = znacheniya[imya, metod, dt / 2][0]
        print(f"{imya}: |{grubyi:.9f} − {utochnennyi:.9f}| = {abs(grubyi - utochnennyi):.9f} м")


def dopolnitelnye_zamery():
    stroki, dv = model_zemli.raschet_vyvedeniya()
    print("До и после импульса, м/с:", *[np.linalg.norm(r[2][2:4]) for r in stroki[-2:]])
    print("Интервалы с ненулевой длительностью:", len(stroki)-2)
    for imya in ("earth", "kerbin"):
        planeta = PLANETY[imya]
        plan = raschet_perehoda(planeta, 200_000, 800_000)
        print(imya, "Переход по формулам, мин:", plan.transfer_time_s / 60)
        vremena = []
        for i in range(11):
            nachalo = time.perf_counter()
            for j in range(10_000):
                raschet_perehoda(planeta, 200_000, 800_000)
            vremena.append((time.perf_counter() - nachalo) / 10_000)
        print(f"Медиана на вызов с учётом цикла: {statistics.median(vremena) * 1e6:.3f} мкс")


def polnye_zamery():
    # Каждый запуск пишет во временный выходной каталог, исходники/логи не копируются и не меняются.
    komandy = (
        ("vyvedenie_zemlya", [sys.executable, "-B", "-m", "gelios.modeli.vyvedenie_zemlya"], koren / "04_programma"),
        ("raschet_teorii.py", [sys.executable, "-B", str(koren / "04_programma/skripty/raschet_teorii.py")], koren),
    )
    for imya, komanda, rabochaya_papka in komandy:
        vremena = []
        for i in range(4):
            with tempfile.TemporaryDirectory() as papka:
                nachalo = time.perf_counter()
                zapusk = subprocess.run([*komanda, "--output-dir", papka], cwd=rabochaya_papka,
                                     stdout=subprocess.PIPE, check=True)
                zatracheno = time.perf_counter() - nachalo
                if i:
                    vremena.append(zatracheno)
                else:
                    print(zapusk.stdout.decode("utf8", errors="replace"), flush=True)
        print(imya, "включая запуск Python, импорт, CSV и графики; один прогрев исключён")
        svodka_vremeni(vremena)


if __name__ == "__main__":
    from gelios.cli import kodirovka_vyvoda
    kodirovka_vyvoda()
    sreda_vychisleniya()
    sravnit_metody()
    if "--quick" not in sys.argv:
        dopolnitelnye_zamery()
        polnye_zamery()
