"""Офлайн-проверка. Реального соединения с игрой нет."""
import csv
import inspect
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch
from types import SimpleNamespace
from contextlib import chdir
from KSP import gelios_flight as f
from krpc.ksp.spacecenter import AutoPilot

class Check(unittest.TestCase):
    def test_api(self):
        self.assertIn('timeout', inspect.signature(AutoPilot.wait).parameters)
        self.assertIsInstance(AutoPilot.error, property)

    def test_control(self):
        for error in (TimeoutError("поворот"), 10, float('nan')):
            m = f.Mission.__new__(f.Mission)
            m.ship = Mock()
            m.ship.control.throttle = 1
            m.pilot = Mock()
            def wait(timeout):
                self.assertEqual(timeout, 30)
                self.assertEqual(m.ship.control.throttle, 0)
                if isinstance(error, Exception):
                    raise error
                m.pilot.error = error
            m.pilot.wait.side_effect = wait
            condition = Mock()
            with self.assertRaises((TimeoutError, RuntimeError)):
                m.burn('Проверка', condition)
            condition.assert_not_called()
            self.assertEqual(m.ship.control.throttle, 0)

        m.pilot.wait.side_effect = TimeoutError("поворот на спуске")
        m.ship.control.throttle = 1
        m.retrograde()
        self.assertEqual(m.ship.control.throttle, 0)

    def test_exit(self):
        for checked in [False, True]:
            for err in (RuntimeError("отказ"), KeyboardInterrupt()):
                with tempfile.TemporaryDirectory() as tmp, chdir(tmp), patch.object(f.krpc,'connect') as connect, patch.object(f,'Mission') as mission:
                    m = mission.return_value
                    m.ascent.side_effect = err
                    with self.assertRaises((RuntimeError, SystemExit)) as caught:
                        f.main(checked)
                    if isinstance(err, KeyboardInterrupt):
                        self.assertEqual(caught.exception.code, 130)
                    self.assertEqual(m.ship.control.throttle, 0)
                    connect.return_value.close.assert_called_once()
                    m.hohmann_transfer.assert_not_called()

    def test_process(self):
        import subprocess, sys
        stub = """import sys
from unittest.mock import Mock
sys.path.insert(0,sys.argv[1])
from KSP import gelios_flight as f
f.krpc.connect=Mock()
f.Mission=Mock()
f.Mission.return_value.ascent.side_effect=RuntimeError('test failure')
f.main(checked=sys.argv[2]=='checked')
"""
        for mode in ('short','checked'):
            with tempfile.TemporaryDirectory() as tmp:
                result=subprocess.run([sys.executable,'-c',stub,str(Path(__file__).resolve().parent),mode],
                                      cwd=tmp,capture_output=True,timeout=20)
                self.assertEqual(result.returncode,1)
                self.assertIn(b'RuntimeError: test failure',result.stderr)

    def test_evidence(self):
        folder = Path(__file__).parent / 'Reports' / 'Results'
        with (folder/'telemetria_213607.csv').open(encoding='utf-8-sig') as file:
            rows = list(csv.DictReader(file))
        self.assertEqual((len(rows), len(rows[0])), (2086,17))
        total = 0
        for stage, start, end in [('Первый импульс Гомана',2580.36,2590.74),('Второй импульс Гомана',4520.62,4528.74)]:
            burn = [r for r in rows if r['stage']==stage]
            for r,t in [(burn[0],start),(burn[-1],end)]:
                self.assertEqual((float(r['t_s']),float(r['thrust_N'])),(t,60000))
            for a,b in zip(burn,burn[1:]):
                total += (float(b['t_s'])-float(a['t_s']))*sum(float(x['thrust_N'])/float(x['mass_kg']) for x in (a,b))/2
        self.assertEqual(round(total,3),451.799)
        peak = max((x for x in rows if x['stage']=='Пассивный вход'),key=lambda x:float(x['dynamic_pressure_pa']))
        self.assertEqual([float(peak[k]) for k in ('t_s','dynamic_pressure_pa','altitude_m','surface_altitude_m')],[6971.52,13832.5,23709.8,23407.9])
        self.assertEqual(round(float(next(x for x in rows if x['parachute_states'].endswith('.armed'))['altitude_m'])/1000,3),50.877)
        self.assertEqual((float(rows[-1]['altitude_m']),float(rows[-1]['surface_speed_ms'])),(11.5,5.93))
        self.assertIn('VesselSituation.splashed',(folder/'Консоль_213607.txt').read_text('utf8'))
        from Reports.Model.gelios_orbit_model import altitude_km
        self.assertEqual(altitude_km(burn[-1]['apoapsis_m']), '809.742')
        table=(folder/'earth_ksp_comparison.csv').read_text('utf-8-sig')
        for s in ('332,791','47,235','503,044','32,144','500,4','451,799','32,165'):
            self.assertIn(s,table)
        self.assertNotIn('KSP минус Земля',table)

if __name__=='__main__':
    unittest.main()

