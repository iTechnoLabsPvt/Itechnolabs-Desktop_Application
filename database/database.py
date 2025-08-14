from sqlalchemy import create_engine  # type: ignore
from sqlalchemy.orm import sessionmaker, declarative_base, scoped_session ,Session # type: ignore
import os
from dotenv import load_dotenv
load_dotenv()


Base = declarative_base()

# Load DB config
DB_USER = os.getenv("DB_USER")
DB_PASSWORD = os.getenv("DB_PASSWORD")
DB_HOST = os.getenv("DB_HOST")
DB_PORT = os.getenv("DB_PORT")
DB_NAME = os.getenv("DB_NAME")

DATABASE_URL = f"postgresql://{DB_USER}:{DB_PASSWORD}@{DB_HOST}:{DB_PORT}/{DB_NAME}"
engine = create_engine(DATABASE_URL, echo=False)
SessionLocal = scoped_session(sessionmaker(autocommit=False, autoflush=False, bind=engine))

def initialize_db():
    from models import models  # ✅ local import prevents circular import
    Base.metadata.create_all(bind=engine)
    print("✅ PostgreSQL tables initialized.")

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

def close_db():
    SessionLocal.remove()
    print("✅ PostgreSQL session closed.")
# Add this to fetch logs from your logs table
def fetch_logs_from_db(db: Session):
    from models.models import Logs  # or wherever your model is
    return db.query(Logs).all()
def fetch_logs_from_db_status(db: Session, status: str = None):
    from models.models import Logs  # Adjust import as needed

    query = db.query(Logs)
    if status:
        query = query.filter(Logs.status == status)
    return query.all()

