from app.config import settings


def test_app_name():

    assert settings.APP_NAME == "SocialCampus"

def test_database_url():
    assert settings.DATABASE_URL.drivername == "postgresql+psycopg"


def test_redis_url():

    assert settings.REDIS_URL.startswith("redis://")


def test_smtp_port():
    assert isinstance(settings.SMTP_PORT, int)
    assert 1 <= settings.SMTP_PORT <= 65535