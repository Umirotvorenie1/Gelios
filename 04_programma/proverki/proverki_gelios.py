"""Офлайн-проверка. Реального соединения с игрой нет."""
import csv
import inspect
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch
from types import SimpleNamespace
from contextlib import chdir
import sys
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "04_programma"))
sys.path.insert(0, str(ROOT / "04_programma/skripty"))
sys.path.insert(0, str(ROOT / "05_eksperiment_ksp" / "avtopilot"))
import polet_gelios as kontroller
from gelios.puti import ISHODNYI_CSV, KONSOL, REZULTATY
from krpc.ksp.spacecenter import AutoPilot

class Proverki(unittest.TestCase):
    def test_api(self):
        self.assertIn('timeout', inspect.signature(AutoPilot.wait).parameters)
        self.assertIsInstance(AutoPilot.error, property)

    def test_control(self):
        for error in (TimeoutError("поворот"), 10, float('nan')):
            missiya = kontroller.Missiya.__new__(kontroller.Missiya)
            missiya.ship = Mock()
            missiya.ship.control.throttle = 1
            missiya.pilot = Mock()
            def wait(timeout):
                self.assertEqual(timeout, 30)
                self.assertEqual(missiya.ship.control.throttle, 0)
                if isinstance(error, Exception):
                    raise error
                missiya.pilot.error = error
            missiya.pilot.wait.side_effect = wait
            condition = Mock()
            with self.assertRaises((TimeoutError, RuntimeError)):
                missiya.vypolnit_razgon('Проверка', condition)
            condition.assert_not_called()
            self.assertEqual(missiya.ship.control.throttle, 0)

        missiya.pilot.wait.side_effect = TimeoutError("поворот на спуске")
        missiya.ship.control.throttle = 1
        missiya.orientirovat_protiv_dvizheniya()
        self.assertEqual(missiya.ship.control.throttle, 0)

    def test_exit(self):
        for checked in [False, True]:
            for err in (RuntimeError("отказ"), KeyboardInterrupt()):
                with tempfile.TemporaryDirectory() as tmp, chdir(tmp), patch.object(kontroller.krpc,'connect') as connect, patch.object(kontroller,'Missiya') as mission:
                    missiya = mission.return_value
                    missiya.vyvedenie.side_effect = err
                    with self.assertRaises((RuntimeError, SystemExit)) as caught:
                        kontroller.main(checked)
                    if isinstance(err, KeyboardInterrupt):
                        self.assertEqual(caught.exception.code, 130)
                    self.assertEqual(missiya.ship.control.throttle, 0)
                    connect.return_value.close.assert_called_once()
                    missiya.perehod_gomana.assert_not_called()

    def test_process(self):
        import subprocess, sys
        stub = """import sys
from unittest.mock import Mock
sys.path.insert(0,sys.argv[1])
import polet_gelios as f
f.krpc.connect=Mock()
f.Missiya=Mock()
f.Missiya.return_value.vyvedenie.side_effect=RuntimeError('test failure')
f.main(checked=sys.argv[2]=='checked')
"""
        for rezhim in ('short','checked'):
            with tempfile.TemporaryDirectory() as tmp:
                rezultat=subprocess.run([sys.executable,'-c',stub,str(ROOT / '05_eksperiment_ksp/avtopilot'),rezhim],
                                      cwd=tmp,capture_output=True,timeout=20)
                self.assertEqual(rezultat.returncode,1)
                self.assertIn(b'RuntimeError: test failure',rezultat.stderr)

    def test_evidence(self):
        papka = REZULTATY / 'sravnenie'
        with ISHODNYI_CSV.open(encoding='utf-8-sig') as fail:
            stroki = list(csv.DictReader(fail))
        self.assertEqual((len(stroki), len(stroki[0])), (2086,17))
        summa = 0
        for etap, start, end in [('Первый импульс Гомана',2580.36,2590.74),('Второй импульс Гомана',4520.62,4528.74)]:
            razgon = [r for r in stroki if r['stage']==etap]
            for r,t in [(razgon[0],start),(razgon[-1],end)]:
                self.assertEqual((float(r['t_s']),float(r['thrust_N'])),(t,60000))
            for a,b in zip(razgon,razgon[1:]):
                summa += (float(b['t_s'])-float(a['t_s']))*sum(float(x['thrust_N'])/float(x['mass_kg']) for x in (a,b))/2
        self.assertEqual(round(summa,3),451.799)
        maksimum = max((x for x in stroki if x['stage']=='Пассивный вход'),key=lambda x:float(x['dynamic_pressure_pa']))
        self.assertEqual([float(maksimum[k]) for k in ('t_s','dynamic_pressure_pa','altitude_m','surface_altitude_m')],[6971.52,13832.5,23709.8,23407.9])
        self.assertEqual(round(float(next(x for x in stroki if x['parachute_states'].endswith('.armed'))['altitude_m'])/1000,3),50.877)
        self.assertEqual((float(stroki[-1]['altitude_m']),float(stroki[-1]['surface_speed_ms'])),(11.5,5.93))
        self.assertIn('VesselSituation.splashed',KONSOL.read_text('utf8'))
        from gelios.modeli.model_orbity import vysota_km
        self.assertEqual(vysota_km(razgon[-1]['apoapsis_m']), '809.742')
        table=(papka/'sravnenie_rascheta_i_ksp.csv').read_text('utf-8-sig')
        for s in ('332,791','47,235','503,044','32,144','500,4','451,799','32,165'):
            self.assertIn(s,table)
        self.assertNotIn('KSP минус Земля',table)

    def test_api08(self):
        from krpc.ksp.spacecenter import Flight, Orbit, Parachute, Decoupler, Vessel, Stage, SpaceCenter
        for cls, methods in [
            (Flight, "mean_altitude surface_altitude vertical_speed static_pressure speed dynamic_pressure"),
            (Orbit, "radius_at time_to_periapsis apoapsis_altitude periapsis_altitude"),
            (Parachute, "arm deploy armed deployed state safe_state"),
            (Decoupler, "decouple attached_part decoupled"), (Stage, "delta_v"),
            (Vessel, "stages orbital_reference_frame surface_velocity_reference_frame"),
            (SpaceCenter, "warp_to")]:
            for attr in methods.split():
                self.assertTrue(hasattr(cls, attr), attr)
        for prop in (AutoPilot.engaged, AutoPilot.reference_frame, Parachute.deploy_altitude):
            self.assertIsNotNone(prop.fset)

    def test_transfer(self):
        import math
        from gelios.modeli.model_orbity import PLANETY, raschet_perehoda, raschet_shoda
        for planeta, ozhidaemoe in [('earth', (332.791,47.235,214.581)), ('kerbin',(503.044,32.144,336.968))]:
            b = PLANETY[planeta]
            plan = raschet_perehoda(b, 200000, 800000)
            r1, r2 = b.radius_m + 200000, b.radius_m + 800000
            # Контроль скоростей через удельный момент импульса эллипса.
            h = math.sqrt(2*b.mu_m3_s2*r1*r2/(r1+r2))
            self.assertAlmostEqual(plan.v1_circular_m_s + plan.dv1_m_s, h/r1)
            self.assertAlmostEqual(plan.v2_circular_m_s - plan.dv2_m_s, h/r2)
            rezultat = plan.dv1_m_s + plan.dv2_m_s, plan.transfer_time_s/60, raschet_shoda(b, r2, 30000)
            self.assertEqual(tuple(round(x,3) for x in rezultat), ozhidaemoe)
            with self.assertRaises(ValueError):
                raschet_perehoda(b, 800000, 200000)
            with self.assertRaises(ValueError):
                raschet_perehoda(b, float('nan'), 800000)
        with self.assertRaises(ValueError):
            raschet_shoda(b, float('inf'), 30000)

    def test_earth(self):
        import math
        from gelios.modeli.vyvedenie_zemlya import raschet_vyvedeniya, MU, R
        vysoty = []
        for shag in (0.25, 0.125):
            stroki, impuls = raschet_vyvedeniya(dt=shag)
            t, phase, sostoyanie = stroki[-1]
            r = math.hypot(*sostoyanie[:2])
            vysoty.append((r-R)/1000)
            self.assertEqual(phase,'Круговая орбита')
            self.assertAlmostEqual(math.hypot(*sostoyanie[2:4]), math.sqrt(MU/r), places=5)
            self.assertAlmostEqual(sostoyanie[0]*sostoyanie[2] + sostoyanie[1]*sostoyanie[3], 0, places=3)
            self.assertEqual(round(impuls,2),1329.85)
            self.assertEqual(round((r-R)/1000,3),199.998)
        self.assertLess(abs(vysoty[0]-vysoty[1]),0.001)

    def test_boundary(self):
        orbit = SimpleNamespace(time_to_periapsis=200, radius_at=lambda ut: 770000 - 1000*(ut-40))
        self.assertAlmostEqual(kontroller.vremya_peresecheniya(orbit,40,670000),140,delta=0.2)
        self.assertEqual(kontroller.vremya_peresecheniya(orbit,150,670000),150)
        with self.assertRaises(RuntimeError):
            kontroller.vremya_peresecheniya(orbit,40,500000)
        orbit.time_to_periapsis = float("inf")
        with self.assertRaises(RuntimeError):
            kontroller.vremya_peresecheniya(orbit,40,670000)
        orbit.time_to_periapsis = 200
        orbit.radius_at = lambda ut: float("nan")
        with self.assertRaises(RuntimeError):
            kontroller.vremya_peresecheniya(orbit,40,670000)

    def test_entry_gate(self):
        for checked in [False, True]:
            missiya = kontroller.Missiya.__new__(kontroller.Missiya)
            missiya.checked = checked
            missiya.body = SimpleNamespace(atmosphere_depth=70000)
            missiya.planet = SimpleNamespace(radius_m=600000)
            missiya.center = SimpleNamespace(ut=40)
            missiya.ship = SimpleNamespace(orbit=SimpleNamespace(time_to_periapsis=200, radius_at=lambda ut: 770000-1000*(ut-40)))
            missiya.flight = SimpleNamespace(mean_altitude=170000, vertical_speed=-1000, static_pressure=0.)
            missiya.nayti_parashyuty = lambda: []
            missiya.orientirovat_protiv_dvizheniya = missiya.otdelit_stupen = missiya.zapisat_telemetriyu = missiya.proverit_zapas = lambda *a: None
            missiya.ozhidat_sobytie = lambda remaining: self.assertAlmostEqual(remaining(),10,delta=0.2)
            def poll(outside, etap, *args):
                if etap != "Ожидание входа":
                    return
                self.assertTrue(outside())
                missiya.flight.mean_altitude = 70000
                missiya.flight.vertical_speed = 10
                self.assertTrue(outside())
                missiya.flight.vertical_speed = -100
                self.assertFalse(outside())
                missiya.flight.mean_altitude = 70001
                missiya.flight.static_pressure = 0.01
                self.assertFalse(outside())
                missiya.flight.mean_altitude = float('nan')
                with self.assertRaises(RuntimeError):
                    outside()
                missiya.flight.mean_altitude = 69999
            missiya.ozhidat_snizheniya = poll
            missiya.vhod_v_atmosferu()

    def test_stalled_clock(self):
        missiya = kontroller.Missiya.__new__(kontroller.Missiya)
        with self.assertRaises(RuntimeError):
            missiya.ozhidat_sobytie(lambda: float("nan"))
        with patch.object(kontroller.time, "monotonic", side_effect=[0,0,131]), patch.object(kontroller.time, "sleep"):
            with self.assertRaises(TimeoutError):
                missiya.ozhidat_sobytie(lambda: 10)

    def test_frames(self):
        papka = REZULTATY / 'sravnenie'
        def table(imya):
            with (papka/imya).open(encoding="utf-8-sig",newline="") as stream:
                return list(csv.DictReader(stream,delimiter=";"))
        stroki = table("sravnenie_rascheta_s_ksp_kadry.csv")
        view = table("tablitsa_sravneniya.csv")
        self.assertEqual(len(stroki),4)
        self.assertEqual(len(view),4)
        for stroka, drugaya in zip(stroki,view):
            self.assertEqual({k:v.replace('.',',') for k,v in stroka.items()}, {k:v.replace('.',',') for k,v in drugaya.items()})
            teoriya = float(stroka["Расчет Кербина, м/с"])
            pervoe = float(stroka["Первое показание, м/с"])
            vtoroe = stroka["Второе показание, м/с"]
            znachenie = pervoe
            if vtoroe:
                znachenie = float(vtoroe) - pervoe
                self.assertAlmostEqual(znachenie,float(stroka["Изменение со знаком, м/с"]))
            self.assertAlmostEqual(abs(znachenie),float(stroka["Экран, модуль, м/с"]))
            raznost = abs(abs(znachenie)-teoriya)
            self.assertAlmostEqual(raznost,float(stroka["Разность по модулю, м/с"]))
            self.assertEqual(round(100*raznost/teoriya,2),float(stroka["Расхождение, %"]))


    def test_bad_ascent_inputs(self):
        from gelios.modeli.vyvedenie_zemlya import raschet_vyvedeniya
        for shag in (0, -0.25, float("nan"), float("inf")):
            with self.subTest(shag=shag), self.assertRaises(ValueError):
                raschet_vyvedeniya(dt=shag)
        for vremya_povorota in (8, 0, float("nan"), float("inf")):
            with self.subTest(vremya_povorota=vremya_povorota), self.assertRaises(ValueError):
                raschet_vyvedeniya(vremya_povorota=vremya_povorota)

    def test_tsiolkovsky_invalid_numbers(self):
        from formula_tsiolkovskogo import raschet_delta_v
        for args in ((float("inf"),4000,300), (float("inf"),float("inf"),300),
                     (5000,4000,float("nan")), (0,0,300)):
            with self.subTest(args=args), self.assertRaises(ValueError):
                raschet_delta_v(*args)
        self.assertAlmostEqual(raschet_delta_v(5000,4000,300), 656.48721225, places=5)
        self.assertEqual(raschet_delta_v(5000,5000,300), 0)

    def test_telemetry_validation(self):
        from gelios.modeli.model_orbity import sravnit_telemetriyu, PLANETY
        from gelios.dannye_gelios import chitat_telemetriyu
        stroki = chitat_telemetriyu(ISHODNYI_CSV)
        stroka = dict(next(r for r in stroki if r["stage"] == "Второй импульс Гомана"))
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)/"test.csv"
            for pole in ("orbital_speed_ms", "altitude_m", "thrust_N", "t_s"):
                povrezhdennaya_stroka = dict(stroka); povrezhdennaya_stroka[pole] = "NaN"
                with p.open("w", encoding="utf-8", newline="") as vyvod:
                    w = csv.DictWriter(vyvod, fieldnames=list(stroka)); w.writeheader(); w.writerow(povrezhdennaya_stroka)
                with self.subTest(pole=pole), self.assertRaisesRegex(ValueError, pole):
                    sravnit_telemetriyu(p, PLANETY["kerbin"], 800_000)
            with p.open("w", encoding="utf-8") as vyvod:
                vyvod.write("stage,t_s\nВторой импульс Гомана,1\n")
            with self.assertRaisesRegex(ValueError, "отсутствуют поля"):
                sravnit_telemetriyu(p, PLANETY["kerbin"], 800_000)

    def test_ascent_gap(self):
        import math
        from gelios.dannye_gelios import chitat_telemetriyu, ryady_s_probelami
        stroki = [r for r in chitat_telemetriyu() if r['stage'] == 'Выведение']
        t, h = ryady_s_probelami(stroki, ('t_s','altitude_m'))
        gaps = [i for i, x in enumerate(t) if math.isnan(x)]
        self.assertEqual(len(gaps), 1)
        i = gaps[0]
        self.assertEqual((t[i-1], t[i+1]), (116.66,121.00))
        self.assertTrue(math.isnan(h[i]))
        self.assertEqual(len(stroki), 1627)

    def test_console_named_parser(self):
        from gelios.dannye_gelios import delta_v_iz_konsoli, vysoty_iz_konsoli
        tekst = KONSOL.read_text(encoding="utf-8-sig")
        tekst = "Служебное сообщение\n" + tekst.replace("Апоцентр: 810", "Строка для проверки\nАпоцентр: 810")
        self.assertEqual(delta_v_iz_konsoli("Первый импульс Гомана", tekst), 268.4)
        self.assertEqual(vysoty_iz_konsoli("Второй импульс Гомана", tekst), (810.19,802.97))
        with self.assertRaisesRegex(ValueError, "Несуществующий"):
            delta_v_iz_konsoli("Несуществующий", tekst)

    def test_screen_data_order_independent(self):
        from sravnenie_skorostei import chitat_tablicu
        source = REZULTATY / 'sravnenie' / 'sravnenie_rascheta_s_ksp_kadry.csv'
        vernye = chitat_tablicu(source)
        with source.open(encoding="utf-8-sig", newline="") as stream:
            chitatel = csv.DictReader(stream, delimiter=";"); stroki = list(chitatel); names = list(reversed(chitatel.fieldnames))
        with tempfile.TemporaryDirectory() as tmp:
            put = Path(tmp)/"table.csv"
            with put.open("w", encoding="utf-8", newline="") as stream:
                writer = csv.DictWriter(stream, fieldnames=names, delimiter=";")
                writer.writeheader(); writer.writerows(reversed(stroki))
            rezultat = chitat_tablicu(put)
            self.assertEqual([(r["Показатель"],dv,p) for r,dv,p in rezultat],
                             [(r["Показатель"],dv,p) for r,dv,p in reversed(vernye)])

    def test_theory_without_telemetry(self):
        from gelios.modeli.perehod_i_eksperiment import rezultaty_teorii
        with tempfile.TemporaryDirectory() as tmp, patch("gelios.modeli.perehod_i_eksperiment.chitat_telemetriyu", side_effect=AssertionError("теория читает журнал")):
            rezultaty_teorii(Path(tmp))
            self.assertTrue((Path(tmp)/"teoriya/raschet_perehoda_zemlya.csv").is_file())
            self.assertFalse((Path(tmp)/"sravnenie").exists())

    def test_orbit_guard_contract(self):
        # Исторический защитный порог оставлен неизменным и не доказывает круговость.
        missiya = kontroller.Missiya.__new__(kontroller.Missiya)
        missiya.ship = SimpleNamespace(orbit=SimpleNamespace(eccentricity=.125,
                       apoapsis_altitude=1_200_000., periapsis_altitude=800_000.))
        self.assertFalse(missiya.proverit_orbitu(800_000.))
        missiya.ship.orbit.apoapsis_altitude = 800_500.
        missiya.ship.orbit.eccentricity = 0.00018
        self.assertTrue(missiya.proverit_orbitu(800_000.))
        missiya.ship.orbit.periapsis_altitude = 797_999.
        with self.assertRaises(RuntimeError):
            missiya.proverit_orbitu(800_000.)


    def test_korotkii_razgon(self):
        import io
        from contextlib import redirect_stdout
        from gelios.dannye_gelios import delta_v_iz_konsoli, vysoty_iz_konsoli

        missiya = kontroller.Missiya.__new__(kontroller.Missiya)
        missiya.ship = Mock(thrust=100, mass=10, available_thrust=100)
        missiya.ship.orbit = SimpleNamespace(apoapsis_altitude=801000, periapsis_altitude=800000, eccentricity=.00036)
        missiya.pilot = Mock(error=0)
        missiya.center = SimpleNamespace(ut=0)
        missiya.zapisat_telemetriyu = Mock()
        etap = "Второй импульс Гомана"
        for intervaly in ([1], [.2, .5, 1]):
            missiya.center.ut = 0
            otmetki = iter(intervaly)
            def shag(dt):
                missiya.center.ut = next(otmetki)
            log = io.StringIO()
            with patch.object(kontroller.time, "sleep", side_effect=shag), redirect_stdout(log):
                dv = missiya.vypolnit_razgon(etap, lambda: missiya.center.ut < 1)
                missiya.proverit_orbitu(800000)
            self.assertAlmostEqual(dv, 10)
            self.assertEqual(missiya.ship.control.throttle, 0)
            self.assertEqual(delta_v_iz_konsoli(etap, log.getvalue()), 10)
            self.assertEqual(vysoty_iz_konsoli(etap, log.getvalue()), (801, 800))

    def test_perehod_i_zhurnal(self):
        import io
        from gelios.modeli.model_orbity import PLANETY, raschet_perehoda
        from gelios.dannye_gelios import konechnoe_chislo
        from formula_tsiolkovskogo import raschet_delta_v

        potok = io.StringIO()
        missiya = kontroller.Missiya(center=Mock(), file=potok, checked=False)
        self.assertIs(missiya.file, potok)
        self.assertEqual(next(csv.reader(io.StringIO(potok.getvalue()))), list(kontroller.FIELDS))
        perehod = raschet_perehoda(PLANETY["kerbin"], 200000, 800000)
        self.assertAlmostEqual(perehod.dv1_m_s + perehod.dv2_m_s, 503.044, places=3)
        self.assertAlmostEqual(raschet_delta_v(5000, 4000, 300), 656.487212, places=5)
        with self.assertRaisesRegex(ValueError, "требуется число"):
            konechnoe_chislo("не число", "проверка")

    def test_russkie_zagolovki_telemetrii(self):
        from gelios.puti import ISHODNYI_CSV, CSV_PO_RUSSKI
        from gelios.dannye_gelios import POLYA_TELEMETRII_RU, chitat_telemetriyu, perevesti_zagolovok_csv
        from gelios.modeli.model_orbity import PLANETY, sravnit_telemetriyu
        original = ISHODNYI_CSV.read_bytes()
        kopiya = CSV_PO_RUSSKI.read_bytes()
        staryi, _, dannye = original.partition(b"\n")
        novyi, _, dannye_ru = kopiya.partition(b"\n")
        self.assertEqual(len(POLYA_TELEMETRII_RU), 17)
        self.assertEqual(novyi, ",".join(POLYA_TELEMETRII_RU[pole] for pole in staryi.decode().strip().split(",")).encode() + b"\r")
        self.assertEqual(dannye, dannye_ru)
        self.assertEqual(chitat_telemetriyu(ISHODNYI_CSV), chitat_telemetriyu(CSV_PO_RUSSKI))
        self.assertEqual(sravnit_telemetriyu(ISHODNYI_CSV, PLANETY["kerbin"], 800000).splitlines()[1:],
                         sravnit_telemetriyu(CSV_PO_RUSSKI, PLANETY["kerbin"], 800000).splitlines()[1:])
        with tempfile.TemporaryDirectory() as vremennaya_papka:
            put_kopii = Path(vremennaya_papka) / "ru.csv"
            perevesti_zagolovok_csv(ISHODNYI_CSV, put_kopii)
            self.assertEqual(put_kopii.read_bytes(), kopiya)
            with self.assertRaises(FileExistsError):
                perevesti_zagolovok_csv(ISHODNYI_CSV, put_kopii)
        self.assertEqual(ISHODNYI_CSV.read_bytes(), original)
        self.assertTrue(hasattr(kontroller.Missiya, "proverit_orbitu"))


if __name__=='__main__':
    unittest.main()
