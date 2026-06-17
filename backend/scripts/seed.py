"""Seed the local dev database with realistic demo conversations + artifacts.

Creates a small set of demo conversations whose assistant turns carry a full
agent process — reasoning, SQL, an interactive Plotly figure, and (sometimes) a
generated CSV table — so the chat UI can be built and reviewed without running a
live agent. Real Plotly JSON and generated CSVs are uploaded to MinIO/S3 so the
figures render and the table downloads work end to end.

Also seeds a handful of `upload`-source CsvFile rows (datasets the user
"uploaded"), with real bytes on S3 so they're consistent with the rest.

Usage (from the repo root):
    make seed
    # or:
    cd backend && uv run python -m scripts.seed
    # wipe existing rows first:
    cd backend && uv run python -m scripts.seed --reset

DEV-only helper. Refuses to run unless the database looks local, and needs
MinIO/S3 reachable (the dev stack's `minio` service).
"""

import argparse
import asyncio
from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pandas as pd
import plotly.express as px
import plotly.io as pio
from sqlalchemy import delete, func, select

from app.core.config import get_settings
from app.db.session import AsyncSessionLocal
from app.models.conversation import Conversation
from app.models.csv_file import CsvFile
from app.models.message import Message, conversation_messages
from app.models.message_artifact import MessageArtifact
from app.services import storage

# A fixed base time keeps generated timestamps reproducible across runs.
BASE = datetime(2026, 1, 1, tzinfo=timezone.utc)


# ---------------------------------------------------------------------------
# Demo content
# ---------------------------------------------------------------------------
# Small in-memory datasets the demo answers are built from. Used to produce
# real Plotly figures and CSV exports.
def _sales_df() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "region": ["North", "South", "East", "West"],
            "total_sales": [12000, 18500, 9300, 22100],
        }
    )


def _mau_df() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "month": ["Jan", "Feb", "Mar", "Apr", "May", "Jun"],
            "active_users": [1200, 1450, 1600, 1580, 1900, 2300],
        }
    )


def _churn_df() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "plan": ["Basic", "Pro", "Enterprise"],
            "churn_rate": [0.18, 0.09, 0.04],
        }
    )


def _figure_json(kind: str, df: pd.DataFrame, title: str) -> str:
    """Build a real Plotly figure and return it as JSON (string)."""
    if kind == "bar":
        fig = px.bar(df, x=df.columns[0], y=df.columns[1], title=title)
    elif kind == "line":
        fig = px.line(df, x=df.columns[0], y=df.columns[1], markers=True, title=title)
    else:  # pie
        fig = px.pie(df, names=df.columns[0], values=df.columns[1], title=title)
    fig.update_layout(template="plotly_white")
    return pio.to_json(fig)


