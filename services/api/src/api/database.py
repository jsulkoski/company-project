from pathlib import Path
from threading import RLock

from tinydb import TinyDB

from api.config import API_DIRECTORY, get_settings


class AuthDatabase:
    """TinyDB storage for authentication data only; business data belongs elsewhere."""

    def __init__(self, path: str) -> None:
        configured_path = Path(path)
        if path != ":memory:" and not configured_path.is_absolute():
            configured_path = API_DIRECTORY / configured_path
        self.path = str(configured_path)
        self._db: TinyDB | None = None
        self._lock = RLock()

    @property
    def db(self) -> TinyDB:
        with self._lock:
            if self._db is None:
                Path(self.path).parent.mkdir(parents=True, exist_ok=True)
                self._db = TinyDB(self.path)
            return self._db

    @property
    def users(self):
        return self.db.table("users")

    @property
    def profiles(self):
        return self.db.table("profiles")

    @property
    def password_reset_tokens(self):
        return self.db.table("password_reset_tokens")

    @property
    def password_reset_requests(self):
        return self.db.table("password_reset_requests")

    @property
    def password_reset_audit(self):
        return self.db.table("password_reset_audit")

    def allow_password_reset_request(
        self, email_hash: str, requested_at: str, cutoff: str, limit: int
    ) -> bool:
        """Persist an hourly reset-request counter, including across app restarts."""
        from tinydb import Query

        with self._lock:
            requests = self.password_reset_requests
            requests.remove(Query().requested_at <= cutoff)
            recent = requests.search(
                (Query().email_hash == email_hash) & (Query().requested_at > cutoff)
            )
            if len(recent) >= limit:
                return False
            requests.insert({"email_hash": email_hash, "requested_at": requested_at})
            return True

    def close(self) -> None:
        with self._lock:
            if self._db is not None:
                self._db.close()
                self._db = None


_storage = AuthDatabase(get_settings().database_path)


def get_database() -> AuthDatabase:
    return _storage


def reset_database(path: str) -> AuthDatabase:
    """Replace storage, primarily to isolate tests from the persistent database."""
    global _storage
    _storage.close()
    _storage = AuthDatabase(path)
    return _storage
