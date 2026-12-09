from sqlalchemy.orm import sessionmaker
from app.db.connection import engine


def get_db():
    SessionLocal = sessionmaker(bind=engine)

    with SessionLocal() as session:
        yield session
