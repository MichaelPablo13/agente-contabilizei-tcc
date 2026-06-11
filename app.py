import streamlit as strl
import requests
import duckdb
import os

# Configuração da página
strl.set_page_config(page_title="Engenharia de Dados - Analisador Receita Federal", page_icon="📊")

# --- SISTEMA DE LOGIN SIMPLES ---
def realizar_login():
    strl.title("🔑 Acesso ao Sistema de Análise")
    usuario = strl.text_input("Usuário")
    senha = strl.text_input("Senha", type="password")
    
    if strl.button("Entrar"):
        if usuario == "admin" and senha == "receita123":
            strl.session_state['autenticado'] = True
            strl.success("Logado com sucesso!")
            strl.rerun()
        else:
            strl.error("Usuário ou senha incorretos.")

if 'autenticado' not in strl.session_state:
    strl.session_state['autenticado'] = False

if not strl.session_state['autenticado']:
    realizar_login()
else:
    # --- INTERFACE PRINCIPAL ---
    strl.title("📊 Analisador Inteligente - Base Receita Federal")
    strl.write("Pergunte qualquer coisa sobre a base de dados de CNPJs usando Linguagem Natural.")

    api_key = strl.sidebar.text_input("Insira sua Groq API Key (gsk_...)", type="password")
    
    if not api_key:
        strl.info("Por favor, adicione sua API Key do Groq na barra lateral para começar. Gere uma de graça em console.groq.com")
    else:
        pergunta_usuario = strl.text_input("Ex: Quantos CNPJ's existem em março?")

        if strl.button("Analisar Dados"):
            if pergunta_usuario:
                with strl.spinner("O Agente de IA está consultando o banco de dados..."):
                    try:
                        # Função para chamar a API do Groq (Padrão de mercado ultra veloz)
                        def chamar_groq(prompt_texto, chave_api):
                            url = "https://api.groq.com/openai/v1/chat/completions"
                            headers = {
                                "Authorization": f"Bearer {chave_api}",
                                "Content-Type": "application/json"
                            }
                            payload = {
                                "model": "llama-3.3-70b-versatile",  # Modelo open-source gratuito e super rápido
                                "messages": [{"role": "user", "content": prompt_texto}],
                                "temperature": 0.1
                            }
                            response = requests.post(url, headers=headers, json=payload)
                            if response.status_code == 200:
                                return response.json()['choices'][0]['message']['content']
                            else:
                                raise Exception(f"Erro na API do Groq ({response.status_code}): {response.text}")

                        # 1. Prompt para gerar a Query SQL com o schema corrigido e instruções de otimização
                        schema_banco = """
                        Tabela: empresas
                        Colunas:
                        - reference_date (DATE)
                        - cnpj_basico (VARCHAR)
                        - razao_social (VARCHAR)
                        - natureza_juridica (INTEGER)
                        - qualificacao_responsavel (INTEGER)
                        - capital_social (DOUBLE)
                        - porte_empresa (INTEGER)
                        - ente_federativo (VARCHAR)
                        - upload_date (DATE)

                        Tabela Agregada (Datamart): resumo_porte_empresa
                        Colunas:
                        - reference_date (DATE)
                        - porte_empresa (INTEGER)
                        - total_empresas (BIGINT)
                        - capital_total (DOUBLE)
                        """
                        
                        prompt_ia = f"""
                        Você é um Analista de Dados Sênior experiente em DuckDB.
                        O usuário fez a seguinte pergunta: "{pergunta_usuario}".
                        
                        Baseado neste Schema de banco de dados:
                        {schema_banco}
                        
                        REGRAS IMPORTANTES:
                        1. Dê preferência absoluta para usar a tabela agregada `resumo_porte_empresa` sempre que a pergunta envolver contagem de empresas (total_empresas), somatórios de capital (capital_total) ou agrupamentos/filtros por `porte_empresa` e `reference_date`. Só use a tabela detalhada `empresas` se a pergunta exigir colunas específicas como `razao_social`, `cnpj_basico`, `natureza_juridica` ou dados não agregados.
                        2. Responda APENAS E EXCLUSIVAMENTE com a query SQL correspondente. 
                        3. Não coloque blocos de código com markdown (sem aspas, sem a palavra 'sql'). Escreva o texto puro da query.
                        
                        Dica DuckDB: Para filtrar o mês de março, use: WHERE MONTH(reference_date) = 3
                        """
                        
                        # Executa a chamada para gerar o SQL
                        response_sql = chamar_groq(prompt_ia, api_key).strip()
                        
                        # Limpezas adicionais caso o modelo use blocos de código markdown
                        response_sql = response_sql.replace("```sql", "").replace("```", "").strip()
                        
                        strl.subheader("🛠️ Query SQL Gerada pelo Agente:")
                        strl.code(response_sql, language="sql")
                        
                        # 2. Executa a query gerada no banco local DuckDB
                        con = duckdb.connect('receita_federal.db', read_only=True)
                        dados_brutos = con.execute(response_sql).fetchall()
                        colunas = [desc[0] for desc in con.description]
                        con.close()
                        
                        # 3. Entrega os resultados para a IA criar a resposta amigável
                        prompt_final = f"""
                        O usuário perguntou: "{pergunta_usuario}"
                        A query executada foi: "{response_sql}"
                        Os dados retornados do banco de dados foram: {dados_brutos} (Colunas: {colunas})
                        
                        Formate uma resposta final clara, direta e amigável em português para o usuário com base nesses dados.
                        """
                        
                        resposta_final = chamar_groq(prompt_final, api_key)
                        
                        strl.subheader("🤖 Resposta da IA:")
                        strl.write(resposta_final)
                        
                    except Exception as e:
                        strl.error(f"Ocorreu um erro no pipeline de dados: {e}")
            else:
                strl.warning("Por favor, digite uma pergunta.")