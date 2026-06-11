import os
import duckdb
import zipfile
import shutil

def inicializar_projeto():
    print("--- Inicializando Banco de Dados da Receita no Windows ---")
    
    # Configuração de caminhos usando o diretório atual do script
    caminho_atual = os.path.dirname(os.path.abspath(__file__))
    caminho_banco = os.path.join(caminho_atual, 'receita_federal.db')
    caminho_zip = os.path.join(caminho_atual, 'Empresas0.zip')
    pasta_temp = os.path.join(caminho_atual, 'temp_extracao')

    # Validação inicial do arquivo ZIP
    if not os.path.exists(caminho_zip):
        print(f"Erro: O arquivo '{caminho_zip}' não foi encontrado na pasta do projeto.")
        return

    print(f"Criando/Conectando ao arquivo de banco: {caminho_banco}")
    con = duckdb.connect(caminho_banco)
   
    caminho_csv_extraido = None

    try:        
        # Step 1: Extração controlada do ZIP via Python
        print(f"Extraindo conteúdo de {caminho_zip} para pasta temporária...")
        os.makedirs(pasta_temp, exist_ok=True)
        
        with zipfile.ZipFile(caminho_zip, 'r') as zip_ref:
            # Pega o nome do primeiro arquivo de dados dentro do ZIP
            lista_arquivos = zip_ref.namelist()
            if not lista_arquivos:
                raise Exception("O arquivo ZIP está vazio.")
            
            nome_arquivo_interno = lista_arquivos[0]
            zip_ref.extract(nome_arquivo_interno, pasta_temp)
            caminho_csv_extraido = os.path.join(pasta_temp, nome_arquivo_interno)

        print(f"Arquivo extraído com sucesso: {nome_arquivo_interno}")
        print("Carregando dados brutas no DuckDB...")

        # Step 2: Carga do arquivo descompactado
        caminho_db_formatado = caminho_csv_extraido.replace('\\', '/')
        con.execute(f"""
            CREATE OR REPLACE TABLE empresas_raw AS
            SELECT *
            FROM read_csv_auto(
                '{caminho_db_formatado}',
                delim=';',
                header=False,
                encoding='latin-1',
                ignore_errors=True,
                sample_size=200000
            )
        """)
        print("Carga inicial (empresas_raw) concluída com sucesso!")

        # Step 3: Modelagem da tabela final estruturada com Tipagem Correta e Ordenação Física
        print("Estruturando e ordenando a tabela final 'empresas'...")
        con.execute("""
            CREATE OR REPLACE TABLE empresas AS
            SELECT
                DATE_TRUNC('month', CURRENT_DATE()) AS reference_date,
                column0 AS cnpj_basico,
                column1 AS razao_social,
                TRY_CAST(column2 AS INTEGER) AS natureza_juridica,
                TRY_CAST(column3 AS INTEGER) AS qualificacao_responsavel,
                TRY_CAST(REPLACE(column4, ',', '.') AS DOUBLE) AS capital_social,
                TRY_CAST(column5 AS INTEGER) AS porte_empresa,
                column6 AS ente_federativo,
                CURRENT_DATE() AS upload_date
            FROM empresas_raw
            ORDER BY reference_date, cnpj_basico;
        """)
        print("Tabela final 'empresas' estruturada com sucesso!")
        
        # Step 4: Criação de Tabelas Agregadas (Datamarts) para os Gráficos do Streamlit
        print("Gerando tabelas agregadas para dashboards...")
        con.execute("""
            CREATE OR REPLACE TABLE resumo_porte_empresa AS 
            SELECT 
                reference_date,
                porte_empresa, 
                COUNT(*) AS total_empresas,
                SUM(capital_social) AS capital_total
            FROM empresas 
            GROUP BY reference_date, porte_empresa;
        """)

        # Step 5: Limpeza de tabelas temporárias internas do Banco de Dados
        print("Eliminando resíduos da tabela bruta (empresas_raw)...")
        con.execute("DROP TABLE IF EXISTS empresas_raw;")
        
        # Step 6: Otimização de espaço em disco (Compactação)
        print("Executando VACUUM para reduzir o tamanho do arquivo .db...")
        con.execute("VACUUM;")
        print("Otimizações de engenharia concluídas com sucesso!")
        # =====================================================================

        # --- Validação dos Dados ---
        print("\n--- Executando validação pós-carga ---")
        total_registros = con.execute("SELECT COUNT(*) FROM empresas").fetchone()[0]
        print(f"Total de registros importados: {total_registros:,}")
        
        if total_registros > 0:
            print("\nPrévia dos primeiros 5 registros:")
            df_preview = con.execute("SELECT * FROM empresas LIMIT 5").fetchdf()
            print(df_preview.to_string(index=False))
        else:
            print("Aviso: Nenhuma linha foi importada.")
            
    except Exception as e:
        print(f"Erro crítico durante a execução do pipeline: {e}")
        
    finally:
        # Garante o fechamento da conexão do banco para evitar o erro de arquivo bloqueado
        con.close()
        print("Conexão com o DuckDB encerrada de forma segura.")
        
        # Limpeza do arquivo extraído para não ocupar espaço duplicado no seu HD
        if os.path.exists(pasta_temp):
            print("Limpando arquivos temporários de extração...")
            shutil.rmtree(pasta_temp)
            print("Limpeza concluída.")

if __name__ == "__main__":
    inicializar_projeto()