# Each demo conversation is a list of (user_prompt, assistant_answer, steps),
# where steps describe the artifacts to attach to the assistant message.
# A step is (kind, content_or_None, figure_spec_or_None, table_df_or_None, title).
def _demo_conversations() -> list[dict]:
    sales, mau, churn = _sales_df(), _mau_df(), _churn_df()
    return [
        {
            "title": "Total sales by region",
            "turns": [
                {
                    "user": "What are the total sales by region? Show a bar chart.",
                    "answer": (
                        "The West region leads with $22.1k in sales, followed by "
                        "South ($18.5k). East trails at $9.3k."
                    ),
                    "steps": [
                        ("thinking", "I need to aggregate sales by region, then plot a bar chart.", None, None, ""),
                        ("sql", "SELECT region, SUM(amount) AS total_sales\nFROM sales\nGROUP BY region\nORDER BY total_sales DESC", None, None, ""),
                        ("query_result", "4 rows × 2 columns. Columns: region, total_sales", None, None, ""),
                        ("figure", None, ("bar", sales), None, "Total sales by region"),
                    ],
                },
            ],
        },
        {
            "title": "Monthly active users trend",
            "turns": [
                {
                    "user": "Plot monthly active users over time.",
                    "answer": (
                        "Monthly active users grew from 1,200 in January to 2,300 in "
                        "June — a steady upward trend with a small dip in April."
                    ),
                    "steps": [
                        ("thinking", "Pull MAU per month ordered chronologically, then a line chart.", None, None, ""),
                        ("sql", "SELECT month, COUNT(DISTINCT user_id) AS active_users\nFROM events\nGROUP BY month\nORDER BY month", None, None, ""),
                        ("figure", None, ("line", mau), None, "Monthly active users"),
                    ],
                },
                {
                    "user": "Export that as a CSV.",
                    "answer": "Here is the monthly active users table as a downloadable CSV.",
                    "steps": [
                        ("thinking", "Return the MAU table as a CSV export.", None, None, ""),
                        ("table", None, None, mau, "monthly_active_users"),
                    ],
                },
            ],
        },
        {
            "title": "Churn rate by plan",
            "turns": [
                {
                    "user": "Which plan has the highest churn? Show a pie chart and export the data.",
                    "answer": (
                        "The Basic plan has by far the highest churn at 18%, versus 9% "
                        "for Pro and just 4% for Enterprise."
                    ),
                    "steps": [
                        ("thinking", "Compute churn per plan, visualize as a pie, then export the table.", None, None, ""),
                        ("sql", "SELECT plan, AVG(churned::int) AS churn_rate\nFROM subscriptions\nGROUP BY plan", None, None, ""),
                        ("figure", None, ("pie", churn), None, "Churn rate by plan"),
                        ("table", None, None, churn, "churn_by_plan"),
                    ],
                },
            ],
        },
        {
            "title": "Dataset overview",
            "turns": [
                {
                    "user": "How many rows are in the sales dataset?",
                    "answer": "The sales dataset has 4 aggregated regions covering all transactions.",
                    "steps": [
                        ("thinking", "A simple COUNT(*) answers this.", None, None, ""),
                        ("sql", "SELECT COUNT(*) AS n FROM sales", None, None, ""),
                        ("query_result", "1 row × 1 column. Columns: n", None, None, ""),
                    ],
                },
            ],
        },
    ]


# Plain (artifact-free) conversations so "load older messages" pagination stays
# testable on at least one long thread.
N_PLAIN_CONVERSATIONS = 4
N_PLAIN_MESSAGES = 60
PLAIN_PROMPTS = [
    "What is the total revenue by region?",
    "Show me the top 10 customers by spend.",
    "Summarize the key trends in this file.",
    "How many distinct products are there?",
]

# Uploaded datasets (source=upload), with real CSV bytes on S3.
UPLOAD_DATASETS = {
    "sales.csv": _sales_df,
    "monthly_active_users.csv": _mau_df,
    "subscriptions.csv": _churn_df,
}


def _guard_dev_database() -> None:
    """Refuse to seed anything that doesn't look like a local dev/test DB."""
    url = get_settings().database_url
    if not any(host in url for host in ("localhost", "127.0.0.1", "@db:")):
        raise SystemExit(
            f"Refusing to seed a non-local database:\n  {url}\n"
            "Point DATABASE_URL at a local dev DB before seeding."
        )


async def _reset(session) -> None:
    """Delete all seeded rows (association + artifacts first to satisfy FKs)."""
    await session.execute(delete(MessageArtifact))
    await session.execute(delete(conversation_messages))
    await session.execute(delete(Message))
    await session.execute(delete(Conversation))
    await session.execute(delete(CsvFile))
    await session.commit()


def _upload_csv_dataset(filename: str, df: pd.DataFrame, source: str) -> tuple[str, int, int, int]:
    """Upload a CSV to S3, return (s3_key, size_bytes, rows, cols)."""
    body = df.to_csv(index=False).encode()
    key = f"{'uploads' if source == 'upload' else 'artifacts/seed'}/{uuid4()}/{filename}"
    storage.upload_object(key, body, "text/csv")
    return key, len(body), int(df.shape[0]), int(df.shape[1])


async def _seed_uploaded_csvs(session) -> None:
    for i, (filename, make_df) in enumerate(UPLOAD_DATASETS.items()):
        key, size, rows, cols = _upload_csv_dataset(filename, make_df(), "upload")
        session.add(
            CsvFile(
                filename=filename,
                source="upload",
                s3_key=key,
                size_bytes=size,
                row_count=rows,
                column_count=cols,
                uploaded_at=BASE + timedelta(minutes=i),
            )
        )
    await session.commit()
    print(f"  ✓ {len(UPLOAD_DATASETS)} uploaded csv_file rows (bytes on S3)")


