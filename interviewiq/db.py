"""Local persistence. This application is designed for a single trusted local user."""
import os
from datetime import datetime, timezone
from sqlalchemy import create_engine, String, Text, Integer, Float, DateTime, ForeignKey, event
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship, sessionmaker
from dotenv import load_dotenv

load_dotenv()
os.makedirs('data', exist_ok=True)
engine = create_engine(os.getenv('DATABASE_URL', 'sqlite:///./data/interviewiq.db'), connect_args={'check_same_thread': False} if os.getenv('DATABASE_URL', 'sqlite:///./data/interviewiq.db').startswith('sqlite') else {})
if engine.dialect.name == 'sqlite':
    @event.listens_for(engine, 'connect')
    def foreign_keys(connection, _):
        connection.execute('PRAGMA foreign_keys=ON')
Session = sessionmaker(engine, expire_on_commit=False)
def now(): return datetime.now(timezone.utc)
class Base(DeclarativeBase): pass
class Profile(Base):
    __tablename__ = 'candidate_profiles'
    id: Mapped[int] = mapped_column(primary_key=True)
    data: Mapped[str] = mapped_column(Text, default='{}')
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=now, onupdate=now)
class Interview(Base):
    __tablename__ = 'interview_sessions'
    id: Mapped[int] = mapped_column(primary_key=True)
    role: Mapped[str] = mapped_column(String(200))
    category: Mapped[str] = mapped_column(String(80))
    difficulty: Mapped[str] = mapped_column(String(30))
    language: Mapped[str] = mapped_column(String(30))
    question_count: Mapped[int] = mapped_column(Integer)
    duration: Mapped[int] = mapped_column(Integer, default=30)
    style: Mapped[str] = mapped_column(String(80), default='Supportive')
    status: Mapped[str] = mapped_column(String(30), default='active')
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)
    turns: Mapped[list['Turn']] = relationship(back_populates='interview', cascade='all, delete-orphan', order_by='Turn.id')
class Turn(Base):
    __tablename__ = 'interview_turns'
    id: Mapped[int] = mapped_column(primary_key=True)
    interview_id: Mapped[int] = mapped_column(ForeignKey('interview_sessions.id', ondelete='CASCADE'), index=True)
    question: Mapped[str] = mapped_column(Text)
    answer: Mapped[str] = mapped_column(Text, default='')
    feedback: Mapped[str] = mapped_column(Text, default='')
    score: Mapped[float | None] = mapped_column(Float, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)
    interview: Mapped[Interview] = relationship(back_populates='turns')
class Document(Base):
    __tablename__ = 'documents'
    id: Mapped[int] = mapped_column(primary_key=True)
    kind: Mapped[str] = mapped_column(String(30), index=True)
    content: Mapped[str] = mapped_column(Text)
    analysis: Mapped[str] = mapped_column(Text, default='')
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)
class Roadmap(Base):
    __tablename__ = 'learning_roadmaps'
    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(200))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)
    tasks: Mapped[list['Task']] = relationship(cascade='all, delete-orphan', order_by='Task.id')
class Task(Base):
    __tablename__ = 'roadmap_tasks'
    id: Mapped[int] = mapped_column(primary_key=True)
    roadmap_id: Mapped[int] = mapped_column(ForeignKey('learning_roadmaps.id', ondelete='CASCADE'), index=True)
    text: Mapped[str] = mapped_column(Text)
    done: Mapped[bool] = mapped_column(default=False)
class Bookmark(Base):
    __tablename__ = 'bookmarks'
    id: Mapped[int] = mapped_column(primary_key=True)
    question: Mapped[str] = mapped_column(Text, unique=True)
    category: Mapped[str] = mapped_column(String(100))
class Attempt(Base):
    __tablename__ = 'aptitude_attempts'
    id: Mapped[int] = mapped_column(primary_key=True)
    topic: Mapped[str] = mapped_column(String(100))
    correct: Mapped[bool] = mapped_column()
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)
def init_db(): Base.metadata.create_all(engine)
