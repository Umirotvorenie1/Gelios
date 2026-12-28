"""Единый понятный вывод ошибок для автономных команд Python."""
import sys


def kodirovka_vyvoda():
    # Работает и при перенаправлении stdout в старом окружении Windows.
    for potok in (sys.stdout, sys.stderr):
        if hasattr(potok, "reconfigure"):
            potok.reconfigure(encoding="utf-8")


def vypolnit_cli(funktsiya, *argumenty, **nastroiki):
    kodirovka_vyvoda()
    try:
        return funktsiya(*argumenty, **nastroiki)
    except (ValueError, OSError, ArithmeticError) as oshibka:
        print(f"Ошибка: {oshibka}", file=sys.stderr)
        raise SystemExit(2) from None
