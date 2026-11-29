"""Carga inicial da base (tarefa 4).

Uso:
    python -m mongo_cursos.seed           # popula (idempotente)
    python -m mongo_cursos.seed --reset   # apaga tudo e popula de novo

Idempotência
------------
* Os dados são gerados de forma determinística (``random.Random(42)`` e
  ``Faker.seed(42)``), então toda execução gera exatamente os mesmos registros.
* Cada documento tem uma chave natural com índice único: ``slug`` (cursos),
  ``email`` (alunos) e o par ``(aluno_id, curso_id)`` (matrículas).
* Antes do ``insert_many`` o script descarta o que já existe no banco; portanto
  rodar duas vezes não duplica nada (a segunda execução insere 0 documentos).
"""
import random
import sys
import unicodedata
from datetime import datetime, timedelta

from faker import Faker

from .conexao import obter_banco
from .esquema import criar_esquema

SEMENTE = 42
QTD_ALUNOS = 12
QTD_MATRICULAS = 40
DATA_BASE = datetime(2026, 1, 5, 9, 0, 0)

CATALOGO = {
    "Dados": [
        "Python para Análise de Dados", "SQL do Zero ao Avançado",
        "Estatística para Ciência de Dados", "Power BI na Prática",
        "Machine Learning com scikit-learn", "Engenharia de Dados com Spark",
        "MongoDB para Desenvolvedores",
    ],
    "Programação": [
        "Lógica de Programação", "JavaScript Moderno", "Java Orientado a Objetos",
        "APIs REST com FastAPI", "Git e GitHub Essencial", "Go para Iniciantes",
        "Testes Automatizados em Python",
    ],
    "Design": [
        "Fundamentos de UI Design", "UX Research na Prática", "Figma Completo",
        "Design de Interfaces Mobile", "Tipografia e Cores", "Design System",
        "Ilustração Digital",
    ],
    "Negócios": [
        "Gestão de Projetos Ágeis", "Scrum na Prática", "Empreendedorismo Digital",
        "Finanças para Não Financeiros", "Liderança de Equipes",
        "Excel para Negócios", "OKRs e Metas",
    ],
    "Marketing": [
        "Marketing Digital", "SEO na Prática", "Copywriting",
        "Gestão de Redes Sociais", "Google Ads", "Marketing de Conteúdo",
        "Growth Hacking",
    ],
}

TAGS_POR_CATEGORIA = {
    "Dados": ["python", "sql", "pandas", "bi", "estatistica", "ml", "nosql"],
    "Programação": ["python", "javascript", "java", "git", "api", "testes", "backend"],
    "Design": ["ui", "ux", "figma", "mobile", "prototipacao", "criatividade"],
    "Negócios": ["gestao", "agil", "scrum", "financas", "lideranca", "excel"],
    "Marketing": ["seo", "ads", "conteudo", "redes-sociais", "growth", "copy"],
}
NIVEIS = ["iniciante", "intermediario", "avancado"]
NOMES_MODULOS = ["Introdução", "Fundamentos", "Conceitos Intermediários",
                 "Ferramentas", "Prática Guiada", "Estudo de Caso",
                 "Tópicos Avançados", "Projeto Final"]


def slugify(texto: str) -> str:
    sem_acento = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    return "-".join("".join(c if c.isalnum() else " " for c in sem_acento.lower()).split())


# ---------------------------------------------------------------------------
# Geração (determinística)
# ---------------------------------------------------------------------------
def gerar_cursos(rng: random.Random, fake: Faker):
    cursos = []
    for categoria, titulos in CATALOGO.items():
        for titulo in titulos:
            qtd_modulos = rng.randint(3, 8)
            modulos = []
            for ordem in range(1, qtd_modulos + 1):
                nome_mod = NOMES_MODULOS[(ordem - 1) % len(NOMES_MODULOS)]
                aulas = [f"Aula {ordem}.{n}" for n in range(1, rng.randint(2, 5) + 1)]
                modulos.append({"ordem": ordem, "titulo": nome_mod, "aulas": aulas})

            nome_instrutor = fake.name()
            usuario = slugify(nome_instrutor).replace("-", ".")
            curso = {
                "slug": slugify(titulo),
                "titulo": titulo,
                "categoria": categoria,
                "carga_horaria": qtd_modulos * rng.choice([4, 5, 6]),
                "preco": round(rng.uniform(49.9, 499.9), 2),
                "vagas": rng.randint(15, 40),
                "tags": sorted(set(rng.sample(TAGS_POR_CATEGORIA[categoria], 2))
                               | {rng.choice(NIVEIS)}),
                "instrutor": {"nome": nome_instrutor,
                              "email": f"{usuario}@aprendamais.com"},
                "modulos": modulos,
            }
            # Atributos opcionais: o esquema flexível do MongoDB permite que só
            # alguns cursos os tenham, sem migração.
            if rng.random() < 0.5:
                curso["certificado"] = True
            if rng.random() < 0.3:
                curso["pre_requisitos"] = [rng.choice(titulos)]
            if rng.random() < 0.3:
                curso["materiais_extras"] = ["Apostila em PDF", "Repositório de exemplos"]
            cursos.append(curso)
    # Um curso esgotado para demonstrar a regra "sem vagas não aceita matrícula"
    cursos[-1]["vagas"] = 0
    return cursos


