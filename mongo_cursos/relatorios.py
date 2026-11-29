"""Relatórios do painel da coordenação (pipelines de agregação)."""
from .conexao import obter_banco


def _db(db):
    return db if db is not None else obter_banco()


def cursos_mais_bem_avaliados(limite=10, db=None):
    """Relatório 1 — ranking de cursos pela média das notas (1 a 5)."""
    return list(_db(db).matriculas.aggregate([
        {"$match": {"nota": {"$exists": True}}},
        {"$group": {"_id": "$curso_id",
                    "media_nota": {"$avg": "$nota"},
                    "avaliacoes": {"$sum": 1}}},
        {"$lookup": {"from": "cursos", "localField": "_id",
                     "foreignField": "_id", "as": "curso"}},
        {"$unwind": "$curso"},
        {"$project": {"_id": 0, "titulo": "$curso.titulo",
                      "categoria": "$curso.categoria",
                      "media_nota": {"$round": ["$media_nota", 2]},
                      "avaliacoes": 1}},
        {"$sort": {"media_nota": -1, "avaliacoes": -1, "titulo": 1}},
        {"$limit": limite},
    ]))


def resumo_por_categoria(db=None):
    """Relatório 2 — por categoria: nº de cursos, preço médio, matrículas e receita."""
    return list(_db(db).cursos.aggregate([
        {"$lookup": {"from": "matriculas", "localField": "_id",
                     "foreignField": "curso_id", "as": "mats"}},
        {"$project": {"categoria": 1, "preco": 1,
                      "qtd_mats": {"$size": "$mats"}}},
        {"$group": {"_id": "$categoria",
                    "cursos": {"$sum": 1},
                    "preco_medio": {"$avg": "$preco"},
                    "matriculas": {"$sum": "$qtd_mats"},
                    "receita": {"$sum": {"$multiply": ["$preco", "$qtd_mats"]}}}},
        {"$project": {"_id": 0, "categoria": "$_id", "cursos": 1, "matriculas": 1,
                      "preco_medio": {"$round": ["$preco_medio", 2]},
                      "receita": {"$round": ["$receita", 2]}}},
        {"$sort": {"receita": -1}},
    ]))


def desempenho_dos_cursos(db=None):
    """Relatório 3 — por curso com matrículas: matriculados, concluintes,
    taxa de conclusão (%), progresso médio e vagas restantes."""
    return list(_db(db).matriculas.aggregate([
        {"$group": {"_id": "$curso_id",
                    "matriculados": {"$sum": 1},
                    "concluintes": {"$sum": {"$cond": ["$concluida", 1, 0]}},
                    "progresso_medio": {"$avg": "$progresso"}}},
        {"$lookup": {"from": "cursos", "localField": "_id",
                     "foreignField": "_id", "as": "curso"}},
        {"$unwind": "$curso"},
        {"$project": {"_id": 0, "titulo": "$curso.titulo",
                      "vagas_restantes": "$curso.vagas",
                      "matriculados": 1, "concluintes": 1,
                      "taxa_conclusao": {"$round": [{"$multiply": [
                          {"$divide": ["$concluintes", "$matriculados"]}, 100]}, 1]},
                      "progresso_medio": {"$round": ["$progresso_medio", 1]}}},
        {"$sort": {"taxa_conclusao": -1, "matriculados": -1, "titulo": 1}},
    ]))
