"""Run once before starting production workers; stop on migration conflicts."""
from app.database import Base, engine
from app import models
from app.migrations import migrate

if __name__ == "__main__":
    Base.metadata.create_all(bind=engine)
    migrate()
