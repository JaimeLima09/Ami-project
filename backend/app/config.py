from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field

class Settings(BaseSettings):
    postgres_user: str = Field(default="ami_user", validation_alias="POSTGRES_USER")
    postgres_password: str = Field(default="ami_secure_password_2026", validation_alias="POSTGRES_PASSWORD")
    postgres_db: str = Field(default="ami_db", validation_alias="POSTGRES_DB")
    postgres_host: str = Field(default="db", validation_alias="POSTGRES_HOST")
    postgres_port: int = Field(default=5432, validation_alias="POSTGRES_PORT")
    
    database_url: str = Field(
        default="postgresql+asyncpg://ami_user:ami_secure_password_2026@db:5432/ami_db",
        validation_alias="DATABASE_URL"
    )
    
    backend_port: int = Field(default=8000, validation_alias="BACKEND_PORT")

    # Configuración de Inteligencia Artificial (Ollama / OpenAI API compatible)
    llm_base_url: str = Field(default="http://host.docker.internal:11434/v1", validation_alias="LLM_BASE_URL")
    llm_model: str = Field(default="llama3.1", validation_alias="LLM_MODEL")
    llm_api_key: str = Field(default="ollama", validation_alias="LLM_API_KEY")

    # Permitir la lectura de archivos .env
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

settings = Settings()
