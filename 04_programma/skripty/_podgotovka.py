"""Позволяет запускать учебные CLI непосредственно из папки skripty."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from gelios.cli import kodirovka_vyvoda, vypolnit_cli
