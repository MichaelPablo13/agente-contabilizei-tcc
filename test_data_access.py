import unittest
from unittest import mock

import data_access


class FakeConnection:
    def __init__(self):
        self.executed = []
        self.description = [("total",)]

    def execute(self, sql):
        self.executed.append(sql)
        return self

    def fetchall(self):
        return [(1,)]

    def close(self):
        return None


class DataAccessTests(unittest.TestCase):
    def test_build_schema_prompt_mentions_dataset_month(self):
        prompt = data_access.build_schema_prompt({"cnaes": ["codigo", "descricao", "dataset_month", "data_version"]}, ["2026-03"])
        self.assertIn("dataset_month", prompt)
        self.assertIn("2026-03", prompt)
        self.assertIn("COUNT(DISTINCT cnpj_basico)", prompt)

    def test_duckdb_reads_all_months_with_wildcard(self):
        fake = FakeConnection()
        with mock.patch("data_access.duckdb.connect", return_value=fake):
            rows, cols = data_access._execute_duckdb_minio("SELECT COUNT(*) AS total FROM cnpj_gold.cnaes")

        self.assertEqual(rows, [(1,)])
        self.assertEqual(cols, ["total"])
        joined = "\n".join(fake.executed)
        self.assertIn("s3://cnpj-gold/*/cnaes/*.parquet", joined)

    def test_discover_available_tables_uses_postgres(self):
        mocked_rows = [("cnaes",), ("municipios",)]
        with mock.patch("data_access._execute_postgres", return_value=(mocked_rows, ["table_name"])) as mock_pg, mock.patch(
            "data_access._count_table_rows",
            side_effect=lambda t: {"cnaes": 0, "municipios": 5}.get(t, 0),
        ):
            tables = data_access.discover_available_tables()

        self.assertNotIn("cnaes", tables)
        self.assertIn("municipios", tables)
        self.assertNotIn("paises", tables)
        mock_pg.assert_called_once()

    def test_discover_available_months_unions_all_populated_tables(self):
        with mock.patch("data_access.discover_available_tables", return_value={"municipios": ["codigo", "descricao"], "cnaes": ["codigo", "descricao"]}), mock.patch(
            "data_access.execute_query_with_fallback",
            return_value=([("2026-03",), ("2026-02",)], ["dataset_month"], "postgres"),
        ) as exec_mock:
            months = data_access.discover_available_months()

        self.assertEqual(months, ["2026-03", "2026-02"])
        sql_sent = exec_mock.call_args.args[0]
        self.assertIn("FROM cnpj_gold.municipios", sql_sent)
        self.assertIn("FROM cnpj_gold.cnaes", sql_sent)

    def test_execute_query_uses_postgres_first(self):
        with mock.patch("data_access._execute_postgres", return_value=([("ok",)], ["status"])) as mock_pg, mock.patch(
            "data_access._execute_duckdb_minio"
        ) as mock_minio:
            rows, cols, backend = data_access.execute_query_with_fallback("SELECT 'ok' AS status")

        self.assertEqual(rows, [("ok",)])
        self.assertEqual(cols, ["status"])
        self.assertEqual(backend, "postgres")
        mock_pg.assert_called_once()
        mock_minio.assert_not_called()

    def test_catalog_contains_clean_gold_tables(self):
        self.assertIn("empresas", data_access.GOLD_DATASETS)
        self.assertIn("estabelecimentos", data_access.GOLD_DATASETS)
        self.assertIn("socios", data_access.GOLD_DATASETS)
        self.assertNotIn("empresas_por_natureza_porte", data_access.GOLD_DATASETS)
        self.assertNotIn("estabelecimentos_por_uf", data_access.GOLD_DATASETS)
        self.assertNotIn("socios_por_qualificacao_faixa", data_access.GOLD_DATASETS)


if __name__ == "__main__":
    unittest.main()