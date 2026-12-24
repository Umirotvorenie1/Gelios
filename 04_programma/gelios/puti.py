"""Единые пути к исходным и производным данным независимо от текущей папки."""
from pathlib import Path
from contextlib import contextmanager
import os
import shutil
import tempfile

KOREN = Path(__file__).resolve().parents[2]
REZULTATY = KOREN / "06_rezultaty"
TELEMETRIYA = KOREN / "05_eksperiment_ksp" / "telemetriya"
ISHODNYI_CSV = TELEMETRIYA / "telemetriya_213607_ishodnik.csv"
CSV_PO_RUSSKI = TELEMETRIYA / "telemetriya_213607_ru.csv"
KONSOL = TELEMETRIYA / "konsol_213607.txt"
CSV_KADROV = REZULTATY / "sravnenie" / "sravnenie_rascheta_s_ksp_kadry.csv"


def papka_rezultatov(papka_vyvoda: Path, kategoriya: str) -> Path:
    papka = Path(papka_vyvoda) / kategoriya
    (papka / "grafiki").mkdir(parents=True, exist_ok=True)
    return papka

# Совместимость с предыдущими версиями и ссылками. Новый код использует русские имена.
ROOT = KOREN

RESULTS = REZULTATY

TELEMETRY = TELEMETRIYA

RAW_CSV = ISHODNYI_CSV

CONSOLE = KONSOL

SCREEN_CSV = CSV_KADROV

def output_folder(output_dir, category):
    """Совместимое старое имя; используйте papka_rezultatov."""
    return papka_rezultatov(output_dir, category)


@contextmanager
def sohranit_nabor(papka_vyvoda):
    """Сначала построить весь набор отдельно; затем заменить готовые файлы.

    Одна операция os.replace атомарна для отдельного файла. При обычной
    ошибке публикации уже заменённые файлы откатываются из резервной копии.
    Не является транзакцией при внезапном обрыве питания или параллельной записи.
    """
    papka_vyvoda = Path(papka_vyvoda).resolve()
    papka_vyvoda.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="gelios-rezultaty-", dir=papka_vyvoda.parent) as tmp:
        vremennaya = Path(tmp) / "novye"
        vremennaya.mkdir()
        yield vremennaya
        rezerv = Path(tmp) / "rezerv"
        failov = sorted(p for p in vremennaya.rglob("*") if p.is_file())
        if not failov:
            raise ValueError("Генерация не создала ни одного файла")
        zameny = []
        try:
            for fail in failov:
                otnositelnyi = fail.relative_to(vremennaya)
                tsel = papka_vyvoda / otnositelnyi
                tsel.parent.mkdir(parents=True, exist_ok=True)
                staraya = None
                if tsel.exists():
                    staraya = rezerv / otnositelnyi
                    staraya.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(tsel, staraya)
                os.replace(fail, tsel)
                zameny.append((tsel, staraya))
        except OSError:
            for tsel, staraya in reversed(zameny):
                if staraya is not None:
                    os.replace(staraya, tsel)
                else:
                    tsel.unlink()
            raise
