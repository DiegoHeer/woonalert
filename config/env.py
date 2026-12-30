from pydantic_settings import BaseSettings, SettingsConfigDict


class Env(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    debug: bool = False
    django_secret_key: str = ""
    app_url: str = "http://localhost:8000"
    database_path: str = "data/app.sqlite3"
    log_level: str = "INFO"


env = Env()
