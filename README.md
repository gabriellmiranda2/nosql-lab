# nosql-lab — Catálogo da plataforma Aprenda+ em MongoDB

Projeto da atividade **"MongoDB: catálogo da plataforma Aprenda+"**. O pacote
`mongo_cursos/` modela o catálogo em MongoDB, cria as coleções com validação,
popula a base, implementa o CRUD e oferece um menu de terminal com as consultas
do site e os relatórios do painel da coordenação.

## Estrutura

```
nosql-lab/
├── README.md
├── requirements.txt
├── docker-compose.yml      # MongoDB local (opcional, alternativa ao Atlas)
├── .env.example            # modelo de configuração (MONGO_URI / MONGO_DB)
└── mongo_cursos/
    ├── __init__.py
    ├── conexao.py          # 1. obter_banco(): lê MONGO_URI e MONGO_DB e instancia o MongoClient
    ├── esquema.py          # 3. coleções com $jsonSchema + índices + demonstração do preço negativo
    ├── seed.py             # 4. carga inicial idempotente com insert_many (random + Faker)
    ├── repositorio.py      # 5. CRUD e regras de negócio
    ├── relatorios.py       #    três relatórios (pipelines de agregação)
    └── main.py             # 6. menu de terminal
```

## Como executar

Requisitos: **Python 3.9+** e um MongoDB **4.2+** (MongoDB Atlas, gratuito, ou
local via Docker).

### 1. Instalar as dependências

```bash
git clone https://github.com/gabriellmiranda2/nosql-lab.git
cd nosql-lab
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

> **Linux (Ubuntu/Debian):** use `python3` no lugar de `python` em todos os
> comandos deste README. Use o ambiente virtual (`.venv`): em distribuições
> recentes, o `pip install` fora dele falha com o erro
> `externally-managed-environment`. Se faltar o Python, o venv ou o git:
>
> ```bash
> sudo apt install -y git python3 python3-venv python3-pip
> ```
>
> Ao abrir um novo terminal, entre na pasta e reative o ambiente com
> `source .venv/bin/activate` antes de rodar o projeto.

### 2. Configurar a conexão

Copie `.env.example` para `.env` e preencha (ou exporte as variáveis no shell):

```bash
cp .env.example .env
```

| Variável    | Exemplo                                                       |
|-------------|---------------------------------------------------------------|
| `MONGO_URI` | `mongodb+srv://usuario:senha@cluster0.xxxxx.mongodb.net/` (Atlas) ou `mongodb://localhost:27017` |
| `MONGO_DB`  | `aprendamais`                                                 |

* **Atlas:** crie um cluster M0 gratuito, um usuário de banco em *Database
  Access*, libere seu IP em *Network Access* e copie a *connection string* em
  *Connect → Drivers*.
* **Local com Docker:** `docker compose up -d` sobe um MongoDB em
  `localhost:27017` (é o valor padrão; nem precisa de `.env`).

#### Docker no Linux (Ubuntu/Debian)

Se `docker compose up -d` responder `unknown shorthand flag: 'd' in -d`, o
plugin *compose* não está instalado. Se responder `permission denied`, o seu
usuário não tem acesso ao Docker. Nos dois casos:

```bash
sudo apt install -y docker.io docker-compose-v2
sudo docker compose up -d
```

Para usar o Docker sem `sudo`, adicione seu usuário ao grupo `docker` e abra
uma nova sessão (ou reinicie):

```bash
sudo usermod -aG docker $USER
```

Para conferir se o MongoDB está rodando: `sudo docker ps` deve listar o
contêiner `aprendamais-mongo`. Para parar: `sudo docker compose down` (os
dados ficam salvos no volume `mongo_dados`).

### 3. Criar as coleções e demonstrar a validação

```bash
python -m mongo_cursos.esquema
```

Saída esperada:

```
Coleções e índices criados no banco 'aprendamais'.
Tentando inserir curso com preco = -10.0 ...
✔ Rejeitado pelo MongoDB (Document failed validation).
```

### 4. Popular a base

```bash
python -m mongo_cursos.seed          # rode quantas vezes quiser: não duplica
python -m mongo_cursos.seed --reset  # apaga as três coleções e recria do zero
```

Primeira execução: 35 cursos em 5 categorias, 12 alunos e 40 matrículas. A
segunda execução informa `Inseridos agora -> cursos: 0, alunos: 0, matrículas: 0`.

### 5. Abrir o menu

```bash
python -m mongo_cursos.main
```

```
===== Aprenda+ — Catálogo (MongoDB) =====
  1. Buscar cursos (filtros: categoria, preço máximo, tag)
  2. Ver página de um curso (módulos e instrutor)
  3. Matricular aluno
  4. Atualizar progresso
  5. Avaliar curso concluído
  6. Relatório 1: cursos mais bem avaliados
  7. Relatório 2: resumo por categoria
  8. Relatório 3: desempenho dos cursos
  9. Adicionar módulo a um curso
 10. Cadastrar aluno
 11. Remover aluno (e suas matrículas)
 12. Demonstrar validação (curso com preço negativo)
  0. Sair
```