def gerar_alunos(rng: random.Random, fake: Faker):
    alunos, emails = [], set()
    while len(alunos) < QTD_ALUNOS:
        nome = fake.name()
        email = f"{slugify(nome).replace('-', '.')}@email.com"
        if email in emails:
            continue
        emails.add(email)
        alunos.append({
            "nome": nome,
            "email": email,
            "data_cadastro": DATA_BASE + timedelta(days=rng.randint(0, 60)),
        })
    return alunos


def gerar_matriculas(rng: random.Random, cursos, alunos):
    """Gera pares (email, slug) únicos + dados da matrícula."""
    slugs_disponiveis = [c["slug"] for c in cursos if c["vagas"] > 0]
    pares, matriculas = set(), []
    while len(matriculas) < QTD_MATRICULAS:
        aluno = rng.choice(alunos)
        slug = rng.choice(slugs_disponiveis)
        if (aluno["email"], slug) in pares:
            continue
        pares.add((aluno["email"], slug))
        progresso = rng.choice([0, 10, 25, 40, 50, 60, 75, 90, 100, 100, 100])
        m = {
            "_email": aluno["email"],
            "_slug": slug,
            "data": aluno["data_cadastro"] + timedelta(days=rng.randint(1, 90)),
            "progresso": progresso,
            "concluida": progresso == 100,
        }
        if progresso == 100:
            m["data_conclusao"] = m["data"] + timedelta(days=rng.randint(10, 60))
            if rng.random() < 0.85:  # a maioria dos concluintes avalia
                m["nota"] = rng.choice([3, 4, 4, 5, 5])
        matriculas.append(m)
    return matriculas


# ---------------------------------------------------------------------------
# Carga
# ---------------------------------------------------------------------------
def popular(db=None, reset=False):
    db = db if db is not None else obter_banco()
    if reset:
        for nome in ("matriculas", "alunos", "cursos"):
            db.drop_collection(nome)
    criar_esquema(db)

    rng = random.Random(SEMENTE)
    Faker.seed(SEMENTE)
    fake = Faker("pt_BR")
    cursos = gerar_cursos(rng, fake)
    alunos = gerar_alunos(rng, fake)
    matriculas = gerar_matriculas(rng, cursos, alunos)

    # --- cursos -----------------------------------------------------------
    existentes = {d["slug"] for d in db.cursos.find({}, {"slug": 1})}
    novos_cursos = [c for c in cursos if c["slug"] not in existentes]
    if novos_cursos:
        db.cursos.insert_many(novos_cursos)

    # --- alunos -----------------------------------------------------------
    existentes = {d["email"] for d in db.alunos.find({}, {"email": 1})}
    novos_alunos = [a for a in alunos if a["email"] not in existentes]
    if novos_alunos:
        db.alunos.insert_many(novos_alunos)

    # --- matrículas (referências por ObjectId) ----------------------------
    id_curso = {d["slug"]: d["_id"] for d in db.cursos.find({}, {"slug": 1})}
    id_aluno = {d["email"]: d["_id"] for d in db.alunos.find({}, {"email": 1})}
    existentes = {(d["aluno_id"], d["curso_id"])
                  for d in db.matriculas.find({}, {"aluno_id": 1, "curso_id": 1})}
    novas = []
    for m in matriculas:
        aluno_id, curso_id = id_aluno.get(m["_email"]), id_curso.get(m["_slug"])
        if aluno_id is None or curso_id is None or (aluno_id, curso_id) in existentes:
            continue
        doc = {k: v for k, v in m.items() if not k.startswith("_")}
        doc.update(aluno_id=aluno_id, curso_id=curso_id)
        novas.append(doc)
    if novas:
        db.matriculas.insert_many(novas)
        # cada matrícula ocupa uma vaga do curso
        for doc in novas:
            db.cursos.update_one({"_id": doc["curso_id"]}, {"$inc": {"vagas": -1}})

    resumo = {
        "cursos_inseridos": len(novos_cursos),
        "alunos_inseridos": len(novos_alunos),
        "matriculas_inseridas": len(novas),
        "total_cursos": db.cursos.count_documents({}),
        "total_categorias": len(db.cursos.distinct("categoria")),
        "total_alunos": db.alunos.count_documents({}),
        "total_matriculas": db.matriculas.count_documents({}),
    }
    return resumo


if __name__ == "__main__":
    r = popular(reset="--reset" in sys.argv)
    print("Inseridos agora -> cursos: {cursos_inseridos}, alunos: {alunos_inseridos}, "
          "matrículas: {matriculas_inseridas}".format(**r))
    print("Total no banco  -> cursos: {total_cursos} ({total_categorias} categorias), "
          "alunos: {total_alunos}, matrículas: {total_matriculas}".format(**r))
