from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Reads values from environment variables or the .env file."""

    database_url: str = ""
    nvidia_api_key: str = ""
    nvidia_base_url: str = "https://integrate.api.nvidia.com/v1"
    default_ai_model: str = "nvidia/nemotron-3-super-120b-a12b"

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()
