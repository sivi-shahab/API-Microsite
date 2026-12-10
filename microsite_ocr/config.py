import os
import re
from dataclasses import dataclass, field


class ConfigError(ValueError):
    """Nilai environment variable tidak valid."""


def _env_str(name: str, default: str) -> str:
    return os.getenv(name, default).strip()


# Hanya validasi awalan URL, bukan koneksi; http:// tetap diterima untuk layanan internal.
_URL_SCHEMES = ("http://", "https://")  # NOSONAR S5332


def _env_url(name: str, default: str) -> str:
    value = _env_str(name, default).rstrip("/")
    if not value.startswith(_URL_SCHEMES):
        raise ConfigError(f"{name} harus diawali http:// atau https://, diterima {value!r}")
    return value


def _env_database_url(name: str, default: str) -> str:
    # Terima juga URL gaya SQLAlchemy (postgresql+psycopg2://...); psycopg hanya kenal postgresql://.
    return re.sub(r"^postgres(?:ql)?\+\w+://", "postgresql://", _env_str(name, default))


def _env_schema(name: str, default: str) -> str:
    value = _env_str(name, default)
    if value and not re.fullmatch(r"[A-Za-z_]\w*", value, flags=re.ASCII):
        raise ConfigError(f"{name} harus nama schema sederhana (huruf, angka, _), diterima {value!r}")
    return value


def _env_number(name: str, default: float, cast: type, minimum: float) -> float:
    raw = _env_str(name, str(default))
    try:
        value = cast(raw)
    except ValueError:
        raise ConfigError(f"{name} harus berupa {cast.__name__}, diterima {raw!r}") from None
    if value < minimum:
        raise ConfigError(f"{name} minimal {minimum}, diterima {value}")
    return value


def _env_bool(name: str, default: bool) -> bool:
    # Nilai tak dikenal ditolak supaya salah ketik tidak diam-diam mematikan verifikasi SSL.
    raw = _env_str(name, "").lower()
    if not raw:
        return default
    if raw not in ("true", "false"):
        raise ConfigError(f"{name} harus true atau false, diterima {raw!r}")
    return raw == "true"


# Default endpoint internal (UAT/produksi saat ini). Semuanya bisa diganti lewat env
# DMS_BASE_URL / OCR_BASE_URL / FACE_BASE_URL. Layanan ini hanya ada di jaringan internal
# dan saat ini diakses lewat http://. Bila HTTPS tersedia, ganti URL-nya di .env
# (lihat OCR_VERIFY_SSL / FACE_VERIFY_SSL).
DEFAULT_DMS_BASE_URL = "http://10.191.22.16:8688"  # NOSONAR S1313 S5332
DEFAULT_OCR_BASE_URL = "http://10.168.105.11:8070"  # NOSONAR S1313 S5332
DEFAULT_FACE_BASE_URL = "http://localhost:8000"  # NOSONAR S5332


@dataclass(frozen=True)
class Settings:
    dms_base_url: str = DEFAULT_DMS_BASE_URL
    ocr_base_url: str = DEFAULT_OCR_BASE_URL
    # Header X-API-Key ke OCR API (salah satu nilai API_KEYS di /data/ocr-qwen/.env).
    # Field rahasia memakai repr=False supaya tidak ikut tercetak bila Settings di-log.
    ocr_api_key: str = field(default="", repr=False)
    # False = sertifikat SSL OCR API tidak diverifikasi (mis. self-signed).
    ocr_verify_ssl: bool = True
    dms_timeout_seconds: float = 30.0
    # Satu request OCR ±5–7 detik; beri ruang untuk antrean di vLLM.
    ocr_timeout_seconds: float = 120.0
    max_workers: int = 4
    # Hanya untuk service HTTP (`python -m microsite_ocr.service`).
    host: str = "0.0.0.0"
    port: int = 8090
    # Kosong = tanpa autentikasi. Bila diisi, setiap request wajib mengirim header X-API-Key.
    api_key: str = field(default="", repr=False)
    max_tickets_per_request: int = 50
    # PostgreSQL untuk menyimpan setiap dokumen yang diproses. Kosong = tidak disimpan.
    database_url: str = field(default="", repr=False)
    # Schema PostgreSQL tempat tabel microsite_vtt_tms (search_path). Kosong = default server (public).
    db_schema: str = ""
    # Face Verification Service (CompreFace) untuk similarity KTP vs SELFIE. API key kosong = tidak dihitung.
    face_base_url: str = DEFAULT_FACE_BASE_URL
    face_api_key: str = field(default="", repr=False)
    face_timeout_seconds: float = 30.0
    face_verify_ssl: bool = True

    @classmethod
    def from_env(cls) -> "Settings":
        defaults = cls()
        return cls(
            dms_base_url=_env_url("DMS_BASE_URL", defaults.dms_base_url),
            ocr_base_url=_env_url("OCR_BASE_URL", defaults.ocr_base_url),
            ocr_api_key=_env_str("OCR_API_KEY", defaults.ocr_api_key),
            ocr_verify_ssl=_env_bool("OCR_VERIFY_SSL", defaults.ocr_verify_ssl),
            dms_timeout_seconds=_env_number("DMS_TIMEOUT", defaults.dms_timeout_seconds, float, 1),
            ocr_timeout_seconds=_env_number("OCR_TIMEOUT", defaults.ocr_timeout_seconds, float, 1),
            max_workers=_env_number("MAX_WORKERS", defaults.max_workers, int, 1),
            host=_env_str("HOST", defaults.host),
            port=_env_number("PORT", defaults.port, int, 1),
            api_key=_env_str("SERVICE_API_KEY", defaults.api_key),
            max_tickets_per_request=_env_number("MAX_TICKETS_PER_REQUEST", defaults.max_tickets_per_request, int, 1),
            database_url=_env_database_url("DATABASE_URL", defaults.database_url),
            db_schema=_env_schema("DB_SCHEMA", defaults.db_schema),
            face_base_url=_env_url("FACE_BASE_URL", defaults.face_base_url),
            face_api_key=_env_str("FACE_API_KEY", defaults.face_api_key),
            face_timeout_seconds=_env_number("FACE_TIMEOUT", defaults.face_timeout_seconds, float, 1),
            face_verify_ssl=_env_bool("FACE_VERIFY_SSL", defaults.face_verify_ssl),
        )
