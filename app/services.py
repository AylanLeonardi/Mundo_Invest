PIPE_ID = 123456789

FIELD_IDS = {
    "nome": "nome_do_cliente",
    "email": "email_do_cliente", 
    "patrimonio": "patrimonio_do_cliente",
    "status": "status_do_card",
    "prioridade": "prioridade_do_card"
}

LABEL_IDS = {
    "alta": "3145549",
    "media": "3145540",
    "baixa": "3145541"
}

def montar_mutation_criacao(nome: str, email: str, patrimonio: float) -> str:
    mutation = f"""
    mutation {{
      createCard(input: {{
        pipe_id: {PIPE_ID}
        fields_attributes: [
          {{
            field_id: "{FIELD_IDS['nome']}"
            field_value: "{nome}"
          }},
          {{
            field_id: "{FIELD_IDS['email']}"
            field_value: "{email}"
          }},
          {{
            field_id: "{FIELD_IDS['patrimonio']}"
            field_value: "{patrimonio}"
          }}
        ]
      }}) {{
        card {{
          id
        }}
      }}
    }}
    """
    return mutation.strip()


def montar_mutation_atualizacao_status(card_id: int, novo_status: str) -> str:
    mutation = f"""
    mutation {{
      updateCardField(input: {{
        card_id: {card_id}
        field_id: "{FIELD_IDS['status']}"
        new_value: "{novo_status}"
      }}) {{
        success
        card {{
          id
        }}
      }}
    }}
    """
    return mutation.strip()


def montar_mutation_atualizacao_prioridade(card_id: int, prioridade: str) -> str:
    
    mutation = f"""
    mutation {{
      updateCardField(input: {{
        card_id: {card_id}
        field_id: "{FIELD_IDS['prioridade']}"
        new_value: ["{prioridade}"]
      }}) {{
        success
        card {{
          id
        }}
      }}
    }}
    """
    return mutation.strip()


def montar_mutations_webhook(card_id: int, status: str, prioridade: str) -> dict:
    return {
        "atualizacao_status": montar_mutation_atualizacao_status(card_id, status),
        "atualizacao_prioridade": montar_mutation_atualizacao_prioridade(card_id, prioridade)
    }