Se o banco estiver vazio, o menu executa o seed automaticamente. Alunos, cursos
e matrículas são escolhidos por número numa lista, então não é preciso digitar
nenhum `ObjectId`.

## Como cada tarefa foi atendida

| Tarefa | Onde | Como |
|---|---|---|
| 1. Conexão | `conexao.py` | `obter_banco()` lê `MONGO_URI` e `MONGO_DB` (do ambiente ou do `.env`), instancia um `MongoClient` reaproveitado e devolve o `Database`. |
| 2. Modelagem | `cursos`, `alunos`, `matriculas` | Módulos e instrutor embutidos no curso; matrículas em coleção própria com `aluno_id` e `curso_id`. Justificativas abaixo. |
| 3. Validação | `esquema.py` | `create_collection(..., validator={"$jsonSchema": ...})` exige `titulo`, `categoria`, `preco >= 0`, `vagas >= 0` e `modulos` como array. `demonstrar_validacao()` tenta inserir `preco: -10` e mostra o `WriteError`. Alunos e matrículas também têm validador (e-mail, progresso de 0 a 100, nota de 1 a 5). |
| 4. Carga inicial | `seed.py` | `insert_many` com dados gerados por `random.Random(42)` e `Faker("pt_BR")` com semente fixa. Os volumes passam do mínimo: 35 cursos, 5 categorias, 12 alunos, 40 matrículas. **Idempotente:** os dados são determinísticos, cada documento tem chave natural com índice único (`slug`, `email`, `(aluno_id, curso_id)`) e o script só insere o que ainda não existe. |
| 5. CRUD | `repositorio.py` | `buscar_cursos(categoria=None, preco_max=None, tag=None)` com filtros opcionais e projeção `{"modulos": 0}`. `adicionar_modulo(curso_id, modulo)` com `$push`. `atualizar_progresso(matricula_id, progresso)` com `$set`, que marca `concluida: true` ao chegar a 100. `remover_aluno(aluno_id)` com `delete_many` nas matrículas do aluno e devolução das vagas. |
| 6. Demonstração | `main.py` | Menu com busca, matrícula, progresso, avaliação e os três relatórios, além de opções extras. |

### Regras de negócio

* **E-mail único:** índice único `uk_email` em `alunos.email`.
* **Sem matrícula dupla:** índice único composto `uk_aluno_curso` em
  `matriculas (aluno_id, curso_id)`. `matricular()` também confere antes e
  trata `DuplicateKeyError`.
* **Curso sem vagas não aceita matrícula:** `vagas` guarda as vagas
  restantes. A reserva é atômica:
  `find_one_and_update({"_id": curso_id, "vagas": {"$gt": 0}}, {"$inc": {"vagas": -1}})`.
  Se nenhum documento casar, o curso está lotado. Isso evita a condição de
  corrida de "ler vagas e depois decrementar". O seed deixa um curso com
  `vagas: 0` ("Growth Hacking") para testar essa regra.
* **Progresso de 0 a 100 e nota de 1 a 5:** validados no código e no
  `$jsonSchema`. A nota só é aceita em matrícula concluída. Se o progresso
  voltar a ficar abaixo de 100, `concluida` volta para `false` e a nota é
  removida.

### Os três relatórios (painel da coordenação), em `relatorios.py`

1. **Cursos mais bem avaliados:** `$match` (matrículas com nota) → `$group`
   por curso (média e quantidade) → `$lookup` em `cursos` → `$sort` → `$limit`.
2. **Resumo por categoria:** `$lookup` de cursos para matrículas →
   `$group` por categoria com nº de cursos, preço médio, total de matrículas e
   receita (preço × matrículas).
3. **Desempenho dos cursos:** `$group` das matrículas por curso com
   matriculados, concluintes, taxa de conclusão (%), progresso médio e vagas
   restantes.

## Justificativas de modelagem (embutir × referenciar)

Exemplo de documento da coleção `cursos`:

```json
{
  "_id": ObjectId("..."),
  "slug": "python-para-analise-de-dados",
  "titulo": "Python para Análise de Dados",
  "categoria": "Dados",
  "carga_horaria": 40,
  "preco": 249.90,
  "vagas": 30,
  "tags": ["python", "pandas", "iniciante"],
  "instrutor": { "nome": "Ana Lima", "email": "ana@aprendamais.com" },
  "modulos": [
    { "ordem": 1, "titulo": "Fundamentos", "aulas": ["Variáveis", "Listas"] },
    { "ordem": 2, "titulo": "Pandas", "aulas": ["Series", "DataFrame"] }
  ],
  "certificado": true
}
```

`alunos`: `{ _id, nome, email (único), data_cadastro }`

`matriculas`: `{ _id, aluno_id → alunos._id, curso_id → cursos._id, data,
progresso (0–100), concluida, data_conclusao?, nota? (1–5) }`

### Módulos embutidos no curso
* **Padrão de leitura:** módulos e aulas só são lidos junto com o curso, na
  página do curso. Embutidos, a página inteira sai de **um único `find_one`**,
  no lugar dos 7 *joins* do modelo relacional antigo.
