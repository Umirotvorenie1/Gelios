"""Проверка неизменности исходных материалов по манифесту SHA-256."""
import argparse
import hashlib
import re
import sys
from pathlib import Path, PurePosixPath

KOREN = Path(__file__).resolve().parents[2]
MANIFEST = Path('06_rezultaty/proishozhdenie/kontrolnye_summy.sha256')


def kontrolnaya_summa(put):
    with put.open('rb') as fail:
        summa = hashlib.sha256()
        for blok in iter(lambda: fail.read(65536), b''):
            summa.update(blok)
    return summa.hexdigest()


def proverit_ishodniki(koren):
    koren = Path(koren).resolve()
    stroki = (koren / MANIFEST).read_text(encoding='utf-8').splitlines()
    if not stroki:
        raise ValueError('Манифест пуст')
    proverenno = set()
    oshibki = []
    for nomer, stroka in enumerate(stroki, 1):
        naydeno = re.fullmatch(r'([a-f0-9]{64})  ([^\r\n]+)', stroka)
        if not naydeno:
            raise ValueError(f'Некорректная строка манифеста {nomer}')
        etalon, imya = naydeno.groups()
        otnositelnyi = PurePosixPath(imya)
        put = (koren / otnositelnyi).resolve()
        if (otnositelnyi.is_absolute() or '..' in otnositelnyi.parts or '\\' in imya
                or not put.is_relative_to(koren) or imya in proverenno):
            raise ValueError(f'Некорректный или повторный путь в строке {nomer}: {imya}')
        proverenno.add(imya)
        if not put.is_file():
            oshibki.append(f'Нет файла: {imya}')
        elif kontrolnaya_summa(put) != etalon:
            oshibki.append(f'Контрольная сумма не совпадает: {imya}')
    return len(proverenno), oshibki


def glavnyi():
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8')
    razbor = argparse.ArgumentParser(description=__doc__)
    razbor.add_argument('--koren', type=Path, default=KOREN, help='Корень проверяемой копии проекта')
    argumenty = razbor.parse_args()
    try:
        vsego, oshibki = proverit_ishodniki(argumenty.koren)
    except (OSError, ValueError) as oshibka:
        print(f'Ошибка проверки: {oshibka}')
        return 1
    for oshibka in oshibki:
        print(oshibka)
    print(f'Совпало контрольных сумм: {vsego - len(oshibki)}/{vsego}')
    return 1 if oshibki else 0


if __name__ == '__main__':
    raise SystemExit(glavnyi())
