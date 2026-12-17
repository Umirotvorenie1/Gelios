"""Расчёт манёвров 200 → 800 → перицентр 30 км для Земли и Кербина."""
import sys
from Reports.Model.gelios_orbit_model import main
if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    main()
