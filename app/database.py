import os
from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
import time

load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL")

# Retry connection with exponential backoff
max_retries = 5
retry_delay = 1
engine = None

for attempt in range(max_retries):
    try:
        engine = create_engine(DATABASE_URL, pool_pre_ping=True, pool_recycle=3600)
        # Test the connection
        with engine.connect() as conn:
            pass
        print(f"✓ Database connected successfully on attempt {attempt + 1}")
        break
    except Exception as e:
        if attempt < max_retries - 1:
            print(f"⚠ Database connection failed (attempt {attempt + 1}/{max_retries}): {e}")
            time.sleep(retry_delay)
            retry_delay *= 2
        else:
            print(f"✗ Failed to connect to database after {max_retries} attempts")
            raise

SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine
)

from sqlalchemy.orm import declarative_base
Base = declarative_base()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()