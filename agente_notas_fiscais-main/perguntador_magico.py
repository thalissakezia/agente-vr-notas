import os
import pandas as pd

# Tenta importar VRCalculator da varinha_magica (se disponível). Caso contrário, usaremos CSVs em ./data
try:
    from varinha_magica import VRCalculator  # optional external module from challenge
except Exception:
    VRCalculator = None


class PerguntadorMagico:
    def __init__(self):
        self.calculator = None

    def _find_column(self, df: pd.DataFrame, candidates):
        """Encontra a primeira coluna do dataframe que case com qualquer candidato (case-insensitive)."""
        cols = {c.upper(): c for c in df.columns}
        for cand in candidates:
            if cand.upper() in cols:
                return cols[cand.upper()]
        # tentativa por substring
        for cand in candidates:
            for c_up, c_orig in cols.items():
                if cand.upper() in c_up:
                    return c_orig
        return None

    def _load_data_from_folder(self, path="./data") -> pd.DataFrame:
        """Carrega todos os CSVs em ./data e tenta formar um DataFrame consolidado."""
        if not os.path.isdir(path):
            raise FileNotFoundError(f"Pasta de dados não encontrada: {path}")

        csvs = [f for f in os.listdir(path) if f.lower().endswith(".csv")]
        if not csvs:
            raise FileNotFoundError(f"Nenhum arquivo CSV encontrado em {path}")

        dfs = []
        for f in csvs:
            fp = os.path.join(path, f)
            try:
                df = pd.read_csv(fp)
                df["_source_file"] = f
                dfs.append(df)
            except Exception as e:
                print(f"⚠️  Falha ao ler {f}: {e}")

        if not dfs:
            raise ValueError("Não foi possível ler nenhum CSV em ./data")

        # Se houver apenas 1 arquivo, retorna ele; senão concatena (fallback seguro)
        if len(dfs) == 1:
            return dfs[0]

        # Tenta encontrar chave comum para merge (MATRICULA, chave, id)
        possible_keys = ["MATRICULA", "CHAVE", "ID", "CPF"]
        for k in possible_keys:
            if all(k in [c.upper() for c in d.columns] for d in dfs):
                # padronizar nomes e merge sequencial
                merged = dfs[0]
                for d in dfs[1:]:
                    merged = pd.merge(
                        merged,
                        d,
                        left_on=[c for c in merged.columns if c.upper() == k][0],
                        right_on=[c for c in d.columns if c.upper() == k][0],
                        how="outer",
                    )
                return merged

        # fallback: concat (pode duplicar colunas, mas mantém dados acessíveis)
        concat_df = pd.concat(dfs, ignore_index=True, sort=False)
        return concat_df

    def fazer_pergunta_simples(self, pergunta, dados: pd.DataFrame):
        """Responde perguntas simples sobre os dados"""
        # Normaliza colunas esperadas
        col_situacao = self._find_column(
            dados, ["SITUACAO", "SITUAÇÃO", "STATUS", "SIT"]
        )
        col_vr_total = self._find_column(
            dados, ["VR_TOTAL", "VR_VALOR_TOTAL", "VALOR_TOTAL", "VR_TOTAL_R$"]
        )
        col_vr_empresa = self._find_column(
            dados, ["VR_EMPRESA", "VR_VALOR_EMPRESA", "VR_EMPRESA_R$"]
        )

        q = pergunta.lower()
        try:
            if (
                "quantos ativos" in q
                or "quantos colaboradores ativos" in q
                or "ativos" == q.strip()
            ):
                if not col_situacao:
                    return "Coluna de situação não encontrada nos dados."
                ativos = dados[dados[col_situacao].astype(str).str.upper() == "ATIVO"]
                return f"Existem {len(ativos)} colaboradores ativos"

            elif "quantos desligados" in q or "desligados" == q.strip():
                if not col_situacao:
                    return "Coluna de situação não encontrada nos dados."
                desligados = dados[
                    dados[col_situacao].astype(str).str.upper() == "DESLIGADO"
                ]
                return f"Existem {len(desligados)} colaboradores desligados"

            elif "valor total" in q:
                if not col_vr_total:
                    return "Coluna de VR total não encontrada nos dados."
                total_vr = pd.to_numeric(dados[col_vr_total], errors="coerce").sum()
                return f"Valor total de VR: R$ {total_vr:.2f}"

            elif "valor empresa" in q or "empresa" in q:
                if not col_vr_empresa:
                    return "Coluna de VR para empresa não encontrada nos dados."
                total_empresa = pd.to_numeric(
                    dados[col_vr_empresa], errors="coerce"
                ).sum()
                return f"Valor total para empresa: R$ {total_empresa:.2f}"

            else:
                return "Não entendi sua pergunta. Tente perguntar sobre: 'quantos ativos', 'quantos desligados', 'valor total', ou 'valor empresa'"
        except Exception as e:
            return f"Erro ao processar pergunta: {e}"

    def iniciar_conversa(self):
        """Inicia uma conversinha com nosso ajudante"""
        print(
            """
🧙‍♂️ OLÁ! SOU SEU AJUDANTE MÁGICO DE VR!

Posso responder perguntas como:
- "Quantos colaboradores ativos temos?"
- "Qual o valor total de VR?"
- "Quantos desligados após o dia 15?"
- "Qual o valor que a empresa vai pagar?"

Digite 'sair' para terminar nossa conversa
"""
        )

        # Primeiro processa os dados
        print("📊 Processando dados...")
        dados = None
        try:
            if VRCalculator:
                # tenta invocar métodos com nomes possíveis
                calculator = VRCalculator("./data", "05.2025")
                if hasattr(calculator, "processar"):
                    dados = calculator.processar()
                elif hasattr(calculator, "process"):
                    dados = calculator.process()
                else:
                    # some implementations might expose a method to get a dataframe
                    dados = getattr(calculator, "df", None)

            if dados is None:
                # fallback: carrega CSVs da pasta ./data
                dados = self._load_data_from_folder("./data")

            # Garantir que é DataFrame
            if not isinstance(dados, pd.DataFrame):
                # Tenta converter caso seja dict ou objeto com atributos
                try:
                    dados = pd.DataFrame(dados)
                except Exception:
                    raise ValueError(
                        "Dados carregados não estão em formato tabular (DataFrame)"
                    )

            print("✅ Dados processados com sucesso!")
        except Exception as e:
            print(f"❌ Erro ao processar dados: {e}")
            return

        # Agora pode fazer perguntas
        while True:
            pergunta = input("\n❓ Sua pergunta: ").strip()

            if pergunta.lower() in ["sair", "exit", "quit"]:
                print("👋 Até logo! Volte sempre!")
                break

            if not pergunta:
                continue

            resposta = self.fazer_pergunta_simples(pergunta, dados)
            print(f"💡 {resposta}")


def criar_ajudante() -> PerguntadorMagico:
    """Factory simples para obter uma instância do PerguntadorMagico sem iniciar o loop interativo."""
    return PerguntadorMagico()


if __name__ == "__main__":
    ajudante = criar_ajudante()
    ajudante.iniciar_conversa()
