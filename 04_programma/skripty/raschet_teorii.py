"""Земное выведение и аналитический переход. Не читает журналы KSP."""
import argparse
from pathlib import Path
import _podgotovka
from gelios.modeli.vyvedenie_zemlya import main as raschet_zemnogo_vyvedeniya
from gelios.modeli.perehod_i_eksperiment import rezultaty_teorii
from gelios.puti import REZULTATY, sohranit_nabor


def main():
    parser_argumentov = argparse.ArgumentParser(description=__doc__)
    parser_argumentov.add_argument("--output-dir", type=Path, default=REZULTATY,
                        help="Корневой каталог результатов (teoriya/…)" )
    argumenty = parser_argumentov.parse_args()
    with sohranit_nabor(argumenty.output_dir) as vremennaya:
        raschet_zemnogo_vyvedeniya(vremennaya)
        rezultaty_teorii(vremennaya)


if __name__ == "__main__":
    _podgotovka.vypolnit_cli(main)
