from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Reads values from environment variables or the .env file."""

    database_url: str = ""
    nvidia_api_key: str = ""
    nvidia_base_url: str = "https://integrate.api.nvidia.com/v1"
    default_ai_model: str = "nvidia/nemotron-3-super-120b-a12b"
    gemini_api_key: str = ""
    gemini_base_url: str = "https://generativelanguage.googleapis.com/v1beta/openai/"
    encryption_key: str = ""  # encrypts saved API keys; if empty, saved in .encryption_key
    secret_key: str = ""  # signs login cookies; if empty a random one is saved in .secret_key
    allow_registration: bool = True  # set to false once your account exists
    cookie_secure: bool = False  # set to true when the site is served over HTTPS

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()
