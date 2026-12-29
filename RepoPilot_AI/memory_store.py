"""Optional MongoDB Atlas memory. Session memory remains available without MongoDB."""
from datetime import datetime, timezone


class MemoryStore:
    def __init__(self, mongo_uri: str | None = None, database: str = "repopilot"):
        self.collection = None
        self.error = None
        if not mongo_uri:
            return
        try:
            from pymongo import MongoClient
            client = MongoClient(mongo_uri, serverSelectionTimeoutMS=3500)
            client.admin.command("ping")
            self.collection = client[database]["user_memory"]
        except Exception as exc:
            self.error = f"MongoDB unavailable; using session memory only ({type(exc).__name__})."

    @property
    def enabled(self) -> bool:
        return self.collection is not None

    def save_repository(self, user_key: str, repo_url: str, repo_name: str):
        if not self.enabled:
            return
        self.collection.update_one(
            {"user_key": user_key, "repo_url": repo_url},
            {"$set": {"repo_name": repo_name, "last_seen": datetime.now(timezone.utc)},
             "$setOnInsert": {"created_at": datetime.now(timezone.utc)}},
            upsert=True,
        )

    def save_preference(self, user_key: str, key: str, value: str):
        if not self.enabled:
            return
        self.collection.update_one(
            {"user_key": user_key},
            {"$set": {f"preferences.{key}": value, "updated_at": datetime.now(timezone.utc)}},
            upsert=True,
        )

    def get_user_memory(self, user_key: str) -> dict:
        if not self.enabled:
            return {}
        doc = self.collection.find_one({"user_key": user_key}, {"_id": 0})
        return doc or {}
