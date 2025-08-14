from enum import unique
from operator import index

from sqlalchemy import Column, Integer, String, DateTime, JSON,ForeignKey,Boolean, Text
from database.database import Base  
from datetime import datetime

class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, nullable=False)
    email = Column(String, unique=True, index=True, nullable=False)
    phone = Column(String, unique=True, index=True, nullable=True)
    profile_pic = Column(String, nullable=True)  # Path to the profile picture
    created_at = Column(DateTime, default=datetime.utcnow)
    password = Column(String, nullable=False)
    reset_otp = Column(String, nullable=True)
    otp_expiry = Column(DateTime, nullable=True)
    is_verified = Column(Boolean, default=False)
    verification_otp = Column(String, nullable=True)


class SystemMetrics(Base):
    __tablename__ = "system_metrics"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"),index=True)
    agent_id = Column(String, unique=True, index=True)
    os = Column(String, nullable=False)
    os_version = Column(String, nullable=False)
    hostname = Column(String, nullable=False)
    cpu = Column(JSON, nullable=False)
    memory = Column(JSON, nullable=False)
    swap = Column(JSON, nullable=False)
    disk = Column(JSON, nullable=False)
    battery = Column(JSON, nullable=False)
    timestamp = Column(DateTime, default=datetime.utcnow)

from sqlalchemy.orm import relationship

from sqlalchemy.dialects.postgresql import JSONB  # if you're using PostgreSQL
from sqlalchemy.ext.mutable import MutableList

class ChatHistory(Base):
    __tablename__ = "chat_history"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    agent_id = Column(String, nullable=False)
    messages = Column(MutableList.as_mutable(JSONB), default=list)  # 👈 this line
    timestamp = Column(DateTime, default=datetime.utcnow)

    user = relationship("User")


class Logs(Base):
    __tablename__ = "logs"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    agent_id = Column(String, nullable=False, index=True)
    timestamp = Column(DateTime, default=datetime.utcnow, nullable=False)
    source = Column(String, nullable=False)
    severity = Column(String, nullable=False)
    message = Column(Text, nullable=False)
    resolution = Column(Text, nullable=True)
    command = Column(Text, nullable=True)
    url = Column(String, nullable=True)
    status = Column(String, nullable=True, default="pending")  # New field for status
    error_code = Column(String, nullable=True, index=True)     # Newly added
    os_type = Column(String, nullable=True, index=True)
    os_version = Column(String, nullable=True, index=True)
    embedding_status = Column(String, nullable=True, default="pending")  # New field for status
    # Newly added

