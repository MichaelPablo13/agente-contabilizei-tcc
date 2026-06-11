# 📊 Analisador Inteligente - Base Receita Federal 🤖

Este projeto foi desenvolvido como parte de um Trabalho de Conclusão de Curso (TCC) em Engenharia de Dados. A aplicação utiliza Inteligência Artificial e conceitos de agentes LLM para permitir a extração e análise de dados de CNPJs da Receita Federal utilizando **Linguagem Natural (Português Puro)**.

O sistema recebe a pergunta do usuário em texto, traduz de forma autônoma para uma query SQL analítica otimizada para o banco DuckDB, executa a consulta localmente e formata uma resposta final mastigada e contextualizada.

---

## 🛠️ Arquitetura e Tecnologias

* **Interface Web:** [Streamlit](https://streamlit.io/) (com controle básico de acesso).
* **Banco de Dados:** [DuckDB](https://duckdb.org/) (Engine OLAP embutida para análises de dados locais de alta performance).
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
pip install duckdb streamlit requests
```

### 4. Criar a Base de Dados Local de Testes
Para evitar o envio de arquivos pesados ao GitHub, o banco de dados não sobe com o código. Você precisa baixar a pasta Empresas0 do [link](https://arquivos.receitafederal.gov.br/index.php/s/YggdBLfdninEJX9?dir=/2026-03) e adicionar na raiz do seu projeto. Depois disso, é preciso gerar o arquivo receita_federal.db populado com dados cadastrais localmente:
```bash
python criar_banco.py
```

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
