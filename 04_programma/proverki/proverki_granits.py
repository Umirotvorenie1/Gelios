"""Автономные граничные и сквозные проверки обработчиков сохранённых данных.

Временные копии и результаты создаются только в TemporaryDirectory.
KSP и kRPC не запускаются, сетевое соединение не требуется.
"""
import csv
import hashlib
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path

KOREN = Path(__file__).resolve().parents[2]
# GELIOS_TEST_ROOT позволяет проверять другую автономную копию проекта.
KOREN = Path(os.environ.get("GELIOS_TEST_ROOT", KOREN)).resolve()
PROGRAMMA = KOREN / "04_programma"
SKRIPTY = PROGRAMMA / "skripty"
sys.path[:0] = [str(PROGRAMMA), str(SKRIPTY)]
from gelios.dannye_gelios import chitat_telemetriyu
from gelios.modeli.model_vyvedeniya import chitat_nastroiki
from gelios.modeli.perehod_i_eksperiment import analiz_ksp
from gelios.puti import ISHODNYI_CSV, CSV_PO_RUSSKI, KONSOL, CSV_KADROV
from sravnenie_skorostei import chitat_tablicu

# Ровно те файлы, которые создают пять автономных генераторов.
REZULTATY = {
    "teoriya/vyvedenie_zemlya.csv",
    "teoriya/raschet_perehoda_zemlya.csv",
    "teoriya/grafiki/vyvedenie_zemlya.png",
    "teoriya/grafiki/parametry_perehoda_zemlya.png",
    "teoriya/grafiki/traektoriya_perehoda_zemlya.png",
    "eksperiment/grafiki/profil_missii_ksp.png",
    "eksperiment/grafiki/orbity_ksp.png",
    "eksperiment/grafiki/dinamicheskoe_davlenie_ksp.png",
    "eksperiment/grafiki/vhod_i_parashyut_ksp.png",
    "eksperiment/grafiki/vysota_vyvedeniya_ksp.png",
    "eksperiment/grafiki/skorost_vyvedeniya_ksp.png",
    "sravnenie/sravnenie_rascheta_i_ksp.csv",
    "sravnenie/grafiki/sravnenie_ksp.png",
}
IZ_TELEMETRII = {p for p in REZULTATY if p.startswith("eksperiment/")} | {
    "sravnenie/sravnenie_rascheta_i_ksp.csv"
}
MANIFEST = Path("06_rezultaty/proishozhdenie/kontrolnye_summy.sha256")


def prochitat_csv(put, razdelitel=","):
    with put.open(encoding="utf-8-sig", newline="") as fail:
        return list(csv.reader(fail, delimiter=razdelitel))


def zapisat_csv(put, stroki, razdelitel=","):
    with put.open("w", encoding="utf-8-sig", newline="") as fail:
        csv.writer(fail, delimiter=razdelitel).writerows(stroki)


def otpechatok(put):
    return hashlib.sha256(put.read_bytes()).hexdigest()


def snimok_papki(papka):
    return {f.relative_to(papka).as_posix(): otpechatok(f)
            for f in papka.rglob("*") if f.is_file()}


