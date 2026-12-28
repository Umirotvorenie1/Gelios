"""Расчёт манёвров 200 → 800 → перицентр 30 км для Земли и Кербина."""
import sys
import _podgotovka
from gelios.modeli.model_orbity import main

if __name__ == "__main__":
    _podgotovka.vypolnit_cli(main)
