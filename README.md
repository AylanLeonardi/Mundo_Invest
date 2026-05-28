# MUNDO INVEST - Gerenciamento de clientes & Integração Pipefy

API interna para gerenciamento de clientes e seus patrimônios investidos, com simulação de integração com o Pipefy para controle de processos.

## Tecnologias

* **Python 3.10+**
* **FastAPI** - Framework web para os endpoints REST
* **SQLAlchemy** - ORM para manipulação do banco de dados
* **SQLite** - Banco de dados local para desenvolvimento
* **Uvicorn** - Servidor ASGI para rodar a aplicação

## Estrutura do Projeto

```text
Mundo_Invest/
├── app/
│   ├── __init__.py          # Identifica o pacote Python
│   ├── database.py          # Conexão com o banco de dados
│   ├── models.py            # Definição das tabelas
│   ├── services.py          # Regras de negócio e mutations do Pipefy
│   └── main.py              # Endpoints da API
├── tests/
│     ├── __init__.py
│     ├── conftest.py
│     └── test_api.py
├── requirements.txt         # Dependências do projeto
└── README.md                # Documentação
```

## Instalação e Execução Local

### 1. Clonar o repositório

```bash
git clone https://github.com/AylanLeonardi/Mundo_Invest.git
cd Mundo_Invest
```

### 2. Criar ambiente virtual

```bash
# Windows
python -m venv venv
venv\Scripts\activate

# Mac/Linux
python3 -m venv venv
source venv/bin/activate
```

### 3. Instalar dependências

```bash
pip install -r requirements.txt
```

### 4. Executar o servidor

```bash
uvicorn app.main:app --reload
```

O servidor estará disponível em:

```text
http://127.0.0.1:8000
```

A documentação interativa (Swagger) pode ser acessada em:

```text
http://127.0.0.1:8000/docs
```

## Executar os Testes

```bash
pip install pytest httpx
pytest tests/test_api.py -v
```

Os testes cobrem:

* Criação de cliente com payload válido
* Validação de campos obrigatórios e email duplicado
* Processamento de webhook com regra de prioridade
* Bloqueio de idempotência para event_id duplicado

## Endpoints da API

### 1. Criar Cliente

**POST /clients**

Cria um novo cliente, persiste no banco local e simula a mutation `createCard` do Pipefy.

#### Requisição

```bash
curl -X POST http://127.0.0.1:8000/clients \
  -H "Content-Type: application/json" \
  -d '{
    "cliente_nome": "João Silva",
    "cliente_email": "joao.silva@example.com",
    "tipo_solicitacao": "Atualização cadastral",
    "valor_patrimonio": 250000
  }'
```

#### Resposta (200)

```json
{
  "message": "Cliente criado com sucesso",
  "cliente": {
    "id": 1,
    "nome": "João Silva",
    "email": "joao.silva@example.com",
    "card_id": "card_a1b2c3d4",
    "tipo_solicitacao": "Atualização cadastral",
    "patrimonio": 250000.0,
    "status": "pendente"
  },
  "pipefy_mutation_simulada": "mutation { createCard(input: { ... }) { card { id } } }"
}
```

#### Possíveis erros

* **400** - Campos obrigatórios ausentes ou email inválido
* **409** - Cliente já cadastrado (email duplicado)

---

### 2. Webhook de Atualização

**POST /webhooks/pipefy/card-updated**

Simula o recebimento de um webhook do Pipefy quando um card é atualizado. Aplica a regra de prioridade e garante idempotência.

#### Requisição

```bash
curl -X POST http://127.0.0.1:8000/webhooks/pipefy/card-updated \
  -H "Content-Type: application/json" \
  -d '{
    "event_id": "evt_123",
    "card_id": "card_456",
    "cliente_email": "joao.silva@example.com",
    "timestamp": "2026-05-18T12:00:00Z"
  }'
```

#### Resposta (200)

