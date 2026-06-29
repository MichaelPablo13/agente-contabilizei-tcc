from __future__ import annotations

import os
import re

import duckdb


GOLD_DATASETS: dict[str, list[str]] = {
    "empresas": [
        "cnpj_basico",
        "razao_social",
        "natureza_juridica",
        "qualificacao_responsavel",
        "capital_social",
        "porte_empresa",
        "ente_federativo_responsavel",
        "dataset_month",
        "data_version",
    ],
    "estabelecimentos": [
        "cnpj_basico",
        "cnpj_ordem",
        "cnpj_dv",
        "identificador_matriz_filial",
        "nome_fantasia",
        "situacao_cadastral",
        "data_situacao_cadastral",
        "motivo_situacao_cadastral",
        "nome_cidade_exterior",
        "pais",
        "data_inicio_atividade",
        "cnae_fiscal_principal",
        "cnae_fiscal_secundaria",
        "tipo_logradouro",
        "logradouro",
        "numero",
        "complemento",
        "bairro",
        "cep",
        "uf",
        "municipio",
        "ddd1",
        "telefone1",
        "ddd2",
        "telefone2",
        "ddd_fax",
        "fax",
        "correio_eletronico",
        "situacao_especial",
        "data_situacao_especial",
        "extra_col_1",
        "extra_col_2",
        "dataset_month",
        "data_version",
    ],
    "socios": [
        "cnpj_basico",
        "identificador_socio",
        "nome_socio",
        "cnpj_cpf_socio",
        "qualificacao_socio",
        "data_entrada_sociedade",
        "pais",
        "representante_legal",
        "nome_representante",
        "qualificacao_representante_legal",
        "faixa_etaria",
        "dataset_month",
        "data_version",
    ],
    "cnaes": ["codigo", "descricao", "dataset_month", "data_version"],
    "motivos": ["codigo", "descricao", "dataset_month", "data_version"],
    "municipios": ["codigo", "descricao", "dataset_month", "data_version"],
    "naturezas": ["codigo", "descricao", "dataset_month", "data_version"],
    "paises": ["codigo", "descricao", "dataset_month", "data_version"],
    "qualificacoes": ["codigo", "descricao", "dataset_month", "data_version"],
}


def discover_available_tables() -> dict[str, list[str]]:
    """Return Gold tables that exist and currently have data in Postgres."""
    try:
        rows, _cols = _execute_postgres(
            """
            SELECT table_name
            FROM information_schema.tables
            WHERE table_schema = 'cnpj_gold'
              AND table_type = 'BASE TABLE'
            """
        )
    except Exception:
        return {}

    existing = {str(row[0]) for row in rows if row and row[0]}
    populated = {
        table: cols
        for table, cols in GOLD_DATASETS.items()
        if table in existing and _count_table_rows(table) > 0
    }

    if populated:
        return populated

    # Fallback: if everything is empty, still expose physical tables.
    return {
        table: cols
        for table, cols in GOLD_DATASETS.items()
        if table in existing
    }


def discover_available_months(limit: int = 24) -> list[str]:
    tables = discover_available_tables()
    if not tables:
        return []

    union_parts: list[str] = []
    for table in tables:
        union_parts.append(
            f"SELECT DISTINCT dataset_month FROM cnpj_gold.{table} "
            "WHERE dataset_month IS NOT NULL AND dataset_month <> ''"
        )

    sql = "\nUNION\n".join(union_parts) + "\nORDER BY dataset_month DESC"
    try:
        rows, _cols, backend = execute_query_with_fallback(sql)
        if backend:
            return [str(row[0]) for row in rows[:limit] if row and row[0]]
    except Exception:
        return []
    return []


def build_schema_prompt(available_tables: dict[str, list[str]] | None = None, available_months: list[str] | None = None) -> str:
    tables = available_tables if available_tables is not None else GOLD_DATASETS
    lines = [
        "Você deve consultar APENAS as tabelas abaixo (camada Gold do DataLake):",
        "Schema SQL oficial: cnpj_gold",
        "Fonte principal: PostgreSQL (schema cnpj_gold).",
        "Nao use outros schemas.",
        "Use dataset_month para filtrar mes/ano quando a pergunta mencionar periodo.",
        "",
    ]
    if available_months:
        lines.append("Meses atualmente encontrados no DataLake:")
        lines.append(", ".join(available_months))
        lines.append("")
    for table, cols in tables.items():
        lines.append(f"Tabela: {table}")
        lines.append("Colunas:")
        for col in cols:
            lines.append(f"- {col}")
        lines.append("")

    lines.extend(
        [
            "Para perguntas mensais, filtre por dataset_month = 'YYYY-MM'.",
            "Para perguntas anuais, use dataset_month LIKE 'YYYY-%' ou LEFT(dataset_month, 4) = 'YYYY'.",
            "Para perguntas de total de CNPJs, prefira COUNT(DISTINCT cnpj_basico) em tabelas detalhadas (ex: cnpj_gold.estabelecimentos).",
            "Evite usar tabelas sem linhas quando existirem alternativas com dados.",
            "Todos os campos de medida chegam como texto e podem precisar de CAST para numérico.",
            "Exemplo: CAST(capital_social AS NUMERIC)",
        ]
    )

    return "\n".join(lines)


