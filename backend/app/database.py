import os
import sqlite3
from contextlib import closing, contextmanager
from pathlib import Path

import psycopg
from langgraph.checkpoint.postgres import PostgresSaver


class Database:
    def __init__(self, sqlite_path: str, postgres_url: str):
        self.sqlite_path = sqlite_path
        self.postgres_url = postgres_url

    @classmethod
    def from_config(cls):
        backend = Path(__file__).resolve().parents[1]
        env_file = backend / ".env"
        file_settings = {}
        if env_file.exists():
            for line in env_file.read_text(encoding="utf-8").splitlines():
                name, separator, value = line.strip().partition("=")
                if separator and not name.startswith("#"):
                    file_settings[name.strip()] = value.strip()
        postgres_url = os.environ.get("SUPABASE_DATABASE_URL", file_settings.get("SUPABASE_DATABASE_URL", ""))
        sqlite_path = os.environ.get("MEDSAARTHI_INTERVIEW_DB", str(backend / "interviews.sqlite3"))
        return cls(sqlite_path, postgres_url)

    @contextmanager
    def transaction(self):
        connection = psycopg.connect(self.postgres_url) if self.postgres_url else sqlite3.connect(self.sqlite_path)
        with closing(connection), connection:
            yield connection

    def execute(self, connection, sql: str, parameters: tuple = ()):
        if self.postgres_url:
            sql = sql.replace("?", "%s")
        return connection.execute(sql, parameters)

    @contextmanager
    def checkpointer(self):
        if self.postgres_url:
            with PostgresSaver.from_conn_string(self.postgres_url) as saver:
                saver.setup()
                yield saver
        else:
            yield None
