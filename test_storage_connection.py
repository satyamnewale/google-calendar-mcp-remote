
import asyncio
from uuid import uuid4

from storage.oauth_storage import create_oauth_storage


async def main():
    postgres_store, encrypted_storage = create_oauth_storage()

    async with postgres_store:
        key = f"storage-test-{uuid4().hex}"
        collection = "diagnostics"

        test_data = {
            "status": "ok",
            "purpose": "connection-test",
        }

        # Save test data
        await encrypted_storage.put(
            key,
            test_data,
            collection=collection,
        )

        # Retrieve test data
        retrieved = await encrypted_storage.get(
            key,
            collection=collection,
        )

        if retrieved != test_data:
            raise RuntimeError("Storage verification failed!")

        # Clean up test data
        await encrypted_storage.delete(
            key,
            collection=collection,
        )

        print("Supabase connection successful!")
        print("Encrypted storage write successful!")
        print("Encrypted storage read successful!")
        print("Test data cleanup successful!")


if __name__ == "__main__":
    asyncio.run(main())
