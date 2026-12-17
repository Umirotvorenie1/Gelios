"""График выведения по данным KSP."""
from gelios_data import ascent_series
if __name__ == "__main__":
    ascent_series("surface_speed_ms", "ksp_ascent_speed.png", "Скорость относительно поверхности, м/с")
