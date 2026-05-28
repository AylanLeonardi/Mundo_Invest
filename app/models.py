from sqlalchemy import Column, Integer, String, Float, DateTime
from sqlalchemy import UniqueConstraint
from app.database import Base, engine
import datetime

class Cliente(Base):
    __tablename__ = "clientes"
    
    id = Column(Integer, primary_key=True, index=True)
    nome = Column(String, nullable=False)
    email = Column(String, unique=True, nullable=False)
    tipo_solicitacao = Column(String, nullable=True)
    patrimonio = Column(Float, nullable=False)
    card_id = Column(String, nullable=True)
    status = Column(String, default="pendente")
    prioridade = Column(String, nullable=True)


class EventoProcessado(Base):
    """Tabela para garantir idempotência dos webhooks"""
    __tablename__ = "eventos_processados"
    
    id = Column(Integer, primary_key=True, index=True)
    event_id = Column(String, unique=True, nullable=False)  # UNIQUE garante bloqueio
    card_id = Column(String, nullable=False)
    cliente_email = Column(String, nullable=False)
    processado_em = Column(DateTime, default=datetime.datetime.utcnow)

Base.metadata.create_all(bind=engine)