class ProverkiGranits(unittest.TestCase):
    def setUp(self):
        vremennaya = tempfile.TemporaryDirectory(prefix="gelios_proverka_")
        self.addCleanup(vremennaya.cleanup)
        self.papka = Path(vremennaya.name)
        self.vyvod = self.papka / "rezultaty"
        self.vyvod.mkdir()
        self.sreda = dict(os.environ, MPLBACKEND="Agg", PYTHONUTF8="1",
                         PYTHONDONTWRITEBYTECODE="1",
                         MPLCONFIGDIR=str(self.papka / "matplotlib"))

    def cli(self, skript, *argumenty, optimizatsiya=False, sreda=None, put_skriptov=SKRIPTY):
        komanda = [sys.executable]
        if optimizatsiya:
            komanda.append("-O")
        komanda += [str(put_skriptov / skript), *map(str, argumenty)]
        return subprocess.run(komanda, cwd=self.papka, env=sreda or self.sreda,
                              capture_output=True, timeout=180, check=False)

    def uspeh(self, rezultat):
        self.assertEqual(rezultat.returncode, 0,
                         rezultat.stderr.decode("utf-8", errors="replace"))

    def otkaz(self, rezultat):
        self.assertNotEqual(rezultat.returncode, 0, rezultat.stdout)
        self.assertTrue(rezultat.stderr, "Отсутствует объяснение ошибки")
        self.assertNotIn(b"Traceback (most recent call last)", rezultat.stderr)
        self.assertNotIn(b"UnicodeEncodeError", rezultat.stderr)

    def test_chronologiya(self):
        put = self.papka / "nevernaya_telemetriya.csv"
        for vremena in ((-1, 0), (0, 0), (2, 1)):
            with self.subTest(vremena=vremena):
                zapisat_csv(put, [["t_s", "stage", "altitude_m"],
                                 [vremena[0], "Выведение", 50],
                                 [vremena[1], "Другой этап", 51]])
                with self.assertRaises(ValueError):
                    chitat_telemetriyu(put, ("stage", "t_s", "altitude_m"))
        # Время одного этапа не должно повторяться после другого этапа.
        zapisat_csv(put, [["t_s", "stage", "altitude_m"],
                         [1, "Выведение", 50], [3, "Другой этап", 55],
                         [2, "Выведение", 52]])
        with self.assertRaises(ValueError):
            chitat_telemetriyu(put, ("stage", "t_s", "altitude_m"))

    def test_struktura_csv(self):
        put = self.papka / "nevernaya_telemetriya.csv"
        shapka = ["t_s", "stage", "altitude_m"]
        for ryady in ([shapka, [1, "Выведение"]],
                     [shapka, [1, "Выведение", 50, 77]],
                     [shapka, [1, "Выведение", ""]],
                     [["t_s", "vremya_s", "stage", "altitude_m"], [1, 1, "Выведение", 50]],
                     [["t_s", "stage"], [1, "Выведение"]]):
            with self.subTest(ryady=ryady):
                zapisat_csv(put, ryady)
                with self.assertRaises(ValueError):
                    chitat_telemetriyu(put, ("stage", "t_s", "altitude_m"))

    def test_nezakrytyi_zagolovok_telemetrii(self):
        put = self.papka / "nezakrytyi_zagolovok.csv"
        put.write_text('"t_s,stage,altitude_m\n1,foo,2\n', encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "ошибка заголовка CSV"):
            chitat_telemetriyu(put)
        rezultat = self.cli("grafik_vysoty.py", "--telemetry", put, "--output-dir", self.vyvod)
        self.otkaz(rezultat)
        self.assertEqual(rezultat.returncode, 2)
        self.assertIn("ошибка заголовка CSV", rezultat.stderr.decode("utf-8"))
        self.assertEqual(snimok_papki(self.vyvod), {})

    def test_nezakrytyi_zagolovok_kadrov(self):
        put = self.papka / "nezakrytyi_zagolovok.csv"
        put.write_text('"Показатель;Расчет Кербина, м/с\nfoo;2\n', encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "ошибка заголовка CSV"):
            chitat_tablicu(put)
        rezultat = self.cli("sravnenie_skorostei.py", "--source", put, "--output-dir", self.vyvod)
        self.otkaz(rezultat)
        self.assertEqual(rezultat.returncode, 2)
        self.assertIn("ошибка заголовка CSV", rezultat.stderr.decode("utf-8"))
        self.assertEqual(snimok_papki(self.vyvod), {})

    def test_nablyudeniya_vozvrashcheniya_na_grafikah(self):
        # Сверяем содержимое рисунков с первичными записями, а не с пикселями.
        from matplotlib.figure import Figure
        with ISHODNYI_CSV.open(encoding="utf-8-sig", newline="") as fail:
            vse = list(csv.DictReader(fail))
        etapy = ("После сброса Terrier", "Пассивный вход", "Посадка")
        vozvrat = [r for r in vse if r["stage"] in etapy]
        self.assertEqual([sum(r["stage"] == e for r in vozvrat) for e in etapy], [3, 74, 63])
        vremena = [float(r["t_s"]) for r in vozvrat]
        vysoty = [float(r["altitude_m"]) / 1000 for r in vozvrat]
        skorosti = [float(r["surface_speed_ms"]) for r in vozvrat]
        davleniya = [float(r["dynamic_pressure_pa"]) / 1000 for r in vozvrat]
        provereno = set()
        zapisat = Figure.savefig

        def proverit_i_sohranit(fig, put, *args, **kwargs):
            imya = Path(put).name
            if imya == "dinamicheskoe_davlenie_ksp.png":
                ax = fig.axes[1]
                self.assertEqual(list(ax.lines[0].get_xdata()), vysoty)
                self.assertEqual(list(ax.lines[0].get_ydata()), davleniya)
                for os, maksimum in zip(fig.axes, (25.0711, 13.8325)):
                    self.assertAlmostEqual(float(os.collections[0].get_offsets()[0][1]), maksimum)
                self.assertIn("сохранённой телеметрии", fig._suptitle.get_text())
                self.assertIn("После сброса Terrier", ax.get_title())
                provereno.add(imya)
            elif imya == "vhod_i_parashyut_ksp.png":
                ax, ax2 = fig.axes
                self.assertEqual(list(ax.lines[0].get_xdata()), vremena)
                self.assertEqual(list(ax.lines[0].get_ydata()), vysoty)
                self.assertEqual(list(ax2.lines[0].get_xdata()), vremena)
                self.assertEqual(list(ax2.lines[0].get_ydata()), skorosti)
                self.assertIn("относительно поверхности", ax2.get_ylabel())
                self.assertEqual([tekst.xy for tekst in ax.texts], [(7002.7, 16.4068), (7078.04, 1.182)])
                for tekst in ax.texts:
                    self.assertIn("Первый отсчёт", tekst.get_text())
                provereno.add(imya)
            return zapisat(fig, put, *args, **kwargs)

        with patch.object(Figure, "savefig", proverit_i_sohranit):
            analiz_ksp(self.vyvod, ISHODNYI_CSV, KONSOL)
        self.assertEqual(provereno, {"dinamicheskoe_davlenie_ksp.png", "vhod_i_parashyut_ksp.png"})

    def test_proizvolnaya_konsol(self):
        put = self.papka / "drugaya_konsol.txt"
        tekst = KONSOL.read_text(encoding="utf-8-sig")
        novyi = tekst.replace("268.4", "900.0", 1).replace("268,4", "900,0", 1)
        self.assertNotEqual(novyi, tekst)
        put.write_text(novyi, encoding="utf-8")
        rezultat = self.cli("analiz_poleta_ksp.py", "--console", put, "--output-dir", self.vyvod)
        self.otkaz(rezultat)
        self.assertEqual(snimok_papki(self.vyvod), {})

    def test_nepublikatsiya_pri_oshibke(self):
        put = self.papka / "isporchennaya.csv"
        stroki = prochitat_csv(ISHODNYI_CSV)
        stroki[-1][stroki[0].index("altitude_m")] = "abc"
        zapisat_csv(put, stroki)
        # Наличие прежнего результата не должно приводить к его перезаписи.
        predydushchii = self.vyvod / "sravnenie/sravnenie_rascheta_i_ksp.csv"
        predydushchii.parent.mkdir(parents=True)
        predydushchii.write_bytes(b"preexisting_result")
        do = snimok_papki(self.vyvod)
        self.otkaz(self.cli("analiz_poleta_ksp.py", "--telemetry", put, "--output-dir", self.vyvod))
        self.assertEqual(snimok_papki(self.vyvod), do)

    def test_sboi_sohraneniya_grafika(self):
        # Искусственный отказ записи второй иллюстрации после успешной записи первой.
        from matplotlib.figure import Figure
        import matplotlib.pyplot as plt
        predydushchii = self.vyvod / "sravnenie/sravnenie_rascheta_i_ksp.csv"
        predydushchii.parent.mkdir(parents=True)
        predydushchii.write_bytes(b"preexisting_result")
        do = snimok_papki(self.vyvod)
        sohranit = Figure.savefig
        zapisano = []
        def sohranit_ili_otkazat(fig, put, *args, **kwargs):
            if zapisano:
                raise OSError("Искусственная ошибка записи рисунка")
            rezultat = sohranit(fig, put, *args, **kwargs)
            zapisano.append(put)
            return rezultat
        try:
            with patch.object(Figure, "savefig", sohranit_ili_otkazat):
                with self.assertRaises(OSError):
                    analiz_ksp(self.vyvod, ISHODNYI_CSV, KONSOL)
        finally:
            plt.close("all")
        self.assertEqual(len(zapisano), 1)
        self.assertEqual(snimok_papki(self.vyvod), do)

    def test_proverka_ne_zavisit_ot_O(self):
        put = self.papka / "drugaya_konsol.txt"
        tekst = KONSOL.read_text(encoding="utf-8-sig")
        novyi = tekst.replace("268.4", "900.0", 1).replace("268,4", "900,0", 1)
        self.assertNotEqual(novyi, tekst)
        put.write_text(novyi, encoding="utf-8")
        for optimizatsiya in (False, True):
            with self.subTest(optimizatsiya=optimizatsiya):
                self.otkaz(self.cli("proverka_orbity.py", "--console", put, optimizatsiya=optimizatsiya))
                self.uspeh(self.cli("proverka_orbity.py", "--theory-only", optimizatsiya=optimizatsiya))

    def test_kontrolnye_stolbtsy(self):
        put = self.papka / "drugie_kadry.csv"
        ishodnye = prochitat_csv(CSV_KADROV, ";")
        for pole in ("Изменение со знаком, м/с", "Разность по модулю, м/с", "Расхождение, %"):
            with self.subTest(pole=pole):
                stroki = [r[:] for r in ishodnye]
                stroki[2][stroki[0].index(pole)] = "999"
                zapisat_csv(put, stroki, ";")
                with self.assertRaises(ValueError):
                    chitat_tablicu(put)
        self.assertEqual(len(chitat_tablicu(CSV_KADROV)), 4)

    def test_nepravilnye_kadry(self):
        put = self.papka / "drugie_kadry.csv"
        ishodnye = prochitat_csv(CSV_KADROV, ";")
        # Отрицательное показание, отсутствующая пара и неоднозначный заголовок.
        for rezhim in ("minus", "empty", "duplicate"):
            with self.subTest(rezhim=rezhim):
                stroki = [r[:] for r in ishodnye]
                if rezhim == "minus":
                    stroki[2][stroki[0].index("Второе показание, м/с")] = "-1"
                elif rezhim == "empty":
                    stroki[2][stroki[0].index("Первое показание, м/с")] = ""
                else:
                    stroki[0][-1] = stroki[0][-2]
                zapisat_csv(put, stroki, ";")
                with self.assertRaises(ValueError):
                    chitat_tablicu(put)

    def test_nepravilnyi_json(self):
        put = self.papka / "nastroiki.json"
        for tekst in ("[]", "null", '{"body":"earth","body_constants":[]}'):
            with self.subTest(tekst=tekst):
                put.write_text(tekst, encoding="utf-8")
                with self.assertRaises(ValueError):
                    chitat_nastroiki(put)

    def test_utf8_pri_perenapravlenii(self):
        sreda = dict(self.sreda, PYTHONIOENCODING="cp1251")
        rezultat = self.cli("proverka_orbity.py", "--theory-only", sreda=sreda)
        self.uspeh(rezultat)
        self.assertIn("Δv", rezultat.stdout.decode("utf-8"))
        put = self.papka / "missing.csv"
        rezultat = self.cli("analiz_poleta_ksp.py", "--telemetry", put,
                            "--output-dir", self.vyvod, sreda=sreda)
        self.otkaz(rezultat)
        self.assertIn("Ошибка", rezultat.stderr.decode("utf-8"))

    def test_kontrolnye_summy(self):
        # Проверяем настоящую команду на рабочем дереве, затем на отдельной копии.
        proverenno = self.cli("proverit_ishodniki.py")
        self.uspeh(proverenno)
        self.assertIn("19/19", proverenno.stdout.decode("utf-8"))
        kopiya = self.papka / "kopiya"
        shutil.copytree(KOREN, kopiya, ignore=shutil.ignore_patterns(".git", ".venv", "__pycache__"))
        ishodnik = kopiya / ISHODNYI_CSV.relative_to(KOREN)
        dannye = ishodnik.read_bytes()
        stroka = dannye.splitlines(keepends=True)[1]
        novaya = stroka.replace(b",50.0,", b",999999.0,", 1)
        self.assertNotEqual(stroka, novaya)
        ishodnik.write_bytes(dannye.replace(stroka, novaya, 1))
        skripty_kopii = kopiya / SKRIPTY.relative_to(KOREN)
        rezultat = self.cli("proverit_ishodniki.py", put_skriptov=skripty_kopii)
        self.assertNotEqual(rezultat.returncode, 0)
        self.assertIn(ISHODNYI_CSV.name, (rezultat.stdout + rezultat.stderr).decode("utf-8", errors="replace"))
        self.assertTrue((kopiya / MANIFEST).is_file())

    def test_polnaya_regeneratsiya(self):
        import matplotlib.image as mpimg
        # Рабочая папка процесса не совпадает с корнем проекта.
        do = {p: otpechatok(p) for p in (ISHODNYI_CSV, CSV_PO_RUSSKI, KONSOL, CSV_KADROV)}
        self.assertEqual(snimok_papki(self.vyvod), {})
        for skript in ("raschet_teorii.py", "analiz_poleta_ksp.py", "grafik_vysoty.py",
                       "grafik_skorosti.py", "sravnenie_skorostei.py"):
            with self.subTest(skript=skript):
                self.uspeh(self.cli(skript, "--output-dir", self.vyvod))
        fakt = snimok_papki(self.vyvod)
        self.assertEqual(set(fakt), REZULTATY)
        # Побайтное сравнение с опубликованными файлами имеет смысл только
        # в фиксированном окружении: версии шрифтов и Matplotlib влияют на PNG.
        if os.environ.get("GELIOS_STRICT_BYTES") == "1":
            opublikovano = {p: otpechatok(KOREN / "06_rezultaty" / p) for p in REZULTATY}
            self.assertEqual(fakt, opublikovano)
        for imya in sorted(fakt):
            put = self.vyvod / imya
            with self.subTest(fail=imya):
                if put.suffix == ".png":
                    risunok = mpimg.imread(put)
                    self.assertGreater(min(risunok.shape[:2]), 100)
                else:
                    razdelitel = ";" if "sravnenie/" in imya else ","
                    self.assertGreater(len(prochitat_csv(put, razdelitel)), 1)
        # Другой путь сам по себе не меняет идентичность исходной консоли.
        konsol_kopiya = self.papka / "konsol_kopiya.txt"
        shutil.copyfile(KONSOL, konsol_kopiya)
        russkii_vyvod = self.papka / "rezultaty_ru"
        for skript in ("analiz_poleta_ksp.py", "grafik_vysoty.py", "grafik_skorosti.py"):
            argumenty = ["--output-dir", russkii_vyvod, "--telemetry", CSV_PO_RUSSKI]
            if skript == "analiz_poleta_ksp.py":
                argumenty += ["--console", konsol_kopiya]
            self.uspeh(self.cli(skript, *argumenty))
        self.assertEqual(snimok_papki(russkii_vyvod), {p: fakt[p] for p in IZ_TELEMETRII})
        self.assertEqual({p: otpechatok(p) for p in do}, do)


if __name__ == "__main__":
    unittest.main()
