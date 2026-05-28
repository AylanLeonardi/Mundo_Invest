# tests/test_api.py
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.main import app

SQLALCHEMY_TEST_URL = "sqlite:///:memory:"

engine = create_engine(
    SQLALCHEMY_TEST_URL,
    connect_args={"check_same_thread": False},
    poolclass=StaticPool  # Garante que a mesma conexão seja usada
)

TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

def override_get_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()

app.dependency_overrides[get_db] = override_get_db

Base.metadata.create_all(bind=engine)

client = TestClient(app)

@pytest.fixture(autouse=True)
def limpar_banco():
    from app.models import Cliente, EventoProcessado
    db = TestingSessionLocal()
    db.query(EventoProcessado).delete()
    db.query(Cliente).delete()
    db.commit()
    db.close()

def test_criar_cliente_payload_valido():
    response = client.post("/clients", json={
        "cliente_nome": "João Silva",
        "cliente_email": "joao.silva@example.com",
        "tipo_solicitacao": "Atualização cadastral",
        "valor_patrimonio": 250000
    })
    
    assert response.status_code == 200
    data = response.json()
    
    assert data["message"] == "Cliente criado com sucesso"
    assert data["cliente"]["nome"] == "João Silva"
    assert data["cliente"]["email"] == "joao.silva@example.com"
    assert data["cliente"]["patrimonio"] == 250000.0
    assert data["cliente"]["status"] == "pendente"
    assert data["cliente"]["card_id"] is not None
    assert "card_" in data["cliente"]["card_id"]
    assert "pipefy_mutation_simulada" in data
    assert "createCard" in data["pipefy_mutation_simulada"]


def test_criar_cliente_campos_obrigatorios():
    response = client.post("/clients", json={
        "cliente_nome": "João Silva"
    })
    
    assert response.status_code == 400
    assert "Campos obrigatórios" in response.json()["detail"]


def test_criar_cliente_email_invalido():
    response = client.post("/clients", json={
        "cliente_nome": "João Silva",
        "cliente_email": "email_invalido",
        "tipo_solicitacao": "Atualização cadastral",
        "valor_patrimonio": 250000
    })
    
    assert response.status_code == 400
    assert "Email" in response.json()["detail"]


def test_criar_cliente_email_duplicado():
    client.post("/clients", json={
        "cliente_nome": "João Silva",
        "cliente_email": "joao.silva@example.com",
        "tipo_solicitacao": "Atualização cadastral",
        "valor_patrimonio": 250000
    })
    
    response = client.post("/clients", json={
        "cliente_nome": "João Duplicado",
        "cliente_email": "joao.silva@example.com",
        "tipo_solicitacao": "Outra solicitação",
        "valor_patrimonio": 100000
    })
    
    assert response.status_code == 409
    assert "já cadastrado" in response.json()["detail"]

def criar_cliente_teste(nome="João Silva", email="joao.silva@example.com", patrimonio=250000):
    response = client.post("/clients", json={
        "cliente_nome": nome,
        "cliente_email": email,
        "tipo_solicitacao": "Atualização cadastral",
        "valor_patrimonio": patrimonio
    })
    return response.json()["cliente"]


def test_webhook_prioridade_alta():
    cliente = criar_cliente_teste(patrimonio=250000)
    
    response = client.post("/webhooks/pipefy/card-updated", json={
        "event_id": "evt_001",
        "card_id": cliente["card_id"],
        "cliente_email": cliente["email"],
        "timestamp": "2026-05-18T12:00:00Z"
    })
    
    assert response.status_code == 200
    data = response.json()
    assert data["message"] == "Webhook processado com sucesso"
    assert data["cliente"]["status"] == "Processado"
    assert data["cliente"]["prioridade"] == "alta"
    assert "pipefy_mutations_simuladas" in data
    assert "atualizacao_status" in data["pipefy_mutations_simuladas"]
    assert "atualizacao_prioridade" in data["pipefy_mutations_simuladas"]


def test_webhook_prioridade_baixa():
    cliente = criar_cliente_teste(
        nome="Maria Santos",
        email="maria.santos@example.com",
        patrimonio=50000
    )
    
    response = client.post("/webhooks/pipefy/card-updated", json={
        "event_id": "evt_002",
        "card_id": cliente["card_id"],
        "cliente_email": cliente["email"],
        "timestamp": "2026-05-18T13:00:00Z"
    })
    
    assert response.status_code == 200
    data = response.json()
    assert data["cliente"]["status"] == "Processado"
    assert data["cliente"]["prioridade"] == "baixa"


def test_webhook_exatamente_200000():
    cliente = criar_cliente_teste(
        nome="Carlos Silva",
        email="carlos.silva@example.com",
        patrimonio=200000
    )
    
    response = client.post("/webhooks/pipefy/card-updated", json={
        "event_id": "evt_003",
        "card_id": cliente["card_id"],
        "cliente_email": cliente["email"],
        "timestamp": "2026-05-18T14:00:00Z"
    })
    
    assert response.status_code == 200
    assert response.json()["cliente"]["prioridade"] == "alta"


def test_webhook_idempotencia():
    cliente = criar_cliente_teste()
    
    payload = {
        "event_id": "evt_001",
        "card_id": cliente["card_id"],
        "cliente_email": cliente["email"],
        "timestamp": "2026-05-18T12:00:00Z"
    }
    
    response1 = client.post("/webhooks/pipefy/card-updated", json=payload)
    assert response1.status_code == 200
    assert "processado com sucesso" in response1.json()["message"]
    
    response2 = client.post("/webhooks/pipefy/card-updated", json=payload)
    assert response2.status_code == 200
    assert "já processado anteriormente" in response2.json()["message"]


def test_webhook_cliente_nao_encontrado():
    response = client.post("/webhooks/pipefy/card-updated", json={
        "event_id": "evt_999",
        "card_id": "card_inexistente",
        "cliente_email": "nao.existe@example.com",
        "timestamp": "2026-05-18T12:00:00Z"
    })
    
    assert response.status_code == 404
    assert "não encontrado" in response.json()["detail"]


def test_webhook_campos_obrigatorios():
    response = client.post("/webhooks/pipefy/card-updated", json={
        "event_id": "evt_001"
    })
    
    assert response.status_code == 400
    assert "Campos obrigatórios" in response.json()["detail"]


def test_fluxo_completo_criacao_webhook():
    response_create = client.post("/clients", json={
        "cliente_nome": "Ana Costa",
        "cliente_email": "ana.costa@example.com",
        "tipo_solicitacao": "Abertura de conta",
        "valor_patrimonio": 300000
    })
    
    assert response_create.status_code == 200
    cliente = response_create.json()["cliente"]
    assert cliente["status"] == "pendente"
    
    response_webhook = client.post("/webhooks/pipefy/card-updated", json={
        "event_id": "evt_integracao",
        "card_id": cliente["card_id"],
        "cliente_email": cliente["email"],
        "timestamp": "2026-05-18T15:00:00Z"
    })
    
    assert response_webhook.status_code == 200
    atualizado = response_webhook.json()["cliente"]
    assert atualizado["status"] == "Processado"
    assert atualizado["prioridade"] == "alta"
    
    response_duplicado = client.post("/webhooks/pipefy/card-updated", json={
        "event_id": "evt_integracao",
        "card_id": cliente["card_id"],
        "cliente_email": cliente["email"],
        "timestamp": "2026-05-18T15:00:00Z"
    })
    
    assert response_duplicado.status_code == 200
    assert "já processado anteriormente" in response_duplicado.json()["message"]