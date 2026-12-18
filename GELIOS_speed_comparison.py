"""Сравнение скоростей и Δv: расчёт Кербина и оценки по записи игры."""
import csv
import matplotlib.pyplot as plt
from gelios_data import RESULTS, FIGURES
if __name__ == "__main__":
    with (RESULTS / "Сравнение_расчёта_с_KSP.csv").open(encoding="utf-8-sig",newline="") as f:
        rows=list(csv.reader(f,delimiter=";"))[1:]
    labels=[r[0] for r in rows]
    delta=[float(r[2])-float(r[1]) for r in rows]
    fig,ax=plt.subplots(figsize=(8,4.4),layout="constrained")
    ax.barh(labels,delta,color="#176b87")
    ax.invert_yaxis()
    ax.set(xlabel="Оценка по видео − расчёт, м/с",title="Кербин: разность расчёта и оценки по видео")
    ax.text(.02,.06,"Округлённые оценки одного запуска. Погрешность считывания неизвестна.",transform=ax.transAxes,fontsize=9)
    ax.set_ylim(len(rows)+.35,-.6)
    ax.grid(axis="x",alpha=.22)
    fig.savefig(FIGURES/"comparison_ksp.png",dpi=190,bbox_inches="tight")
    plt.close(fig)
