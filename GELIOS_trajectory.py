"""Траектория учебного выведения и переходного эллипса вокруг Земли."""
from GELIOS_Model_Comp import ascent
from pathlib import Path
import runpy
if __name__ == "__main__":
    ascent()
    runpy.run_path(str(Path(__file__).parent / "Reports/Model/earth_hohmann_experiment.py"), run_name="__main__")
