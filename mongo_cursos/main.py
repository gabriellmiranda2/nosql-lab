"""Demonstração em terminal (tarefa 6).

Uso: python -m mongo_cursos.main
"""
from pymongo.errors import PyMongoError

from . import relatorios
from . import repositorio as repo
from .conexao import obter_banco
from .esquema import demonstrar_validacao
from .seed import popular


# ---------------------------------------------------------------------------
# Utilitários de interface
# ---------------------------------------------------------------------------
def tabela(linhas, colunas):
    """Imprime uma lista de dicts como tabela. colunas = [(chave, cabeçalho)]."""
    if not linhas:
        print("  (nenhum resultado)")
        return
    def fmt(v):
        if isinstance(v, float):
            return f"{v:.2f}"
        if isinstance(v, list):
            return ", ".join(map(str, v))
        return "" if v is None else str(v)
    larguras = [max(len(cab), *(len(fmt(l.get(ch))) for l in linhas)) for ch, cab in colunas]
    print("  " + " | ".join(cab.ljust(w) for (_, cab), w in zip(colunas, larguras)))
    print("  " + "-+-".join("-" * w for w in larguras))
    for l in linhas:
        print("  " + " | ".join(fmt(l.get(ch)).ljust(w) for (ch, _), w in zip(colunas, larguras)))


def perguntar(texto, padrao=None):
    valor = input(f"{texto}: ").strip()
    return valor if valor else padrao


def escolher(itens, rotulo, descrever):
    """Lista itens numerados e devolve o escolhido (ou None)."""
    if not itens:
        print(f"  Nenhum(a) {rotulo} disponível.")
        return None
    for i, item in enumerate(itens, 1):
        print(f"  {i:>2}. {descrever(item)}")
    op = perguntar(f"Número do(a) {rotulo} (Enter cancela)")
    if not op:
        return None
    if not op.isdigit() or not 1 <= int(op) <= len(itens):
        print("  Opção inválida.")
        return None
    return itens[int(op) - 1]


def escolher_aluno(db):
    return escolher(repo.listar_alunos(db), "aluno",
                    lambda a: f"{a['nome']} <{a['email']}>")


def escolher_curso(db, **filtros):
    return escolher(repo.buscar_cursos(db=db, **filtros), "curso",
                    lambda c: f"[{c['categoria']}] {c['titulo']} — R$ {c['preco']:.2f} "
                              f"— vagas: {c['vagas']}")


def escolher_matricula(db, aluno, so_concluidas=False):
    mats = repo.listar_matriculas_do_aluno(aluno["_id"], db)
    if so_concluidas:
        mats = [m for m in mats if m["concluida"]]
    return escolher(mats, "matrícula",
                    lambda m: f"{m['curso_titulo']} — {m['progresso']}%"
                              + (" ✔ concluída" if m["concluida"] else "")
                              + (f" — nota {m['nota']}" if "nota" in m else ""))


# ---------------------------------------------------------------------------
# Ações do menu
# ---------------------------------------------------------------------------
def acao_buscar(db):
    print("Categorias:", ", ".join(repo.listar_categorias(db)))
    categoria = perguntar("Categoria (Enter = todas)")
    preco = perguntar("Preço máximo (Enter = sem limite)")
    tag = perguntar("Tag (Enter = qualquer)")
    try:
        preco = float(preco.replace(",", ".")) if preco else None
    except ValueError:
        print("  Preço inválido; ignorando o filtro.")
        preco = None
    cursos = repo.buscar_cursos(categoria, preco, tag, db=db)
    print(f"\n{len(cursos)} curso(s) encontrado(s) (sem os módulos, pela projeção):")
    tabela([{**c, "_id": str(c["_id"]), "instrutor": c["instrutor"]["nome"]} for c in cursos],
           [("titulo", "Título"), ("categoria", "Categoria"), ("preco", "Preço"),
            ("carga_horaria", "Horas"), ("vagas", "Vagas"), ("tags", "Tags"),
            ("instrutor", "Instrutor")])


def acao_detalhes(db):
    curso = escolher_curso(db)
    if not curso:
        return
    c = repo.obter_curso(curso["_id"], db)
    print(f"\n{c['titulo']}  ({c['categoria']}, {c['carga_horaria']}h, R$ {c['preco']:.2f})")
    print(f"Instrutor: {c['instrutor']['nome']} <{c['instrutor']['email']}>")
    print(f"Tags: {', '.join(c.get('tags', []))} | Vagas: {c['vagas']}")
    for extra in ("certificado", "pre_requisitos", "materiais_extras"):
        if extra in c:
            print(f"{extra}: {c[extra]}")
    for m in sorted(c["modulos"], key=lambda m: m["ordem"]):
        print(f"  Módulo {m['ordem']}: {m['titulo']} -> {', '.join(m['aulas'])}")


def acao_matricular(db):
    aluno = escolher_aluno(db)
    if not aluno:
        return
    curso = escolher_curso(db)
    if not curso:
        return
    m = repo.matricular(aluno["_id"], curso["_id"], db)
    print(f"  ✔ {aluno['nome']} matriculado(a) em '{curso['titulo']}'. "
          f"Vagas restantes: {m['vagas_restantes']}.")


