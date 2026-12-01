
import os

from cryptography.fernet import Fernet
from key_value.aio.stores.postgresql import PostgreSQLStore
from key_value.aio.wrappers.encryption import FernetEncryptionWrapper


def create_oauth_storage():
    database_url = os.environ["SUPABASE_DB_URL"]
    encryption_key = os.environ["OAUTH_ENCRYPTION_KEY"]

    postgres_store = PostgreSQLStore(
        url=database_url,
        table_name="fastmcp_oauth_kv",
        default_collection="fastmcp_oauth",
        auto_create=True,
    )

    encrypted_storage = FernetEncryptionWrapper(
        postgres_store,
        fernet=Fernet(encryption_key.encode("utf-8")),
    )

    return postgres_store, encrypted_storage
