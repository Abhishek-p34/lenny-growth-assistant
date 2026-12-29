from app.jobs import Job
from sqlalchemy import text
from app.db.database import Base, engine
from app.models.conversation import Session, Message
from app.models.transcript import TranscriptChunk


print("Creating database tables...")

with engine.begin() as conn:
    conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
Base.metadata.create_all(bind=engine)

print("Database tables created successfully!")