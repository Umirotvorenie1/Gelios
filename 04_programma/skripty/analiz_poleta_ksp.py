"""Автономный анализ записанного опыта 213607, без запуска KSP."""
import argparse
from pathlib import Path
import _podgotovka
from gelios.modeli.perehod_i_eksperiment import analiz_ksp
from gelios.puti import REZULTATY, ISHODNYI_CSV, KONSOL

if __name__ == "__main__":
    _podgotovka.kodirovka_vyvoda()
    parser_argumentov = argparse.ArgumentParser(description=__doc__)
    parser_argumentov.add_argument("--output-dir", type=Path, default=REZULTATY)
    parser_argumentov.add_argument("--telemetry", type=Path, default=ISHODNYI_CSV)
    parser_argumentov.add_argument("--console", type=Path, default=KONSOL)
    argumenty = parser_argumentov.parse_args()
    _podgotovka.vypolnit_cli(analiz_ksp, argumenty.output_dir, argumenty.telemetry, argumenty.console)
