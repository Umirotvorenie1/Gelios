"""Два независимых расчётных эксперимента для Земли."""
from Reports.Model.earth_ascent import main as ascent
import runpy
from pathlib import Path
if __name__ == "__main__":
    ascent()
    runpy.run_path(str(Path(__file__).parent / "Reports/Model/earth_hohmann_experiment.py"), run_name="__main__")
