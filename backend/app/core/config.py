from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "AiRag Backend"
    log_level: str = "INFO"

    db_url: str = "mysql+aiomysql://root:root@127.0.0.1:3306/airag?charset=utf8mb4"

    llm_provider: str = "stub"
    embedding_provider: str = "stub"

    # DeepSeek (OpenAI-compatible)
    deepseek_base_url: str = "https://api.deepseek.com/v1"
    deepseek_api_key: str | None = None
    deepseek_chat_model: str = "deepseek-v4-flash"
    deepseek_embedding_model: str | None = None

    # Auth (JWT)
    jwt_secret: str = "change-me"
    jwt_algorithm: str = "HS256"
    jwt_exp_minutes: int = 60 * 8


settings = Settings(
    _env_prefix="AIRAG_",
)