def _build_artifacts(session, steps: list[tuple], at: datetime) -> list[MessageArtifact]:
    """Turn step specs into MessageArtifact rows, uploading heavy payloads."""
    artifacts: list[MessageArtifact] = []
    for position, (kind, content, figure_spec, table_df, title) in enumerate(steps):
        ma = MessageArtifact(kind=kind, position=position, content=content)
        if title:
            ma.meta = {"title": title}
        if kind == "figure" and figure_spec is not None:
            fkind, df = figure_spec
            key = f"artifacts/seed/{uuid4()}.json"
            storage.upload_object(key, _figure_json(fkind, df, title).encode(), "application/json")
            ma.s3_key = key
        elif kind == "table" and table_df is not None:
            key, size, rows, cols = _upload_csv_dataset(f"{title}.csv", table_df, "generated")
            ma.s3_key = key
            ma.meta = {"title": title, "shape": f"{rows}×{cols}"}
            csv_file = CsvFile(
                filename=f"{title}.csv",
                source="generated",
                s3_key=key,
                size_bytes=size,
                row_count=rows,
                column_count=cols,
                uploaded_at=at,
            )
            session.add(csv_file)
            # The relationship links the FK; SQLAlchemy resolves the id on flush.
            ma.csv_file = csv_file
        artifacts.append(ma)
    return artifacts


async def _seed_demo_conversations(session) -> None:
    demos = _demo_conversations()
    for c, demo in enumerate(demos):
        conv_time = BASE + timedelta(days=10, hours=c)
        conversation = Conversation(title=demo["title"], created_at=conv_time, updated_at=conv_time)

        minute = 0
        for turn in demo["turns"]:
            user_msg = Message(
                role="user",
                content=turn["user"],
                created_at=conv_time + timedelta(minutes=minute),
            )
            minute += 1
            assistant_msg = Message(
                role="assistant",
                content=turn["answer"],
                created_at=conv_time + timedelta(minutes=minute),
            )
            minute += 1
            assistant_msg.artifacts = _build_artifacts(
                session, turn["steps"], assistant_msg.created_at
            )
            conversation.messages.extend([user_msg, assistant_msg])

        conversation.updated_at = conv_time + timedelta(minutes=minute)
        session.add(conversation)
        await session.commit()
    print(f"  ✓ {len(demos)} demo conversations with artifacts (figures + tables on S3)")


async def _seed_plain_conversations(session) -> None:
    for c in range(N_PLAIN_CONVERSATIONS):
        conv_time = BASE + timedelta(hours=c)
        conversation = Conversation(
            title=f"{PLAIN_PROMPTS[c % len(PLAIN_PROMPTS)]}",
            created_at=conv_time,
            updated_at=conv_time + timedelta(minutes=N_PLAIN_MESSAGES),
        )
        conversation.messages = [
            Message(
                role="user" if i % 2 == 0 else "assistant",
                content=(
                    PLAIN_PROMPTS[i % len(PLAIN_PROMPTS)]
                    if i % 2 == 0
                    else f"Here is the answer to message {i}."
                ),
                created_at=conv_time + timedelta(minutes=i),
            )
            for i in range(N_PLAIN_MESSAGES)
        ]
        session.add(conversation)
        await session.commit()
    print(
        f"  ✓ {N_PLAIN_CONVERSATIONS} plain conversations × "
        f"{N_PLAIN_MESSAGES} messages (for pagination)"
    )


async def main(reset: bool) -> None:
    _guard_dev_database()
    # Heavy payloads go to S3 — make sure the bucket exists.
    storage.ensure_bucket()

    async with AsyncSessionLocal() as session:
        if reset:
            print("Resetting existing data…")
            await _reset(session)

        existing = await session.scalar(select(func.count()).select_from(Conversation))
        if existing:
            raise SystemExit(
                f"Database already has {existing} conversations. "
                "Re-run with --reset to wipe and reseed."
            )

        print("Seeding uploaded CSV datasets…")
        await _seed_uploaded_csvs(session)
        print("Seeding demo conversations with artifacts…")
        await _seed_demo_conversations(session)
        print("Seeding plain conversations…")
        await _seed_plain_conversations(session)

    print("Done.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--reset",
        action="store_true",
        help="Delete existing conversations/messages/csv files before seeding.",
    )
    args = parser.parse_args()
    asyncio.run(main(reset=args.reset))
