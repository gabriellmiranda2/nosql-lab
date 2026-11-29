"""Criação das coleções com validação ($jsonSchema) e índices (tarefa 3).

Execute ``python -m mongo_cursos.esquema`` para criar/atualizar as coleções e
ver a demonstração de que um curso com preço negativo é rejeitado.
"""
from pymongo import ASCENDING, DESCENDING
from pymongo.errors import CollectionInvalid, WriteError

from .conexao import obter_banco

# ---------------------------------------------------------------------------
# Validadores
# ---------------------------------------------------------------------------
VALIDADOR_CURSOS = {
    "$jsonSchema": {
        "bsonType": "object",
        "required": ["titulo", "categoria", "preco", "vagas", "modulos"],
        "properties": {
            "titulo": {"bsonType": "string", "minLength": 1,
                       "description": "obrigatório, texto"},
            "categoria": {"bsonType": "string", "minLength": 1,
                          "description": "obrigatório, texto"},
            "carga_horaria": {"bsonType": ["int", "long", "double"], "minimum": 0},
            "preco": {"bsonType": ["int", "long", "double", "decimal"],
                      "minimum": 0,
                      "description": "obrigatório, número >= 0"},
            "vagas": {"bsonType": ["int", "long"], "minimum": 0,
                      "description": "obrigatório, inteiro >= 0"},
            "tags": {"bsonType": "array", "items": {"bsonType": "string"}},
            "instrutor": {
                "bsonType": "object",
                "required": ["nome", "email"],
                "properties": {
                    "nome": {"bsonType": "string"},
                    "email": {"bsonType": "string"},
                },
            },
            "modulos": {
                "bsonType": "array",
                "description": "obrigatório, lista ordenada de módulos",
                "items": {
                    "bsonType": "object",
                    "required": ["ordem", "titulo", "aulas"],
                    "properties": {
                        "ordem": {"bsonType": ["int", "long"], "minimum": 1},
                        "titulo": {"bsonType": "string"},
                        "aulas": {"bsonType": "array",
                                  "items": {"bsonType": "string"}},
                    },
                },
            },
        },
    }
}

VALIDADOR_ALUNOS = {
    "$jsonSchema": {
        "bsonType": "object",
        "required": ["nome", "email", "data_cadastro"],
        "properties": {
            "nome": {"bsonType": "string", "minLength": 1},
            "email": {"bsonType": "string", "pattern": "^[^@\\s]+@[^@\\s]+$"},
            "data_cadastro": {"bsonType": "date"},
        },
    }
}

VALIDADOR_MATRICULAS = {
    "$jsonSchema": {
        "bsonType": "object",
        "required": ["aluno_id", "curso_id", "data", "progresso", "concluida"],
        "properties": {
            "aluno_id": {"bsonType": "objectId"},
            "curso_id": {"bsonType": "objectId"},
            "data": {"bsonType": "date"},
            "progresso": {"bsonType": ["int", "long", "double"],
                          "minimum": 0, "maximum": 100},
            "concluida": {"bsonType": "bool"},
            "nota": {"bsonType": ["int", "long"], "minimum": 1, "maximum": 5},
        },
    }
}

VALIDADORES = {
    "cursos": VALIDADOR_CURSOS,
    "alunos": VALIDADOR_ALUNOS,
    "matriculas": VALIDADOR_MATRICULAS,
}


def _criar_ou_atualizar(db, nome, validador):
    """Cria a coleção com validador; se já existir, atualiza via collMod."""
    try:
        db.create_collection(nome, validator=validador,
                             validationLevel="strict",
                             validationAction="error")
    except CollectionInvalid:  # já existe
        db.command("collMod", nome, validator=validador,
                   validationLevel="strict", validationAction="error")


def criar_indices(db):
    # cursos: buscas do site (categoria/preço/tag) e chave natural do seed
    db.cursos.create_index([("slug", ASCENDING)], unique=True, name="uk_slug")
    db.cursos.create_index([("categoria", ASCENDING), ("preco", ASCENDING)],
                           name="ix_categoria_preco")
    db.cursos.create_index([("tags", ASCENDING)], name="ix_tags")
    # alunos: e-mail único (regra de negócio)
    db.alunos.create_index([("email", ASCENDING)], unique=True, name="uk_email")
    # matriculas: um aluno não pode se matricular duas vezes no mesmo curso
    db.matriculas.create_index([("aluno_id", ASCENDING), ("curso_id", ASCENDING)],
                               unique=True, name="uk_aluno_curso")
    db.matriculas.create_index([("curso_id", ASCENDING), ("nota", DESCENDING)],
                               name="ix_curso_nota")


def criar_esquema(db=None):
    """Cria (ou atualiza) as três coleções com validação e índices."""
    db = db if db is not None else obter_banco()
    for nome, validador in VALIDADORES.items():
        _criar_ou_atualizar(db, nome, validador)
    criar_indices(db)
    return db


def demonstrar_validacao(db=None):
    """Tenta inserir um curso com preço negativo e mostra a rejeição."""
    db = db if db is not None else obter_banco()
    invalido = {
        "titulo": "Curso Inválido",
        "categoria": "Teste",
        "preco": -10.0,  # viola preco >= 0
        "vagas": 5,
        "modulos": [],
        "slug": "curso-invalido-demo",
    }
    print("Tentando inserir curso com preco = -10.0 ...")
    try:
        db.cursos.insert_one(invalido)
    except WriteError as erro:
        print("✔ Rejeitado pelo MongoDB (Document failed validation).")
        detalhes = (erro.details or {}).get("errInfo", {}).get("details")
        if detalhes:
            print("  Detalhes:", detalhes)
        return True
    # Se chegou aqui, a validação não está ativa: desfaz e avisa.
    db.cursos.delete_one({"slug": "curso-invalido-demo"})
    print("✘ O documento foi aceito — o validador não está ativo!")
    return False


if __name__ == "__main__":
    banco = criar_esquema()
    print(f"Coleções e índices criados no banco '{banco.name}'.")
    demonstrar_validacao(banco)