* **Relação de composição (1:N limitada):** um módulo não existe fora do seu
  curso e nunca é consultado sozinho. A ordem fica no próprio array.
* **Limite de 16 MB:** um curso tem de 3 a algumas dezenas de módulos, cada um
  com títulos de aulas (texto curto). Isso dá poucos KB, longe do limite.
  Vídeos e PDFs ficam fora do documento (só a referência/URL entraria).
* **Esquema flexível:** cursos com e sem certificado, pré-requisitos ou
  materiais extras convivem na mesma coleção sem migração de esquema.
* Quando o módulo não interessa (a listagem do site), a projeção
  `{"modulos": 0}` evita trafegar esses dados.

### Instrutor embutido no curso
* Sempre exibido junto com o curso e com poucos campos (nome e e-mail).
* Duplicar esses dados em cada curso é uma **desnormalização aceitável**: são
  dados pequenos que raramente mudam. Se o instrutor trocar o e-mail, um
  `update_many({"instrutor.email": antigo}, {"$set": ...})` corrige todos os
  cursos. O custo dessa escrita rara compensa a leitura sem *join*, que é
  frequente.

### Matrículas em coleção própria, com referências
* **Crescimento ilimitado:** um curso popular pode ter milhares ou milhões de
  matrículas ao longo dos anos. Embutidas, o array cresceria sem limite até
  estourar os **16 MB** e deixaria cada leitura da página do curso mais pesada.
* **Relação N:N:** a matrícula liga um aluno a um curso. Embutida no curso,
  "os cursos de um aluno" exigiria varrer todos os cursos. Embutida no aluno,
  "os alunos de um curso" teria o mesmo problema. Em coleção própria, as duas
  perguntas usam índices (`aluno_id`, `curso_id`).
* **Escrita frequente e independente:** progresso e nota mudam o tempo todo.
  Atualizar um documento pequeno de matrícula é barato e não gera disputa de
  escrita no documento do curso, que é lido pelo site inteiro.
* **Regras de integridade:** o índice único `(aluno_id, curso_id)` garante que
  ninguém se matricule duas vezes, o que um array embutido não permite fazer
  de forma simples.
* **Relatórios:** as agregações da coordenação (`$group` por curso ou
  categoria) operam direto sobre a coleção de matrículas e usam `$lookup` só
  para pegar título e categoria.

### Alunos em coleção própria
* O aluno existe independentemente dos cursos, tem e-mail único (índice único)
  e é referenciado por várias matrículas. Embuti-lo em cada matrícula
  duplicaria dados pessoais que mudam (nome, e-mail).

## Pergunta: em que situação embutir as matrículas dentro do documento do curso seria um erro de modelagem?

Seria um erro sempre que o número de matrículas por curso **não for pequeno e
limitado**, que é justamente o caso da Aprenda+:

1. **Array ilimitado e o limite de 16 MB.** Cada matrícula adiciona um
   subdocumento (aluno, data, progresso, nota). Um curso popular, com dezenas
   de milhares de alunos acumulados ao longo das turmas, faz o documento
   crescer sem parar até chegar ao limite de 16 MB do BSON, e a partir daí
   nenhuma matrícula nova pode ser gravada. Bem antes disso, o documento já
   fica lento de ler, transmitir e atualizar (*anti-pattern* "unbounded
   arrays").
2. **Padrão de leitura incompatível.** A página do curso, a consulta mais
   frequente do site, passaria a carregar milhares de matrículas que ela não
   exibe.
3. **Consultas pelo lado do aluno.** "Em quais cursos estou matriculado?"
   exigiria varrer todos os cursos e desmontar arrays (`$unwind`), em vez de
   uma busca indexada por `aluno_id`. Como a relação é N:N, embutir de um
   lado prejudica sempre o outro.
4. **Escritas concorrentes.** Toda atualização de progresso de qualquer aluno
   reescreveria o mesmo documento do curso, que vira um ponto de contenção.
5. **Integridade.** Garantir "um aluno não pode se matricular duas vezes no
   mesmo curso" dentro de um array exige lógica extra (`$addToSet` não
   resolve quando o subdocumento tem outros campos). Com coleção própria, um
   índice único composto resolve.
6. **Remoção do aluno.** Remover um aluno exigiria `$pull` em todos os cursos.
   Em coleção própria, basta um `delete_many({"aluno_id": ...})`.

Embutir só faria sentido num cenário **limitado e lido junto**, por exemplo um
curso fechado de no máximo 20 alunos cuja página sempre mostre a lista de
participantes. Mesmo assim, a coleção separada continua sendo a escolha mais
segura para o crescimento da plataforma.

## Referências

* MONGODB INC. *MongoDB PyMongo Documentation*. Disponível em:
  https://www.mongodb.com/docs/languages/python/pymongo-driver/current/.
  Acesso em: 21 nov. 2026.
* SADALAGE, Pramod J.; FOWLER, Martin. *NoSQL Essencial: um guia conciso para o
  mundo emergente da persistência poliglota*. São Paulo: Novatec, 2013.