```json
{
  "message": "Webhook processado com sucesso",
  "event_id": "evt_123",
  "card_id": "card_456",
  "timestamp": "2026-05-18T12:00:00Z",
  "cliente": {
    "id": 1,
    "nome": "João Silva",
    "email": "joao.silva@example.com",
    "card_id": "card_a1b2c3d4",
    "status": "Processado",
    "prioridade": "alta"
  },
  "pipefy_mutations_simuladas": {
    "atualizacao_status": "mutation { updateCardField(...) { success card { id } } }",
    "atualizacao_prioridade": "mutation { updateCardField(...) { success card { id } } }"
  }
}
```

#### Resposta de idempotência (200)

```json
{
  "message": "Evento já processado anteriormente (idempotência)",
  "event_id": "evt_123",
  "cliente": {
    "id": 1,
    "nome": "João Silva",
    "email": "joao.silva@example.com",
    "status": "Processado",
    "prioridade": "alta"
  }
}
```

### Regras de negócio

* **Prioridade:** Patrimônio >= 200.000 → alta | Patrimônio < 200.000 → baixa
* **Status:** Sempre atualizado para Processado
* **Idempotência:** `event_id` já processado é bloqueado

## Visão de Produção na AWS (Opcional)

Para escalar essa aplicação na AWS, a arquitetura seria migrada para serviços gerenciados.

### Arquitetura Proposta

```text
Cliente → API Gateway → Lambda (FastAPI) → RDS PostgreSQL
                                ↓
                         EventBridge/SQS
                                ↓
                    Lambda (Processador de Webhook)
                                ↓
                     DynamoDB (Eventos Processados)
```

### Componentes

#### 1. AWS Lambda + API Gateway

* A aplicação FastAPI seria empacotada como uma função Lambda usando `mangum` (adaptador ASGI para Lambda)
* O API Gateway exporia os endpoints REST com autenticação via API Key
* Escalabilidade automática: cada requisição dispara uma instância Lambda isolada

#### 2. Amazon RDS (PostgreSQL)

* O SQLite seria substituído pelo RDS PostgreSQL para persistência confiável
* Multi-AZ deployment para alta disponibilidade
* Read replicas para escalar consultas

#### 3. Amazon DynamoDB (Idempotência)

* A tabela de eventos processados migraria para DynamoDB
* Chave primária: `event_id` (garante unicidade)
* TTL para expurgo automático de eventos antigos
* Baixa latência e escalabilidade infinita

#### 4. Processamento Assíncrono (EventBridge/SQS)

* Webhooks seriam enfileirados via SQS para processamento assíncrono
* Desacopla o recebimento do processamento
* Permite retry com backoff exponencial

#### 5. CloudWatch

* Logs centralizados de todas as funções Lambda
* Alarmes para falhas de processamento
* Métricas de latência e taxa de erro

### Benefícios da Arquitetura

* **Escalabilidade:** Lambda escala horizontalmente conforme o tráfego
* **Resiliência:** SQS garante que nenhum webhook seja perdido
* **Custo:** Pagamento por uso (Lambda) + instâncias reservadas (RDS)
* **Manutenção:** Serviços gerenciados eliminam administração de servidores

## Simulação das Mutations do Pipefy

As mutations GraphQL foram estruturadas conforme a documentação oficial do Pipefy:

* **createCard:** Cria um card com `pipe_id` numérico e `fields_attributes` como array de objetos
* **updateCardField:** Atualiza campos individuais. Campos `label_select` exigem array com ID da label, campos `short_text` aceitam string simples

Os IDs utilizados (`pipe_id`, `field_id`, `labels`) são fictícios e simulam os valores que seriam obtidos via queries `pipe` e `start_form_fields` da API real.

## Observações

* O banco de dados `clientes.db` é criado automaticamente na primeira execução
* As mutations do Pipefy são apenas simuladas (montadas como string) e não enviadas para servidores reais
* A extensão SQLite para VS Code permite visializar os dados localmente
