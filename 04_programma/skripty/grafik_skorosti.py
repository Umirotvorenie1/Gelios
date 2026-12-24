"""График выведения по данным KSP."""
import argparse
from pathlib import Path
import _podgotovka
from gelios.dannye_gelios import grafik_vyvedeniya
from gelios.puti import REZULTATY, ISHODNYI_CSV

if __name__ == "__main__":
    _podgotovka.kodirovka_vyvoda()
    parser_argumentov = argparse.ArgumentParser(description=__doc__)
    parser_argumentov.add_argument("--output-dir", type=Path, default=REZULTATY)
    parser_argumentov.add_argument("--telemetry", type=Path, default=ISHODNYI_CSV)
    argumenty = parser_argumentov.parse_args()
    _podgotovka.vypolnit_cli(grafik_vyvedeniya, "surface_speed_ms", "skorost_vyvedeniya_ksp.png", "Скорость относительно поверхности, м/с", argumenty.output_dir, argumenty.telemetry)
