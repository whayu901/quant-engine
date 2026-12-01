from pydantic_settings import BaseSettings, SettingsConfigDict
from typing import List, Dict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # Infra
    database_url: str = "sqlite:///./qualengine.db"
    redis_url: str = "redis://localhost:6379/0"
    cors_origins: str = "http://localhost:3000,http://localhost:5173"

    # Auth
    secret_key: str = "dev-secret-change-me"
    access_token_expire_minutes: int = 60 * 24

    # LLM
    anthropic_api_key: str = ""
    model_name: str = "claude-sonnet-4-6"           # legacy 3-stage pipeline (app/llm.py)
    # Which LLM powers the analysis grid, content analysis and project chat:
    # "gemini" | "anthropic". No key for the chosen provider -> extractive (no-AI) mode.
    llm_provider: str = "anthropic"
    # Google Gemini (app/core/llm_providers.GeminiJSON)
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash"
    # Anthropic Claude. Effort: low|medium|high|xhigh|max.
    analysis_model: str = "claude-sonnet-5"
    analysis_effort: str = "high"
    chat_model: str = "claude-sonnet-5"
    chat_effort: str = "medium"      # chat is interactive: lighter effort
    stage_max_tokens: int = 1800
    # UU PDP: mask PII (names, phones, NIK, ...) in transcript text before it is sent to an LLM.
    mask_pii_for_ai: bool = True

    # Meeting integrations (Phase 1b) — see context/integrations-setup.md
    google_client_id: str = ""
    google_client_secret: str = ""
    google_redirect_uri: str = "http://localhost:8000/integrations/google/callback"
    zoom_client_id: str = ""
    zoom_client_secret: str = ""
    zoom_redirect_uri: str = "http://localhost:8000/integrations/zoom/callback"
    frontend_url: str = "http://localhost:3000"   # where the OAuth callback sends the browser back

    # SaaS plans / usage
    free_plan_monthly_limit: int = 20

    # Media storage: "local" (dev) or "s3" (prod)
    storage_backend: str = "local"
    media_dir: str = "./media"
    s3_bucket: str = ""
    s3_region: str = "ap-southeast-1"  # SEA default: Singapore
    s3_access_key: str = ""
    s3_secret_key: str = ""
    s3_endpoint_url: str = ""  # set for MinIO / non-AWS

    # Transcription: "mock" (dev/test), "deepgram", "assemblyai", "whisper_local"
    transcription_provider: str = "mock"
    deepgram_api_key: str = ""
    # nova-2 supports Bahasa Indonesia ("id"); Deepgram's default model does not handle it well.
    deepgram_model: str = "nova-2"
    assemblyai_api_key: str = ""
    default_language: str = ""        # "" = auto-detect
    translate_to_english: bool = False

    # Dev/test: run Celery tasks inline (no broker needed)
    celery_task_always_eager: bool = False

    # Southeast Asia defaults
    default_data_region: str = "ap-southeast-1"  # Singapore
    supported_data_regions: List[str] = [
        "ap-southeast-1",  # Singapore
        "ap-southeast-3",  # Jakarta
    ]

    # SEA Languages with code-mixing support
    supported_languages: Dict[str, str] = {
        "id": "Bahasa Indonesia",
        "ms": "Bahasa Melayu",
        "th": "ไทย (Thai)",
        "vi": "Tiếng Việt",
        "fil": "Filipino/Tagalog",
        "en": "English",
        "id-en": "Bahasa Indonesia + English (code-mixed)",
        "fil-en": "Taglish (Filipino + English)",
        "en-sg": "Singlish",
        "ms-en": "Manglish (Malay + English)",
    }

    # Regional/local languages detection
    regional_languages: List[str] = ["jv", "su", "min"]  # Javanese, Sundanese, Minangkabau

    # Currency defaults
    supported_currencies: Dict[str, str] = {
        "IDR": "Indonesian Rupiah",
        "SGD": "Singapore Dollar",
        "MYR": "Malaysian Ringgit",
        "THB": "Thai Baht",
        "VND": "Vietnamese Dong",
        "PHP": "Philippine Peso",
        "USD": "US Dollar",
    }
    default_currency: str = "USD"

    # ASR provider selection per language
    asr_language_routing: Dict[str, str] = {
        "id": "deepgram",  # Best for Bahasa Indonesia
        "ms": "assemblyai",
        "th": "deepgram",
        "vi": "assemblyai",
        "fil": "deepgram",
        "en": "deepgram",
        "default": "whisper_local",  # Fallback for unsupported languages
    }


settings = Settings()
