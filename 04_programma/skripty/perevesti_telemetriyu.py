"""Создать копию CSV с русскими заголовками; исходные строки не изменяются."""
import argparse
from pathlib import Path
import _podgotovka
from gelios.dannye_gelios import perevesti_zagolovok_csv

if __name__ == "__main__":
    _podgotovka.kodirovka_vyvoda()
    parser_argumentov = argparse.ArgumentParser(description=__doc__)
    parser_argumentov.add_argument("istochnik", type=Path, help="Исходный CSV")
    parser_argumentov.add_argument("kopiya", type=Path, help="Новый CSV с русскими заголовками")
    argumenty = parser_argumentov.parse_args()
    _podgotovka.vypolnit_cli(perevesti_zagolovok_csv, argumenty.istochnik, argumenty.kopiya)
    print(f"Создана копия: {argumenty.kopiya}")
