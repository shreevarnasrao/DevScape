from datetime import datetime
from sqlalchemy import Column, Integer, String, DateTime, Boolean, Text
from sqlalchemy.ext.declarative import declarative_base

Base = declarative_base()


class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True)
    name = Column(String)
    email = Column(String)
    phone = Column(String)
    device_token = Column(String)


class UserPreference(Base):
    __tablename__ = "user_preferences"
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer)
    notification_type = Column(String)
    channel = Column(String)
    enabled = Column(Boolean, default=True)


class Notification(Base):
    __tablename__ = "notifications"
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer)
    notification_type = Column(String)
    email = Column(String)
    phone = Column(String)
    device_token = Column(String)
    channels = Column(String)
    scheduled_time = Column(DateTime)
    status = Column(String, default="pending")
    error = Column(Text)
    created_at = Column(DateTime, default=datetime.utcnow)
