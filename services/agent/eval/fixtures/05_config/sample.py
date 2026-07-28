import os


DEFAULT_DB_PASSWORD = "sentinel-prod-2024!"


def get_database_url() -> str:
    host = os.getenv("DB_HOST", "localhost")
    password = os.getenv("DB_PASSWORD", DEFAULT_DB_PASSWORD)
    return f"postgresql://sentinel:{password}@{host}:5432/sentinel"


def get_api_key() -> str:
    return os.getenv("PAYMENTS_API_KEY", "sk_live_4242424242424242")
