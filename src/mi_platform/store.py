import json
import sqlite3
from pathlib import Path
from typing import TypeVar

from pydantic import BaseModel

from mi_platform.models import (
    CommitteeReview,
    Holding,
    Recommendation,
    SourceItem,
    WeeklyBrief,
)


ModelT = TypeVar("ModelT", bound=BaseModel)


class MarketStore:
    def __init__(self, database_path: Path) -> None:
        self.database_path = database_path

    def connect(self) -> sqlite3.Connection:
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        connection = sqlite3.connect(self.database_path)
        connection.row_factory = sqlite3.Row
        return connection

    def initialize(self) -> None:
        with self.connect() as connection:
            connection.executescript(
                """
                create table if not exists holdings (
                    ticker text primary key,
                    payload text not null,
                    updated_at text not null
                );
                create table if not exists sources (
                    id text primary key,
                    payload text not null,
                    retrieved_at text not null
                );
                create table if not exists committee_reviews (
                    id text primary key,
                    payload text not null,
                    created_at text not null
                );
                create table if not exists weekly_briefs (
                    id text primary key,
                    payload text not null,
                    generated_at text not null
                );
                """
            )
            self._ensure_recommendations_table(connection)

    @staticmethod
    def _dump(model: BaseModel) -> str:
        return model.model_dump_json()

    @staticmethod
    def _load(model_type: type[ModelT], payload: str) -> ModelT:
        return model_type.model_validate(json.loads(payload))

    def _ensure_recommendations_table(self, connection: sqlite3.Connection) -> None:
        table_exists = connection.execute(
            "select name from sqlite_master where type='table' and name='recommendations'"
        ).fetchone()

        if table_exists is None:
            connection.execute(
                """
                create table recommendations (
                    id text primary key,
                    ticker text not null,
                    payload text not null
                );
                """
            )
            return

        columns = {
            row["name"] for row in connection.execute("pragma table_info(recommendations)")
        }
        if "id" in columns:
            return

        connection.execute(
            """
            create table recommendations_new (
                id text primary key,
                ticker text not null,
                payload text not null
            )
            """
        )

        old_rows = connection.execute("select ticker, payload from recommendations").fetchall()
        for row in old_rows:
            payload = json.loads(row["payload"])
            payload["id"] = payload.get("id", f"rec-migrated-{row['ticker'].lower()}")
            payload["ticker"] = payload.get("ticker", row["ticker"])
            payload.setdefault(
                "best_counterargument",
                "Legacy payloads do not include a best counterargument.",
            )
            migrated = Recommendation.model_validate(payload)
            connection.execute(
                "insert into recommendations_new (id, ticker, payload) values (?, ?, ?)",
                (migrated.id, migrated.ticker, self._dump(migrated)),
            )

        connection.execute("drop table recommendations")
        connection.execute("alter table recommendations_new rename to recommendations")

    def save_holdings(self, holdings: list[Holding]) -> None:
        with self.connect() as connection:
            connection.executemany(
                "insert or replace into holdings (ticker, payload, updated_at) values (?, ?, ?)",
                [(item.ticker, self._dump(item), item.updated_at.isoformat()) for item in holdings],
            )

    def list_holdings(self) -> list[Holding]:
        with self.connect() as connection:
            rows = connection.execute("select payload from holdings order by ticker asc").fetchall()
        return [self._load(Holding, row["payload"]) for row in rows]

    def save_sources(self, sources: list[SourceItem]) -> None:
        with self.connect() as connection:
            connection.executemany(
                "insert or replace into sources (id, payload, retrieved_at) values (?, ?, ?)",
                [
                    (item.id, self._dump(item), item.retrieved_at.isoformat())
                    for item in sources
                ],
            )

    def list_sources(self) -> list[SourceItem]:
        with self.connect() as connection:
            rows = connection.execute(
                "select payload from sources order by retrieved_at desc, id desc"
            ).fetchall()
        return [self._load(SourceItem, row["payload"]) for row in rows]

    def save_committee_reviews(self, reviews: list[CommitteeReview]) -> None:
        with self.connect() as connection:
            connection.executemany(
                "insert or replace into committee_reviews (id, payload, created_at) values (?, ?, ?)",
                [
                    (item.id, self._dump(item), item.created_at.isoformat())
                    for item in reviews
                ],
            )

    def save_recommendations(self, recommendations: list[Recommendation]) -> None:
        with self.connect() as connection:
            connection.executemany(
                "insert or replace into recommendations (id, ticker, payload) values (?, ?, ?)",
                [(item.id, item.ticker, self._dump(item)) for item in recommendations],
            )

    def list_recommendations(self) -> list[Recommendation]:
        with self.connect() as connection:
            rows = connection.execute(
                "select payload from recommendations order by ticker asc, id asc"
            ).fetchall()
        return [self._load(Recommendation, row["payload"]) for row in rows]

    def save_weekly_brief(self, brief: WeeklyBrief) -> None:
        with self.connect() as connection:
            connection.execute(
                "insert or replace into weekly_briefs (id, payload, generated_at) values (?, ?, ?)",
                (brief.id, self._dump(brief), brief.generated_at.isoformat()),
            )

    def latest_weekly_brief(self) -> WeeklyBrief | None:
        with self.connect() as connection:
            row = connection.execute(
                "select payload from weekly_briefs order by generated_at desc, id desc limit 1"
            ).fetchone()
        return None if row is None else self._load(WeeklyBrief, row["payload"])

    def list_weekly_briefs(self) -> list[WeeklyBrief]:
        with self.connect() as connection:
            rows = connection.execute(
                "select payload from weekly_briefs order by generated_at desc, id desc"
            ).fetchall()
        return [self._load(WeeklyBrief, row["payload"]) for row in rows]
