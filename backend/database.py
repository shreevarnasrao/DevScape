import os
import time
from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://notify:notify@db:5432/notifydb")

engine = create_engine(DATABASE_URL)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)


def wait_for_db():
    for i in range(30):
        try:
            conn = engine.connect()
            conn.close()
            return
        except Exception:
            print("waiting for db...", i)
            time.sleep(1)
    raise Exception("could not connect to postgres")
