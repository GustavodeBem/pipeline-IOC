"""Configuração lida de variáveis de ambiente ou do arquivo .env."""

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import URL


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    mysql_host: str = "127.0.0.1"
    mysql_port: int = 3306
    mysql_database: str = "ioc_pipeline"
    mysql_user: str = "ioc"
    # SecretStr aparece como '**********' se for impresso por engano em um log.
    mysql_password: SecretStr
    abusech_auth_key: SecretStr = SecretStr("")

    @property
    def database_url(self) -> URL:
        # URL.create escapa caracteres especiais da senha (@, /, %...).
        return URL.create(
            "mysql+pymysql",
            username=self.mysql_user,
            password=self.mysql_password.get_secret_value(),
            host=self.mysql_host,
            port=self.mysql_port,
            database=self.mysql_database,
            query={"charset": "utf8mb4"},
        )
