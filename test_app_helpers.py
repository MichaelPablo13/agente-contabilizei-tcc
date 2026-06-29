import unittest

from app import _compactar_resultado_para_prompt


class AppHelpersTests(unittest.TestCase):
    def test_compactar_resultado_limita_tamanho_e_preserva_total(self):
        dados = [(i, f"empresa_{i}") for i in range(1000)]
        texto = _compactar_resultado_para_prompt(
            dados_brutos=dados,
            colunas=["id", "nome"],
            limite_amostra=20,
            limite_chars=500,
        )

        self.assertIn("Total de linhas retornadas: 1000", texto)
        self.assertIn("Amostra (max 20 linhas)", texto)
        self.assertLessEqual(len(texto), 560)


if __name__ == "__main__":
    unittest.main()
