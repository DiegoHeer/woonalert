from pydantic_settings import BaseSettings, SettingsConfigDict


class Env(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_ignore_empty=True, extra="ignore")

    debug: bool = False
    django_secret_key: str = ""
    app_url: str = "http://localhost:8000"
    database_path: str = "data/app.sqlite3"
    log_level: str = "INFO"
    admin_emails: str = ""
    oidc_server_url: str = ""
    oidc_client_id: str = ""
    oidc_client_secret: str = ""
    telegram_bot_token: str = ""
    telegram_bot_name: str = ""
    telegram_api_url: str = "https://api.telegram.org"
    admin_chat_id: int | None = None
    delivery_seconds: int = 60
    rijnmond_url: str = "https://housing.mesh-router.embracecloud.nl/graphql"
    haaglanden_url: str = "https://woonnethaaglanden-aanbodapi.zig365.nl/api/v1/actueel-aanbod"
    address_url: str = "https://api.pdok.nl/bzk/locatieserver/search/v3_1"

    @property
    def uses_login_server(self) -> bool:
        """One setting is enough, so a half-filled login server never opens the password setup."""
        return bool(self.oidc_server_url or self.oidc_client_id)


env = Env()
