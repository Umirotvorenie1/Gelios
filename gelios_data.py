"""Чтение сохранённого лога и простые графики проекта."""
import csv
from pathlib import Path
ROOT = Path(__file__).resolve().parent
RESULTS = ROOT / "Reports" / "Results"
FIGURES = RESULTS / "figures"

def read_telemetry():
    with (RESULTS / "telemetria_213607.csv").open(encoding="utf-8-sig", newline="") as file:
        return list(csv.DictReader(file))

def ascent_series(field, target, ylabel):
    import matplotlib.pyplot as plt
    rows = [r for r in read_telemetry() if r["stage"] == "Выведение"]
    plt.plot([float(r["t_s"]) for r in rows], [float(r[field]) for r in rows], color="#176b87")
    plt.xlabel("Время полёта, с")
    plt.ylabel(ylabel)
    plt.title("Активное выведение: запись KSP")
    plt.grid(alpha=.22)
    plt.tight_layout()
    FIGURES.mkdir(parents=True, exist_ok=True)
    plt.savefig(FIGURES / target, dpi=190)
    plt.close()
