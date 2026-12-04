from unittest.mock import MagicMock

import pytest
from cryptography.fernet import Fernet

import storage.oauth_storage as oauth_storage


@pytest.fixture
def valid_storage_environment(monkeypatch):
    database_url = (
        "postgresql://test:test@localhost:5432/test_db"
    )

    encryption_key = Fernet.generate_key().decode("utf-8")

    monkeypatch.setenv(
        "SUPABASE_DB_URL",
        database_url,
    )

    monkeypatch.setenv(
        "OAUTH_ENCRYPTION_KEY",
        encryption_key,
    )

    return {
        "database_url": database_url,
        "encryption_key": encryption_key,
    }


@pytest.mark.storage
def test_storage_requires_database_url(
    monkeypatch,
    valid_storage_environment,
):
    monkeypatch.delenv(
        "SUPABASE_DB_URL",
        raising=False,
    )

    with pytest.raises(KeyError):
        oauth_storage.create_oauth_storage()


@pytest.mark.storage
def test_storage_requires_encryption_key(
    monkeypatch,
    valid_storage_environment,
):
    monkeypatch.delenv(
        "OAUTH_ENCRYPTION_KEY",
        raising=False,
    )

    with pytest.raises(KeyError):
        oauth_storage.create_oauth_storage()


@pytest.mark.storage
def test_storage_creates_postgresql_store(
    monkeypatch,
    valid_storage_environment,
):
    expected_store = MagicMock()
    expected_encrypted_storage = MagicMock()

    mock_postgres = MagicMock(
        return_value=expected_store
    )

    mock_encryption = MagicMock(
        return_value=expected_encrypted_storage
    )

    monkeypatch.setattr(
        oauth_storage,
        "PgBouncerCompatiblePostgreSQLStore",
        mock_postgres,
    )

    monkeypatch.setattr(
        oauth_storage,
        "FernetEncryptionWrapper",
        mock_encryption,
    )

    postgres_store, encrypted_storage = (
        oauth_storage.create_oauth_storage()
    )

    assert postgres_store is expected_store
    assert encrypted_storage is expected_encrypted_storage

    mock_postgres.assert_called_once_with(
        url=valid_storage_environment["database_url"],
        table_name="fastmcp_oauth_kv",
        default_collection="fastmcp_oauth",
        auto_create=True,
    )

    mock_encryption.assert_called_once()

    args, kwargs = mock_encryption.call_args

    assert args[0] is expected_store
    assert isinstance(kwargs["fernet"], Fernet)


@pytest.mark.storage
def test_storage_rejects_invalid_encryption_key(
    monkeypatch,
):
    monkeypatch.setenv(
        "SUPABASE_DB_URL",
        "postgresql://test:test@localhost:5432/test_db",
    )

    monkeypatch.setenv(
        "OAUTH_ENCRYPTION_KEY",
        "this-is-not-a-valid-fernet-key",
    )

    with pytest.raises(ValueError):
        oauth_storage.create_oauth_storage()