def execute_query_with_fallback(sql: str) -> tuple[list[tuple], list[str], str]:
    _validate_read_only_sql(sql)

    try:
        rows, cols = _execute_postgres(sql)
        return rows, cols, "postgres"
    except Exception as pg_exc:
        try:
            rows, cols = _execute_duckdb_minio(sql)
            return rows, cols, "duckdb+minio_fallback"
        except Exception as minio_exc:
            raise RuntimeError(
                "Falha no acesso via Postgres e no fallback DuckDB+MinIO. "
                f"Postgres: {pg_exc} | MinIO: {minio_exc}"
            ) from minio_exc


def _execute_duckdb_minio(sql: str) -> tuple[list[tuple], list[str]]:
    con = duckdb.connect()
    try:
        con.execute("INSTALL httpfs;")
    except Exception:
        pass

    con.execute("LOAD httpfs;")

    endpoint = os.getenv("MINIO_ENDPOINT", "localhost:9000")
    access_key = os.getenv("MINIO_ACCESS_KEY", "cnpj_app_user")
    secret_key = os.getenv("MINIO_SECRET_KEY", "cnpj_app_change_me")
    bucket_gold = os.getenv("MINIO_BUCKET_GOLD", "cnpj-gold")

    con.execute(f"SET s3_endpoint='{endpoint}';")
    con.execute("SET s3_use_ssl=false;")
    con.execute("SET s3_url_style='path';")
    con.execute(f"SET s3_access_key_id='{access_key}';")
    con.execute(f"SET s3_secret_access_key='{secret_key}';")
    con.execute("CREATE SCHEMA IF NOT EXISTS cnpj_gold;")

    referenced_tables = _extract_referenced_gold_tables(sql)

    for table in referenced_tables:
        parquet_glob = f"s3://{bucket_gold}/*/{table}/*.parquet"
        con.execute(
            f"CREATE OR REPLACE VIEW cnpj_gold.{table} AS "
            f"SELECT * FROM read_parquet('{parquet_glob}', union_by_name=true);"
        )
        con.execute(
            f"CREATE OR REPLACE VIEW {table} AS SELECT * FROM cnpj_gold.{table};"
        )

    result = con.execute(sql)
    rows = result.fetchall()
    cols = [desc[0] for desc in result.description]
    return rows, cols


def _extract_referenced_gold_tables(sql: str) -> list[str]:
    normalized_sql = sql.lower()
    referenced: list[str] = []
    for table in GOLD_DATASETS:
        pattern = rf"\b(?:cnpj_gold\.)?{re.escape(table)}\b"
        if re.search(pattern, normalized_sql):
            referenced.append(table)

    if not referenced:
        raise ValueError(
            "A consulta nao referencia nenhuma tabela Gold permitida. "
            "Use tabelas cnpj_gold.<dataset>."
        )

    return referenced


def _execute_postgres(sql: str) -> tuple[list[tuple], list[str]]:
    try:
        import psycopg2
    except Exception as exc:
        raise RuntimeError(
            "psycopg2 não está instalado. Instale com: pip install psycopg2-binary"
        ) from exc

    conn = psycopg2.connect(
        host=os.getenv("PG_HOST", "localhost"),
        port=os.getenv("PG_PORT", "5432"),
        dbname=os.getenv("PG_DATABASE", "cnpj_datalake"),
        user=os.getenv("PG_USER", "datalake_app"),
        password=os.getenv("PG_PASSWORD", "datalake"),
    )
    try:
        with conn.cursor() as cur:
            cur.execute("SET search_path TO cnpj_gold, public;")
            cur.execute(sql)
            rows = cur.fetchall()
            cols = [desc[0] for desc in cur.description]
            return rows, cols
    finally:
        conn.close()


def _count_table_rows(table_name: str) -> int:
    if not re.fullmatch(r"[a-z_][a-z0-9_]*", table_name):
        return 0

    sql = f"SELECT COUNT(*) AS total FROM cnpj_gold.{table_name}"
    try:
        rows, _cols = _execute_postgres(sql)
    except Exception:
        return 0
    if not rows:
        return 0
    return int(rows[0][0] or 0)


def _validate_read_only_sql(sql: str) -> None:
    normalized = " ".join(sql.strip().split()).lower()
    if not (normalized.startswith("select") or normalized.startswith("with")):
        raise ValueError("Somente consultas SELECT/WITH são permitidas.")
    forbidden = [" insert ", " update ", " delete ", " drop ", " alter ", " create ", " truncate "]
    wrapped = f" {normalized} "
    if any(token in wrapped for token in forbidden):
        raise ValueError("Query contém comando não permitido para modo leitura.")
