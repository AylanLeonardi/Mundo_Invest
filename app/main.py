from fastapi import FastAPI, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from app.database import get_db, engine
from app.models import Base, Cliente, EventoProcessado
from app.services import (
    montar_mutation_criacao,
    montar_mutations_webhook
)
import uuid

app = FastAPI(title="Mundo Invest - Client Management")


def gerar_card_id() -> str:
    return f"card_{uuid.uuid4().hex[:8]}"


@app.post("/clients")
async def criar_cliente(payload: dict, db: Session = Depends(get_db)):
    # 1. Extrair campos do payload
    nome = payload.get("cliente_nome")
    email = payload.get("cliente_email")
    tipo = payload.get("tipo_solicitacao")
    patrimonio = payload.get("valor_patrimonio")
    
    # 2. Validar campos obrigatórios
    if not all([nome, email, tipo, patrimonio]):
        raise HTTPException(
            status_code=400,
            detail="Campos obrigatórios: cliente_nome, cliente_email, tipo_solicitacao, valor_patrimonio"
        )
    
    if "@" not in email or "." not in email:
        raise HTTPException(status_code=400, detail="Email inválido")
    
    # 3. Verificar duplicidade
    existente = db.query(Cliente).filter(Cliente.email == email).first()
    if existente:
        raise HTTPException(status_code=409, detail="Cliente já cadastrado")
    
    # 4. Gerar card_id simulado (como se o Pipefy tivesse criado)
    card_id = gerar_card_id()
    
    # 5. Persistir no banco local
    novo_cliente = Cliente(
        nome=nome,
        email=email,
        tipo_solicitacao=tipo,
        patrimonio=patrimonio,
        card_id=card_id,  # ← Agora o card_id é gerado na criação
        status="pendente"
    )
    db.add(novo_cliente)
    db.commit()
    db.refresh(novo_cliente)
    
    # 6. Montar mutation do Pipefy (SIMULAÇÃO)
    mutation = montar_mutation_criacao(nome=nome, email=email, patrimonio=patrimonio)
    
    # 7. Mostrar formatado no terminal
    print("=" * 50)
    print("MUTATION SIMULADA PARA O PIPEFY:")
    print(mutation)
    print("=" * 50)
    
    # 8. Retornar resposta
    return {
        "message": "Cliente criado com sucesso",
        "cliente": {
            "id": novo_cliente.id,
            "nome": novo_cliente.nome,
            "email": novo_cliente.email,
            "card_id": novo_cliente.card_id,  # ← Mostrar card_id gerado
            "tipo_solicitacao": novo_cliente.tipo_solicitacao,
            "patrimonio": novo_cliente.patrimonio,
            "status": novo_cliente.status
        },
        "pipefy_mutation_simulada": mutation
    }


@app.post("/webhooks/pipefy/card-updated")
async def processar_webhook(payload: dict, db: Session = Depends(get_db)):
    # 1. Extrair campos do payload
    event_id = payload.get("event_id")
    card_id = payload.get("card_id")
    email = payload.get("cliente_email")
    timestamp = payload.get("timestamp")
    
    # 2. Validar campos obrigatórios
    if not all([event_id, card_id, email]):
        raise HTTPException(
            status_code=400,
            detail="Campos obrigatórios: event_id, card_id, cliente_email"
        )
    
    # 3. VERIFICAÇÃO DE IDEMPOTÊNCIA REAL
    evento_existente = db.query(EventoProcessado).filter(
        EventoProcessado.event_id == event_id
    ).first()
    
    if evento_existente:
        cliente = db.query(Cliente).filter(Cliente.email == email).first()
        return {
            "message": "Evento já processado anteriormente",
            "event_id": event_id,
            "cliente": {
                "id": cliente.id if cliente else None,
                "nome": cliente.nome if cliente else None,
                "email": email,
                "status": cliente.status if cliente else None,
                "prioridade": cliente.prioridade if cliente else None
            }
        }
    
    # 4. Buscar cliente pelo email
    cliente = db.query(Cliente).filter(Cliente.email == email).first()
    
    if not cliente:
        raise HTTPException(status_code=404, detail="Cliente não encontrado")
    
    # 5. Aplicar regra de prioridade
    if cliente.patrimonio >= 200000:
        prioridade = "alta"
    else:
        prioridade = "baixa"
    
    # 6. Atualizar banco local - status SEMPRE "Processado"
    cliente.status = "Processado"
    cliente.prioridade = prioridade
    db.commit()
    db.refresh(cliente)
    
    # 7. REGISTRAR evento como processado (idempotência)
    evento = EventoProcessado(
        event_id=event_id,
        card_id=card_id,
        cliente_email=email
    )
    db.add(evento)
    
    try:
        db.commit()
    except IntegrityError:
        # Se houver race condition, outro processo já registrou
        db.rollback()
        return {
            "message": "Evento já processado anteriormente (idempotência)",
            "event_id": event_id
        }
    
    # 8. Montar mutations do Pipefy (SIMULAÇÃO)
    mutations = montar_mutations_webhook(
        card_id=cliente.id,
        status="Processado",
        prioridade=prioridade
    )

    # 9. Mostrar formatado no terminal
    print("=" * 50)
    print("MUTATIONS SIMULADAS PARA O PIPEFY:")
    print("--- Atualização de Status ---")
    print(mutations["atualizacao_status"])
    print("--- Atualização de Prioridade ---")
    print(mutations["atualizacao_prioridade"])
    print("=" * 50)
    
    # 10. Retornar resposta
    return {
        "message": "Webhook processado com sucesso",
        "event_id": event_id,
        "card_id": card_id,
        "timestamp": timestamp,
        "cliente": {
            "id": cliente.id,
            "nome": cliente.nome,
            "email": cliente.email,
            "card_id": cliente.card_id,
            "status": cliente.status,
            "prioridade": cliente.prioridade
        },
        "pipefy_mutations_simuladas": mutations
    }