def acao_progresso(db):
    aluno = escolher_aluno(db)
    if not aluno:
        return
    mat = escolher_matricula(db, aluno)
    if not mat:
        return
    novo = perguntar("Novo progresso (0-100)")
    m = repo.atualizar_progresso(mat["_id"], novo, db)
    print(f"  ✔ Progresso: {m['progresso']}% — concluída: {m['concluida']}")


def acao_avaliar(db):
    aluno = escolher_aluno(db)
    if not aluno:
        return
    mat = escolher_matricula(db, aluno, so_concluidas=True)
    if not mat:
        return
    nota = perguntar("Nota (1 a 5)")
    m = repo.avaliar(mat["_id"], nota, db)
    print(f"  ✔ Avaliação registrada: nota {m['nota']}.")


def acao_rel_avaliacoes(db):
    print("\nRelatório 1 — Cursos mais bem avaliados")
    tabela(relatorios.cursos_mais_bem_avaliados(db=db),
           [("titulo", "Curso"), ("categoria", "Categoria"),
            ("media_nota", "Média"), ("avaliacoes", "Avaliações")])


def acao_rel_categorias(db):
    print("\nRelatório 2 — Resumo por categoria")
    tabela(relatorios.resumo_por_categoria(db=db),
           [("categoria", "Categoria"), ("cursos", "Cursos"),
            ("preco_medio", "Preço médio"), ("matriculas", "Matrículas"),
            ("receita", "Receita (R$)")])


def acao_rel_desempenho(db):
    print("\nRelatório 3 — Desempenho dos cursos (conclusão e progresso)")
    tabela(relatorios.desempenho_dos_cursos(db=db),
           [("titulo", "Curso"), ("matriculados", "Matric."),
            ("concluintes", "Concl."), ("taxa_conclusao", "Conclusão %"),
            ("progresso_medio", "Progresso médio %"), ("vagas_restantes", "Vagas")])


def acao_add_modulo(db):
    curso = escolher_curso(db)
    if not curso:
        return
    titulo = perguntar("Título do módulo")
    aulas = [a.strip() for a in (perguntar("Aulas (separadas por vírgula)") or "").split(",")
             if a.strip()]
    m = repo.adicionar_modulo(curso["_id"], {"titulo": titulo or "", "aulas": aulas}, db)
    print(f"  ✔ Módulo {m['ordem']} '{m['titulo']}' adicionado com $push.")


def acao_cadastrar_aluno(db):
    nome = perguntar("Nome")
    email = perguntar("E-mail")
    if not nome or not email:
        print("  Nome e e-mail são obrigatórios.")
        return
    a = repo.cadastrar_aluno(nome, email, db)
    print(f"  ✔ Aluno cadastrado: {a['nome']} <{a['email']}>")


def acao_remover_aluno(db):
    aluno = escolher_aluno(db)
    if not aluno:
        return
    if (perguntar(f"Remover {aluno['nome']} e suas matrículas? (s/N)", "n") or "").lower() != "s":
        return
    r = repo.remover_aluno(aluno["_id"], db)
    print(f"  ✔ Aluno removido; {r['matriculas_removidas']} matrícula(s) removida(s).")


MENU = [
    ("1", "Buscar cursos (filtros: categoria, preço máximo, tag)", acao_buscar),
    ("2", "Ver página de um curso (módulos e instrutor)", acao_detalhes),
    ("3", "Matricular aluno", acao_matricular),
    ("4", "Atualizar progresso", acao_progresso),
    ("5", "Avaliar curso concluído", acao_avaliar),
    ("6", "Relatório 1: cursos mais bem avaliados", acao_rel_avaliacoes),
    ("7", "Relatório 2: resumo por categoria", acao_rel_categorias),
    ("8", "Relatório 3: desempenho dos cursos", acao_rel_desempenho),
    ("9", "Adicionar módulo a um curso", acao_add_modulo),
    ("10", "Cadastrar aluno", acao_cadastrar_aluno),
    ("11", "Remover aluno (e suas matrículas)", acao_remover_aluno),
    ("12", "Demonstrar validação (curso com preço negativo)",
     lambda db: demonstrar_validacao(db)),
]


def main():
    db = obter_banco()
    try:
        db.client.admin.command("ping")
    except PyMongoError as erro:
        print(f"Não foi possível conectar ao MongoDB: {erro}")
        print("Verifique MONGO_URI/MONGO_DB (arquivo .env).")
        return
    if db.cursos.estimated_document_count() == 0:
        print("Banco vazio — executando a carga inicial (seed)...")
        print(popular(db))

    acoes = {cod: fn for cod, _, fn in MENU}
    while True:
        print("\n===== Aprenda+ — Catálogo (MongoDB) =====")
        for cod, texto, _ in MENU:
            print(f"{cod:>3}. {texto}")
        print("  0. Sair")
        op = input("Opção: ").strip()
        if op == "0":
            print("Até logo!")
            break
        acao = acoes.get(op)
        if not acao:
            print("Opção inválida.")
            continue
        try:
            acao(db)
        except repo.RegraNegocioError as erro:
            print(f"  ✘ {erro}")
        except PyMongoError as erro:
            print(f"  ✘ Erro do MongoDB: {erro}")


if __name__ == "__main__":
    try:
        main()
    except (KeyboardInterrupt, EOFError):
        print("\nAté logo!")
