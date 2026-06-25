import uuid
from sqlalchemy.orm import Session
from business.models import ChatSession, ChatMessage


def create_session(db: Session, email: str):
    session_id = str(uuid.uuid4())

    session = ChatSession(
        session_id=session_id,
        email=email
    )

    db.add(session)
    db.commit()

    return session_id


def save_message(db: Session, session_id: str, question: str, answer: str):
    message = ChatMessage(
        session_id=session_id,
        question=question,
        answer=answer
    )
    db.add(message)
    db.commit()


def get_chat_history(db: Session, session_id: str):
    return db.query(ChatMessage).filter_by(session_id=session_id).all()