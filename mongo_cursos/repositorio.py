"""Operações CRUD sobre o catálogo (tarefa 5) e regras de negócio."""
from datetime import datetime

from bson import ObjectId
from bson.errors import InvalidId
from pymongo import ReturnDocument
from pymongo.errors import DuplicateKeyError

from .conexao import obter_banco


class RegraNegocioError(Exception):
    """Erro de violação de regra de negócio (mensagem amigável ao usuário)."""


def _db(db):
    return db if db is not None else obter_banco()


def _oid(valor, nome="id"):
    if isinstance(valor, ObjectId):
        return valor
    try:
        return ObjectId(str(valor).strip())
    except (InvalidId, TypeError):
        raise RegraNegocioError(f"{nome} inválido: {valor!r}") from None


# ---------------------------------------------------------------------------
# Cursos
# ---------------------------------------------------------------------------
PROJECAO_LISTAGEM = {"modulos": 0}  # a listagem do site não precisa dos módulos


def buscar_cursos(categoria=None, preco_max=None, tag=None, db=None):
    """Busca cursos com filtros opcionais; a projeção NÃO retorna os módulos."""
    filtro = {}
    if categoria:
        filtro["categoria"] = categoria
    if preco_max is not None:
        filtro["preco"] = {"$lte": float(preco_max)}
    if tag:
        filtro["tags"] = tag  # casa com qualquer elemento do array
    cursor = _db(db).cursos.find(filtro, PROJECAO_LISTAGEM).sort(
        [("categoria", 1), ("preco", 1)])
    return list(cursor)


def obter_curso(curso_id, db=None):
    """Página do curso: um único find traz tudo (módulos e instrutor embutidos)."""
    return _db(db).cursos.find_one({"_id": _oid(curso_id, "curso_id")})


def listar_categorias(db=None):
    return sorted(_db(db).cursos.distinct("categoria"))


def adicionar_modulo(curso_id, modulo, db=None):
    """Acrescenta um módulo ao final da lista com $push.

    ``modulo`` deve ter ``titulo`` e ``aulas``; se ``ordem`` não for informada,
    usa a próxima posição.
    """
    db = _db(db)
    curso_id = _oid(curso_id, "curso_id")
    if not modulo.get("titulo"):
        raise RegraNegocioError("O módulo precisa de um título.")
    modulo = {"titulo": modulo["titulo"], "aulas": list(modulo.get("aulas", [])),
              **({"ordem": int(modulo["ordem"])} if "ordem" in modulo else {})}
    if "ordem" not in modulo:
        atual = db.cursos.find_one({"_id": curso_id}, {"modulos.ordem": 1})
        if atual is None:
            raise RegraNegocioError("Curso não encontrado.")
        modulo["ordem"] = max((m["ordem"] for m in atual.get("modulos", [])), default=0) + 1
    resultado = db.cursos.update_one({"_id": curso_id}, {"$push": {"modulos": modulo}})
    if resultado.matched_count == 0:
        raise RegraNegocioError("Curso não encontrado.")
    return modulo


# ---------------------------------------------------------------------------
# Alunos
# ---------------------------------------------------------------------------
def listar_alunos(db=None):
    return list(_db(db).alunos.find().sort("nome", 1))


def obter_aluno_por_email(email, db=None):
    return _db(db).alunos.find_one({"email": email.strip().lower()})


def cadastrar_aluno(nome, email, db=None):
    doc = {"nome": nome.strip(), "email": email.strip().lower(),
           "data_cadastro": datetime.now()}
    try:
        doc["_id"] = _db(db).alunos.insert_one(doc).inserted_id
    except DuplicateKeyError:
        raise RegraNegocioError(f"Já existe aluno com o e-mail {doc['email']}.") from None
    return doc


def remover_aluno(aluno_id, db=None):
    """Remove o aluno e também todas as matrículas dele (devolvendo as vagas)."""
    db = _db(db)
    aluno_id = _oid(aluno_id, "aluno_id")
    if db.alunos.count_documents({"_id": aluno_id}, limit=1) == 0:
        raise RegraNegocioError("Aluno não encontrado.")
    matriculas = list(db.matriculas.find({"aluno_id": aluno_id}, {"curso_id": 1}))
    removidas = db.matriculas.delete_many({"aluno_id": aluno_id}).deleted_count
    for m in matriculas:  # libera a vaga que a matrícula ocupava
        db.cursos.update_one({"_id": m["curso_id"]}, {"$inc": {"vagas": 1}})
    db.alunos.delete_one({"_id": aluno_id})
    return {"aluno_removido": True, "matriculas_removidas": removidas}


