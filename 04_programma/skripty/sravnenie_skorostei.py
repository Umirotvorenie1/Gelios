"""Сопоставление показаний орбитальной скорости с округлённым расчётом Кербина."""
import argparse
import csv
from pathlib import Path
import matplotlib.pyplot as plt
import _podgotovka
from gelios.dannye_gelios import konechnoe_chislo
from gelios.puti import CSV_KADROV, REZULTATY, papka_rezultatov, sohranit_nabor
from gelios.proishozhdenie import SHA_KADROV_213607, sovpadaet_sha


def chitat_tablicu(istochnik):
    """Сохраняет порядок строк и подписи; не изменяет исходные показания."""
    trebuetsya = {"Показатель", "Расчет Кербина, м/с", "Экран, модуль, м/с", "Первое показание, м/с",
                "Второе показание, м/с", "Начало, мин:с", "Конец, мин:с", "Видео", "Режим"}
    with Path(istochnik).open(encoding="utf-8-sig", newline="") as f:
        chitatel = csv.DictReader(f, delimiter=";", strict=True)
        try:
            imena = chitatel.fieldnames or []
        except csv.Error as oshibka:
            raise ValueError(f"{Path(istochnik).name}: ошибка заголовка CSV: {oshibka}") from oshibka
        if len(set(imena)) != len(imena) or any(not x.strip() for x in imena):
            raise ValueError("Пустые или неоднозначные заголовки таблицы кадров")
        otsutstvuyut = trebuetsya - set(chitatel.fieldnames or ())
        if otsutstvuyut:
            raise ValueError(f"Нет полей: {', '.join(sorted(otsutstvuyut))}")
        stroki = []
        try:
            for stroka in chitatel:
                if None in stroka:
                    raise ValueError(f"Строка {chitatel.line_num}: лишнее поле")
                for pole, znachenie in stroka.items():
                    if znachenie is None:
                        raise ValueError(f"Строка {chitatel.line_num}: отсутствует поле {pole}")
                    if pole in trebuetsya - {"Второе показание, м/с", "Конец, мин:с"} and not znachenie.strip():
                        raise ValueError(f"Строка {chitatel.line_num}: пустое поле {pole}")
                stroki.append(stroka)
        except csv.Error as oshibka:
            raise ValueError(f"Строка {chitatel.line_num}: ошибка CSV: {oshibka}") from oshibka
    if not stroki:
        raise ValueError("Нет строк экранных измерений")
    izmereniya = []
    for i, stroka in enumerate(stroki, 1):
        def chislo(pole):
            ishodnoe = stroka.get(pole)
            return konechnoe_chislo(ishodnoe.replace(",", ".") if isinstance(ishodnoe, str) else ishodnoe,
                                 f"Строка {i}: {pole}")
        teoriya = chislo("Расчет Кербина, м/с")
        pervoe = chislo("Первое показание, м/с")
        vtoroe = stroka["Второе показание, м/с"].strip()
        if bool(vtoroe) != bool(stroka["Конец, мин:с"].strip()):
            raise ValueError(f"Строка {i}: второе показание и конечное время должны присутствовать вместе")
        vtoraya_skorost = chislo("Второе показание, м/с") if vtoroe else None
        if teoriya <= 0 or pervoe < 0 or (vtoraya_skorost is not None and vtoraya_skorost < 0):
            raise ValueError(f"Строка {i}: некорректное значение скорости (проверяются оба показания)")
        izmenenie = vtoraya_skorost - pervoe if vtoraya_skorost is not None else None
        nablyudaemoe = abs(izmenenie) if izmenenie is not None else pervoe
        def proverit_pole(pole, ozhidaemoe):
            if pole not in stroka:
                return
            if ozhidaemoe is None:
                if stroka[pole].strip():
                    raise ValueError(f"Строка {i}: {pole} должен быть пустым для одиночного показания")
                return
            if abs(chislo(pole) - ozhidaemoe) > 1e-6:
                raise ValueError(f"Строка {i}: контрольное поле {pole} противоречит расчёту")
        proverit_pole("Экран, модуль, м/с", nablyudaemoe)
        proverit_pole("Изменение со знаком, м/с", izmenenie)
        raznost = abs(nablyudaemoe - teoriya)
        protsent = 100 * raznost / teoriya
        proverit_pole("Разность по модулю, м/с", round(raznost, 1))
        proverit_pole("Расхождение, %", round(protsent, 2))
        izmereniya.append((stroka, raznost, protsent))
    return izmereniya


