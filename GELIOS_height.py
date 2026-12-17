"""График выведения по данным KSP."""
from gelios_data import ascent_series
if __name__ == "__main__":
    ascent_series("altitude_m", "ksp_ascent_height.png", "Высота, м")
