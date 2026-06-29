import streamlit as strl
import requests

from data_access import (
    build_schema_prompt,
    discover_available_months,
    discover_available_tables,
    execute_query_with_fallback,
)


def _compactar_resultado_para_prompt(
    dados_brutos,
    colunas,
    limite_amostra: int = 40,
    limite_chars: int = 6000,
) -> str:
    total_linhas = len(dados_brutos)
    amostra = dados_brutos[:limite_amostra]
    payload = (
        f"Total de linhas retornadas: {total_linhas}\n"
        f"Colunas: {colunas}\n"
        f"Amostra (max {limite_amostra} linhas): {amostra}"
    )
    if len(payload) > limite_chars:
        payload = payload[:limite_chars] + "\n[resultado truncado para caber no limite da API]"
    return payload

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
    strl.write("Pergunte qualquer coisa sobre a camada Gold do CNPJ DataLake usando linguagem natural.")

    api_key = strl.sidebar.text_input("Insira sua Groq API Key (gsk_...)", type="password")
    limite_preview = strl.sidebar.slider("Linhas na prévia", min_value=10, max_value=500, value=100, step=10)
    meses_disponiveis = discover_available_months()
    if meses_disponiveis:
        strl.sidebar.caption(f"Meses disponiveis: {', '.join(meses_disponiveis[:12])}")
    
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
                            response = requests.post(url, headers=headers, json=payload, timeout=60)
                            if response.status_code == 200:
                                return response.json()['choices'][0]['message']['content']
                            else:
                                raise Exception(f"Erro na API do Groq ({response.status_code}): {response.text}")

                        # 1. Descobre quais tabelas existem no Postgres e possuem dados.
                        tabelas_disponiveis = discover_available_tables()
                        if not tabelas_disponiveis:
                            strl.error("Nenhuma tabela com dados encontrada no Postgres (cnpj_gold). Verifique se a pipeline Gold foi executada.")
                            strl.stop()
                        schema_banco = build_schema_prompt(tabelas_disponiveis, meses_disponiveis)
                        
                        prompt_ia = f"""
                        Você é um Analista de Dados Sênior experiente em DuckDB.
                        O usuário fez a seguinte pergunta: "{pergunta_usuario}".
                        
                        Baseado neste Schema de banco de dados:
                        {schema_banco}
                        
                        REGRAS IMPORTANTES:
                        1. Responda APENAS E EXCLUSIVAMENTE com a query SQL correspondente.
                        2. Não use markdown (sem bloco ```sql). Escreva apenas SQL puro.
                        3. Use somente SELECT ou WITH (nenhum comando de escrita).
                        4. Para métricas de contagem/soma, converta colunas textuais com CAST quando necessário.
                        5. Use dataset_month quando a pergunta mencionar mes ou ano.
                        6. Sempre use o schema cnpj_gold nas tabelas (ex: cnpj_gold.cnaes).
                        7. Não use nenhuma tabela fora da camada Gold listada no schema.
                        """
                        
                        # Executa a chamada para gerar o SQL
                        response_sql = chamar_groq(prompt_ia, api_key).strip()
                        
                        # Limpezas adicionais caso o modelo use blocos de código markdown
                        response_sql = response_sql.replace("```sql", "").replace("```", "").strip()
                        
                        strl.subheader("🛠️ Query SQL Gerada pelo Agente:")
                        strl.code(response_sql, language="sql")
                        
                        # 2. Executa no Postgres e, em caso de falha, usa fallback DuckDB+MinIO.
                        dados_brutos, colunas, backend_usado = execute_query_with_fallback(
                            sql=response_sql,
                        )

                        strl.caption(f"Fonte de dados utilizada: {backend_usado}")

                        total_linhas = len(dados_brutos)
                        strl.caption(f"Total de linhas retornadas: {total_linhas}")

                        if total_linhas:
                            preview_rows = dados_brutos[:limite_preview]
                            preview_records = [
                                {
                                    col: row[idx] if idx < len(row) else None
                                    for idx, col in enumerate(colunas)
                                }
                                for row in preview_rows
                            ]
                            strl.subheader("📋 Prévia dos dados")
                            strl.dataframe(preview_records, use_container_width=True)
                            if total_linhas > limite_preview:
                                strl.caption(
                                    f"Mostrando {limite_preview} de {total_linhas} linhas. "
                                    "Use filtros na pergunta para reduzir o resultado."
                                )
                        
                        # 3. Entrega os resultados para a IA criar a resposta amigável
                        dados_resumidos = _compactar_resultado_para_prompt(
                            dados_brutos=dados_brutos,
                            colunas=colunas,
                            limite_amostra=min(limite_preview, 100),
                        )

                        prompt_final = f"""
                        O usuário perguntou: "{pergunta_usuario}"
                        A query executada foi: "{response_sql}"
                        Os dados retornados do banco de dados (resumo) foram:
                        {dados_resumidos}

                        Se o resultado tiver muitas linhas, descreva tendencias e exemplos sem listar tudo.
                        
                        Formate uma resposta final clara, direta e amigável em português para o usuário com base nesses dados.
                        """
                        
                        resposta_final = chamar_groq(prompt_final, api_key)
                        
                        strl.subheader("🤖 Resposta da IA:")
                        strl.write(resposta_final)
                        
                    except Exception as e:
                        strl.error(f"Ocorreu um erro no pipeline de dados: {e}")
            else:
                strl.warning("Por favor, digite uma pergunta.")