def grafik_sravneniya(papka_vyvoda, istochnik):
    izmereniya = chitat_tablicu(istochnik)
    podpisi = [r["Показатель"] for r, _, _ in izmereniya]
    raznost = [v for _, v, _ in izmereniya]
    maksimum = max(raznost) or 1
    fig, ax = plt.subplots(figsize=(11.5, max(6.4, len(podpisi) * 0.8 + 3.2)))
    fig.subplots_adjust(left=.30, right=.95, top=.80, bottom=.34)
    stolbtsy = ax.barh(podpisi, raznost, color="#333333", height=.5)
    ax.invert_yaxis()
    ax.set_xlim(0, maksimum * 1.45)
    ax.set_xlabel("Модуль разности с округлённым расчётом Кербина, м/с")
    ax.set_axisbelow(True)
    ax.grid(axis="x", alpha=.2)
    ax.spines[["top", "right", "left"]].set_visible(False)
    for stolbets, (_, znachenie, protsent) in zip(stolbtsy, izmereniya):
        podpis = f"{znachenie:.1f} м/с ({protsent:.2f} %)".replace(".", ",")
        ax.text(znachenie + maksimum*.02, stolbets.get_y() + stolbets.get_height()/2, podpis, va="center", weight="bold")
    fig.text(.035,.91,"Расхождение показаний KSP с расчётом для Кербина",fontsize=17,weight="bold")
    podpis_istochnika = ("Один источник: архив опыта 213607. Одиночное показание и модули изменений скорости."
                        if sovpadaet_sha(istochnik, SHA_KADROV_213607)
                        else "Входная таблица: " + Path(istochnik).name + "; принадлежность опыту 213607 не подтверждена.")
    fig.text(.035,.845,podpis_istochnika,fontsize=10)
    vremena = [f"{r['Показатель']}: {r['Начало, мин:с']}" + (f"–{r['Конец, мин:с']}" if r['Конец, мин:с'] else "")
             + f" ({r['Видео']}, {r['Режим']})" for r, _, _ in izmereniya]
    fig.text(.035,.20,"Проценты относительно округлённого расчёта; разность модулей ≠ интеграл тяги.",fontsize=10)
    fig.text(.035,.025,"\n".join(vremena),fontsize=8)
    try:
        with sohranit_nabor(papka_vyvoda) as vremennaya:
            vyvod = papka_rezultatov(vremennaya, "sravnenie")
            fig.savefig(vyvod / "grafiki" / "sravnenie_ksp.png", dpi=180)
    finally:
        plt.close(fig)




# Совместимость с предыдущими версиями и ссылками. Новый код использует русские имена.
def table_data(source):
    """Совместимое старое имя; используйте chitat_tablicu."""
    return chitat_tablicu(source)

def plot_comparison(output_dir, source):
    """Совместимое старое имя; используйте grafik_sravneniya."""
    return grafik_sravneniya(output_dir, source)

if __name__ == "__main__":
    _podgotovka.kodirovka_vyvoda()
    parser_argumentov = argparse.ArgumentParser(description=__doc__)
    parser_argumentov.add_argument("--output-dir", type=Path, default=REZULTATY)
    parser_argumentov.add_argument("--source", type=Path, default=CSV_KADROV)
    argumenty = parser_argumentov.parse_args()
    _podgotovka.vypolnit_cli(grafik_sravneniya, argumenty.output_dir, argumenty.source)
