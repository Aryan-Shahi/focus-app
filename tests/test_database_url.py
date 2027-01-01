from app.database import driver_url


def test_supabase_urls_use_the_installed_driver():
    assert driver_url("postgresql://u:p@h:6543/db") == "postgresql+psycopg2://u:p@h:6543/db"
    assert driver_url("postgres://u@h/db") == "postgresql+psycopg2://u@h/db"
    assert driver_url("sqlite:///x.db") == "sqlite:///x.db"
