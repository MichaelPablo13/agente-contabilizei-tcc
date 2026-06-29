# 📊 Analisador Inteligente - Base Receita Federal 🤖

Este projeto foi desenvolvido como parte de um Trabalho de Conclusão de Curso (TCC) em Engenharia de Dados. A aplicação utiliza Inteligência Artificial e conceitos de agentes LLM para permitir a extração e análise de dados de CNPJs da Receita Federal utilizando **Linguagem Natural (Português Puro)**.

O sistema recebe a pergunta do usuário em texto, traduz de forma autônoma para uma query SQL analítica otimizada para PostgreSQL, executa a consulta e formata uma resposta final mastigada e contextualizada.

---

## 🛠️ Arquitetura e Tecnologias

* **Interface Web:** [Streamlit](https://streamlit.io/) (com controle básico de acesso).
* **Banco de Dados (principal):** PostgreSQL do CNPJ-DataLake (schema `cnpj_gold`).
* **Fallback de Dados:** [DuckDB](https://duckdb.org/) + MinIO (S3) quando PostgreSQL estiver indisponível.
* **Engine de IA:** API do [Groq](https://groq.com/) rodando o modelo open-source **Llama 3.3 (70b-Versatile)**.

---

## 🚀 Como Instalar e Executar o Projeto Localmente (Do Zero)

Siga o guia passo a passo abaixo para configurar o ambiente e rodar a aplicação na sua máquina Windows.

### 1. Pré-requisitos
Antes de começar, certifique-se de ter instalado:
* **Python 3.10 ou superior**
* **Git** (Caso não possua, baixe em [git-scm.com](https://git-scm.com/))

### 2. Baixar o Projeto (Via Git Bash)
1. Navegue até a pasta do seu computador onde deseja guardar seus projetos.
2. Clique com o **botão direito do mouse** em um espaço em branco e selecione **"Git Bash Here"**.
3. Na janela do terminal que se abrir, copie e cole o comando abaixo para clonar o repositório:
```bash
git clone [https://github.com/germuzesque/agente-contabilizei-tcc.git](https://github.com/germuzesque/agente-contabilizei-tcc.git)
cd agente-contabilizei-tcc
```

### 3. Instalar Bibliotecas necessárias
Abra o seu Prompt de Comando do Windows (CMD) ou utilize o próprio terminal do seu editor de código e instale as dependências executando:
```bash
pip install duckdb streamlit requests psycopg2-binary
```

### 4. Subir o CNPJ-DataLake (produtor de dados)
Este projeto agora consome dados do outro repositório (`CNPJ-DataLake`).
Garanta que o stack do DataLake esteja em execução:

```bash
cd D:\Projetos\CNPJ-DataLake
docker compose -f infra/docker-compose.yml up -d
```

Depois, execute ao menos uma ingestão no Airflow para popular a camada Gold.

### 4.1 Definir o mes antes da ingestao (DataLake)

No projeto `CNPJ-DataLake`, voce pode definir o mes alvo sem depender do JSON da UI:

```bash
set INGESTION_DATA_MONTH=2026-03
docker compose -f infra/docker-compose.yml up -d airflow-webserver airflow-scheduler
```

Ou via Trigger DAG com conf:

```json
{"dataset_month":"2026-03"}
```

O mes efetivo fica registrado em `cnpj_metadata.pipeline_execution.dataset_month`.

### 4.2 Variáveis de ambiente recomendadas (opcional)
Você pode definir no Windows ou no terminal as variáveis abaixo para conexão:

```bash
set MINIO_ENDPOINT=localhost:9000
set MINIO_ACCESS_KEY=cnpj_app_user
set MINIO_SECRET_KEY=cnpj_app_change_me
set MINIO_BUCKET_GOLD=cnpj-gold

set PG_HOST=localhost
set PG_PORT=5432
set PG_DATABASE=cnpj_datalake
set PG_USER=datalake_app
set PG_PASSWORD=datalake

```

Para consultar historico anual na IA, use perguntas com ano (ex.: "mostre o total de estabelecimentos por mes em 2026").
O app usa `dataset_month` para filtrar e agregar os meses do ano informado, consultando o schema `cnpj_gold` no PostgreSQL.

### 5. Obter a Chave de API da IA (Gratuita)
A inteligência do projeto consome a API do Groq de forma gratuita. Siga estes passos para gerar a sua credencial:

* Acesse o painel de desenvolvedor [aqui](console.groq.com).
* Faça login criando uma conta rápida (pode usar o botão do Google).
* No menu esquerdo, clique em API Keys e depois em Create API Key.
* Dê um nome para a chave e copie o código gerado (ele sempre começará com gsk_).


### 6. Executar o Aplicativo
Como o Windows pode não registrar o caminho global do Streamlit nas variáveis de ambiente, utilize a rota nativa do Python para iniciar o servidor local com segurança:
```bash
python -m streamlit run app.py
```
A aplicação compilará os módulos e abrirá automaticamente uma nova aba no seu navegador de internet no endereço http://localhost:8501.

**Credenciais de Acesso**
Ao carregar a tela de login na interface web, utilize as credenciais padrão do sistema:

* Usuário: admin
* Senha: receita123

Após logar, insira a sua chave do Groq (gsk_...) no campo indicado na barra lateral esquerda. No campo central, digite perguntas sobre as empresas usando linguagem natural.

---

## 🔄 Responsabilidades entre os projetos

- **CNPJ-DataLake:** ingestão, transformação e publicação da camada Gold no MinIO/Postgres.
- **agente-contabilizei-tcc:** consumo analítico principal no Postgres (`cnpj_gold`) com fallback DuckDB+MinIO + interface IA.

Essa separação evita duplicação de ETL e mantém o acoplamento baixo entre produtor e consumidor.