# ---------------------------------------------------------------------------
# Matrículas
# ---------------------------------------------------------------------------
def matricular(aluno_id, curso_id, db=None):
    """Matricula o aluno no curso respeitando as regras de negócio.

    * aluno não pode se matricular duas vezes no mesmo curso (índice único
      ``(aluno_id, curso_id)``);
    * curso sem vagas não aceita matrícula: a vaga é reservada de forma
      atômica com ``{vagas: {$gt: 0}}`` + ``$inc: -1``.
    """
    db = _db(db)
    aluno_id, curso_id = _oid(aluno_id, "aluno_id"), _oid(curso_id, "curso_id")
    if db.alunos.count_documents({"_id": aluno_id}, limit=1) == 0:
        raise RegraNegocioError("Aluno não encontrado.")
    if db.matriculas.count_documents({"aluno_id": aluno_id, "curso_id": curso_id}, limit=1):
        raise RegraNegocioError("Aluno já está matriculado neste curso.")

    curso = db.cursos.find_one_and_update(
        {"_id": curso_id, "vagas": {"$gt": 0}},
        {"$inc": {"vagas": -1}},
        projection={"titulo": 1, "vagas": 1},
        return_document=ReturnDocument.AFTER,
    )
    if curso is None:
        if db.cursos.count_documents({"_id": curso_id}, limit=1) == 0:
            raise RegraNegocioError("Curso não encontrado.")
        raise RegraNegocioError("Curso sem vagas: matrícula não aceita.")

    doc = {"aluno_id": aluno_id, "curso_id": curso_id, "data": datetime.now(),
           "progresso": 0, "concluida": False}
    try:
        doc["_id"] = db.matriculas.insert_one(doc).inserted_id
    except DuplicateKeyError:  # corrida: outra requisição matriculou antes
        db.cursos.update_one({"_id": curso_id}, {"$inc": {"vagas": 1}})
        raise RegraNegocioError("Aluno já está matriculado neste curso.") from None
    doc["vagas_restantes"] = curso["vagas"]
    return doc


def listar_matriculas_do_aluno(aluno_id, db=None):
    """Matrículas do aluno com o título do curso ($lookup)."""
    return list(_db(db).matriculas.aggregate([
        {"$match": {"aluno_id": _oid(aluno_id, "aluno_id")}},
        {"$lookup": {"from": "cursos", "localField": "curso_id",
                     "foreignField": "_id", "as": "curso"}},
        {"$unwind": "$curso"},
        {"$project": {"curso_titulo": "$curso.titulo", "progresso": 1,
                      "concluida": 1, "nota": 1, "data": 1}},
        {"$sort": {"data": 1}},
    ]))


def atualizar_progresso(matricula_id, progresso, db=None):
    """Atualiza o progresso com $set; ao chegar a 100 marca concluida: true."""
    try:
        progresso = float(progresso)
    except (TypeError, ValueError):
        raise RegraNegocioError("Progresso deve ser numérico.") from None
    if not 0 <= progresso <= 100:
        raise RegraNegocioError("Progresso deve estar entre 0 e 100.")
    if progresso.is_integer():
        progresso = int(progresso)

    alteracoes = {"progresso": progresso, "concluida": progresso >= 100}
    operacao = {"$set": alteracoes}
    if progresso >= 100:
        alteracoes["data_conclusao"] = datetime.now()
    else:  # voltou a ficar incompleta: não pode manter conclusão/nota
        operacao["$unset"] = {"data_conclusao": "", "nota": ""}

    atualizado = _db(db).matriculas.find_one_and_update(
        {"_id": _oid(matricula_id, "matricula_id")}, operacao,
        return_document=ReturnDocument.AFTER)
    if atualizado is None:
        raise RegraNegocioError("Matrícula não encontrada.")
    return atualizado


def avaliar(matricula_id, nota, db=None):
    """Registra a nota (1 a 5) de uma matrícula concluída."""
    try:
        nota = int(nota)
    except (TypeError, ValueError):
        raise RegraNegocioError("A nota deve ser um inteiro de 1 a 5.") from None
    if not 1 <= nota <= 5:
        raise RegraNegocioError("A nota deve ser um inteiro de 1 a 5.")
    db = _db(db)
    matricula_id = _oid(matricula_id, "matricula_id")
    atualizado = db.matriculas.find_one_and_update(
        {"_id": matricula_id, "concluida": True}, {"$set": {"nota": nota}},
        return_document=ReturnDocument.AFTER)
    if atualizado is None:
        if db.matriculas.count_documents({"_id": matricula_id}, limit=1) == 0:
            raise RegraNegocioError("Matrícula não encontrada.")
        raise RegraNegocioError("Só é possível avaliar um curso concluído (progresso 100%).")
    return atualizado
