"""Проверка идентичности неизменных источников архивного опыта 213607."""
import hashlib
from pathlib import Path

SHA_TELEMETRII_213607 = {
    "5dce314732a78f85b957f297dbf6f6e2eac1cace3523a31f6c9db89550f43790",  # исходный CSV
    "1a3851ed5ea59cf940c66aa4b3d29435d8408e4f3e054f584d332540552f35f2",  # русские заголовки
}
SHA_KONSOLI_213607 = {"bc6eeda4f17e31396374d77051b11ad865c996aebe2d47bd955de3e52e9871fa"}
SHA_KADROV_213607 = {"b1c3bfe79c056854fa89250a16f2a0637860abecdf510d8d30fdb5b28cf5ba41"}


def sovpadaet_sha(put, dopustimye_sha):
    return hashlib.sha256(Path(put).read_bytes()).hexdigest() in dopustimye_sha


def proverit_istochnik_213607(put, dopustimye_sha, istochnik):
    if not sovpadaet_sha(put, dopustimye_sha):
        raise ValueError(f"{put}: {istochnik} не совпадает с подтверждённым архивом 213607 (SHA-256); "
                         "не смешивайте данные разных опытов")
