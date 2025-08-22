import os
import pandas as pd
import numpy as np
import json
import sqlite3
import logging
from datetime import datetime
from typing import Dict, Any

try:
    import holidays
except Exception:
    holidays = None

try:
    # Prefer community namespace (newer LangChain packaging)
    from langchain_community.chat_models import ChatOpenAI
    from langchain_community.embeddings import OpenAIEmbeddings
    from langchain_community.vectorstores import FAISS
    from langchain_community.document_loaders import DataFrameLoader
    from langchain_community.text_splitter import CharacterTextSplitter
    from langchain_community.schema import Document

    # SQL agent/toolkit
    try:
        from langchain_community.agent_toolkits.sql.base import create_sql_agent
        from langchain_community.agent_toolkits.sql.toolkit import SQLDatabaseToolkit
        from langchain_community.utilities import SQLDatabase
    except Exception:
        create_sql_agent = None
        SQLDatabaseToolkit = None
        SQLDatabase = None
except Exception:
    # Fallback to older imports (may warn)
    try:
        from langchain.chat_models import ChatOpenAI
    except Exception:
        ChatOpenAI = None
    try:
        from langchain.embeddings import OpenAIEmbeddings
    except Exception:
        OpenAIEmbeddings = None
    try:
        from langchain.vectorstores import FAISS
    except Exception:
        FAISS = None
    try:
        from langchain.document_loaders import DataFrameLoader
    except Exception:
        DataFrameLoader = None
    try:
        from langchain.text_splitter import CharacterTextSplitter
    except Exception:
        CharacterTextSplitter = None
    try:
        from langchain.schema import Document
    except Exception:
        Document = None
    try:
        from langchain.agents import create_sql_agent
        from langchain.agents.agent_toolkits import SQLDatabaseToolkit
        from langchain.sql_database import SQLDatabase
    except Exception:
        create_sql_agent = None
        SQLDatabaseToolkit = None
        SQLDatabase = None

logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger("VarinhaMagica")


class DesligamentoRuleEngine:
    def __init__(self):
        pass

    def _aplicar_regra_desligamento_15(self, row: pd.Series) -> bool:
        if pd.isna(row.get("DATA_DESLIGAMENTO")):
            return False
        try:
            data_desligamento = pd.to_datetime(
                row["DATA_DESLIGAMENTO"], errors="coerce"
            )
            if pd.isna(data_desligamento):
                return False
            dia = data_desligamento.day
            comunicado_ok = (
                str(row.get("COMUNICADO_DE_DESLIGAMENTO", "")).strip().upper() == "OK"
            )
            if comunicado_ok and dia <= 15:
                return False
            if dia > 15:
                return True
            return False
        except Exception as e:
            logger.warning(f"Erro regra desligamento: {e}")
            return False

    def _validar_comunicado_ok(self, row: pd.Series) -> bool:
        if pd.isna(row.get("DATA_DESLIGAMENTO")):
            return False
        try:
            data_desligamento = pd.to_datetime(
                row["DATA_DESLIGAMENTO"], errors="coerce"
            )
            if pd.isna(data_desligamento):
                return False
            dia = data_desligamento.day
            comunicado_ok = (
                str(row.get("COMUNICADO_DE_DESLIGAMENTO", "")).strip().upper() == "OK"
            )
            if comunicado_ok and dia > 15:
                return False
            return True
        except Exception as e:
            logger.warning(f"Erro validar comunicado: {e}")
            return False

    def _verificar_elegibilidade(self, row: pd.Series) -> bool:
        cargos_excluir = {"DIRETOR", "ESTAGIARIO", "APRENDIZ"}
        situacoes_excluir = {"LICENCA_MATERNIDADE", "AFASTADO", "EXTERIOR"}
        cargo = str(row.get("Título_Cargo", row.get("TITULO_CARGO", ""))).upper()
        situacao = str(row.get("Situacao", row.get("SITUACAO", ""))).upper()
        if any(ex in cargo for ex in cargos_excluir):
            return False
        if any(ex in situacao for ex in situacoes_excluir):
            return False
        return True

    def processar_colaborador(self, row: pd.Series) -> Dict[str, Any]:
        resultado = {
            "elegivel": self._verificar_elegibilidade(row),
            "deve_pagar_proporcional": False,
            "alertas": [],
        }
        if not resultado["elegivel"]:
            return resultado
        if not self._validar_comunicado_ok(row):
            resultado["alertas"].append("Inconsistência no comunicado de desligamento")
        resultado["deve_pagar_proporcional"] = self._aplicar_regra_desligamento_15(row)
        return resultado


class DataCorrelationEngine:
    def __init__(self):
        pass

    def correlacionar_dados(self, df: pd.DataFrame) -> pd.DataFrame:
        if df is None or df.empty:
            return df
        df = df.copy()
        # infer sindicato from cargo
        df["SINDICATO_CORRELACIONADO"] = df.get("Sindicato", df.get("SINDICATO", ""))
        df["CARGO_CORRELACIONADO"] = df.get("Título_Cargo", df.get("TITULO_CARGO", ""))
        cargo_para_sindicato = {
            "ANALISTA": "SINDOPO",
            "GERENTE": "SINDOPO",
            "DESENVOLVEDOR": "SINDPPD",
            "PROGRAMADOR": "SINDPPD",
            "SUPORTE": "SINDOPO",
        }
        for idx, row in df.iterrows():
            if not row.get("Sindicato") and row.get("Título_Cargo"):
                cargo = str(row.get("Título_Cargo")).upper()
                for k, v in cargo_para_sindicato.items():
                    if k in cargo:
                        df.at[idx, "SINDICATO_CORRELACIONADO"] = v
                        df.at[idx, "alertas"] = (
                            f"Sindicato inferido do cargo: {cargo} -> {v}"
                        )
                        break
        # deduplicate by MATRICULA if present
        if "MATRICULA" in df.columns:
            df = df.sort_values(
                by="Admissao" if "Admissao" in df.columns else df.columns[0],
                ascending=False,
            ).drop_duplicates("MATRICULA")
        return df


class EnhancedVRCalculatorWithIntelligence:
    def __init__(self, base_path: str = "./data", mes_ano: str = None):
        self.base_path = base_path
        self.mes_ano = mes_ano
        self.rule_engine = DesligamentoRuleEngine()
        self.correlation_engine = DataCorrelationEngine()
        self.processed_df = pd.DataFrame()

    def _read_file(self, fp: str) -> pd.DataFrame:
        try:
            if fp.lower().endswith((".xls", ".xlsx")):
                return pd.read_excel(fp)
            else:
                return pd.read_csv(fp)
        except Exception as e:
            logger.warning(f"Falha ao ler {fp}: {e}")
            return pd.DataFrame()

    def carregar_dados(self):
        if not os.path.isdir(self.base_path):
            logger.warning("Pasta de dados não encontrada: %s" % self.base_path)
            return pd.DataFrame()
        files = [
            os.path.join(self.base_path, f)
            for f in os.listdir(self.base_path)
            if f.lower().endswith((".csv", ".xls", ".xlsx"))
        ]
        dfs = []
        for f in files:
            df = self._read_file(f)
            if not df.empty:
                df["_source_file"] = os.path.basename(f)
                dfs.append(df)
        if not dfs:
            return pd.DataFrame()
        combined = pd.concat(dfs, ignore_index=True, sort=False)
        # normalize column names
        combined.columns = [c.strip() for c in combined.columns]
        return combined

    def carregar_e_correlacionar_dados(self) -> pd.DataFrame:
        df = self.carregar_dados()
        if df.empty:
            return df
        df = self.correlation_engine.correlacionar_dados(df)
        return df

    def calcular_dias_uteis(
        self, inicio, fim, estado=None, municipio=None, sindicato=None
    ) -> int:
        try:
            if pd.isna(inicio) or pd.isna(fim):
                return 0
            s = pd.to_datetime(inicio, errors="coerce")
            e = pd.to_datetime(fim, errors="coerce")
            if pd.isna(s) or pd.isna(e):
                return 0
            # usar pandas bdate_range (exclui sáb/dom)
            dias = pd.bdate_range(start=s, end=e).size
            return int(dias)
        except Exception as e:
            logger.warning(f"Erro calcular dias uteis: {e}")
            return 0

    def _obter_valor_sindicato(self, sindicato: str) -> float:
        valores = {
            "SINDOPO": 30.50,
            "SINDPPD": 28.00,
            "SINDICATO_SP": 32.75,
            "SINDICATO_RS": 29.25,
        }
        if pd.isna(sindicato) or sindicato == "":
            return 30.0
        for k, v in valores.items():
            if k in str(sindicato).upper():
                return v
        return 30.0

    def _aplicar_calculos_vr(self, df: pd.DataFrame) -> pd.DataFrame:
        if df is None or df.empty:
            return df
        df = df.copy()
        df["VR_DIAS"] = 0
        df["VR_VALOR_DIARIO"] = 0.0
        df["VR_VALOR_TOTAL"] = 0.0
        df["VR_VALOR_EMPRESA"] = 0.0
        df["VR_VALOR_PROFISSIONAL"] = 0.0
        for idx, row in df.iterrows():
            try:
                elegivel = row.get("elegivel", True)
                if not elegivel:
                    continue
                valor_diario = self._obter_valor_sindicato(
                    row.get("SINDICATO_CORRELACIONADO")
                )
                if row.get("deve_pagar_proporcional"):
                    dias = self.calcular_dias_uteis(
                        row.get("DATA_INICIO", row.get("Admissao")),
                        row.get("DATA_FIM", row.get("DATA_DEMISSÃO")),
                    )
                else:
                    dias = 30
                vr_total = dias * valor_diario
                df.at[idx, "VR_DIAS"] = dias
                df.at[idx, "VR_VALOR_DIARIO"] = valor_diario
                df.at[idx, "VR_VALOR_TOTAL"] = vr_total
                df.at[idx, "VR_VALOR_EMPRESA"] = vr_total * 0.8
                df.at[idx, "VR_VALOR_PROFISSIONAL"] = vr_total * 0.2
            except Exception as e:
                logger.warning(f"Erro aplicar calculos VR: {e}")
        return df

    def processar_com_regras_avancadas(self) -> pd.DataFrame:
        df = self.carregar_e_correlacionar_dados()
        if df.empty:
            logger.info("Nenhum dado para processar")
            return pd.DataFrame()
        resultados = []
        for _, row in df.iterrows():
            res = self.rule_engine.processar_colaborador(row)
            res["MATRICULA"] = row.get("MATRICULA")
            resultados.append(res)
        df_resultados = pd.DataFrame(resultados)
        if "MATRICULA" in df.columns and "MATRICULA" in df_resultados.columns:
            final = df.merge(df_resultados, on="MATRICULA", how="left")
        else:
            final = pd.concat(
                [df.reset_index(drop=True), df_resultados.reset_index(drop=True)],
                axis=1,
            )
        final = self._aplicar_calculos_vr(final)
        self.processed_df = final
        # salvar outputs automaticamente
        try:
            os.makedirs("./output", exist_ok=True)
            out_file = f"./output/vr_mensal_avancado_{(self.mes_ano or 'unknown').replace('.', '_')}.csv"
            final.to_csv(out_file, index=False, encoding="utf-8-sig")
            logger.info(f"Arquivo final salvo: {out_file}")
        except Exception as e:
            logger.warning(f"Não foi possível salvar CSV de output: {e}")

        try:
            os.makedirs("./reports", exist_ok=True)
            stats = {
                "total_registros": int(len(final)),
                "elegiveis": (
                    int(final["elegivel"].sum())
                    if "elegivel" in final.columns
                    else None
                ),
                "valor_total_vr": (
                    float(final["VR_VALOR_TOTAL"].sum())
                    if "VR_VALOR_TOTAL" in final.columns
                    else None
                ),
            }
            with open(
                f"./reports/insights_validacao_{(self.mes_ano or 'unknown').replace('.', '_')}.json",
                "w",
                encoding="utf-8",
            ) as f:
                json.dump(stats, f, ensure_ascii=False, indent=2)
            logger.info("Relatório de insights salvo")
        except Exception as e:
            logger.warning(f"Não foi possível salvar relatório: {e}")

        return final


class VRQAAgent:
    def __init__(self, openai_api_key: str = None):
        self.openai_api_key = openai_api_key
        self.llm = None
        self.agent_executor = None
        self.embeddings = None
        self.vectorstore = None
        self.db_path = "./data/vr_database.db"
        if self.openai_api_key and ChatOpenAI is not None:
            try:
                self.llm = ChatOpenAI(
                    openai_api_key=self.openai_api_key,
                    model_name="gpt-3.5-turbo",
                    temperature=0,
                )
                self.embeddings = (
                    OpenAIEmbeddings(openai_api_key=self.openai_api_key)
                    if OpenAIEmbeddings is not None
                    else None
                )
            except Exception as e:
                logger.warning(f"Erro inicializar LLM: {e}")

    def create_database_from_dataframes(self, dataframes: Dict[str, pd.DataFrame]):
        try:
            conn = sqlite3.connect(self.db_path)
            for name, df in dataframes.items():
                clean = "".join(c if c.isalnum() or c == "_" else "_" for c in name)
                df.to_sql(clean, conn, if_exists="replace", index=False)
            conn.close()
            # init agent if possible
            if (
                SQLDatabase is not None
                and self.llm is not None
                and create_sql_agent is not None
            ):
                self._initialize_sql_agent()
        except Exception as e:
            logger.error(f"Erro criar DB: {e}")

    def _initialize_sql_agent(self):
        try:
            db = SQLDatabase.from_uri(f"sqlite:///{self.db_path}")
            toolkit = SQLDatabaseToolkit(db=db, llm=self.llm)
            self.agent_executor = create_sql_agent(
                llm=self.llm, toolkit=toolkit, verbose=False
            )
        except Exception as e:
            logger.warning(f"Erro inicializar agente SQL: {e}")

    def ask_question(self, question: str) -> str:
        """Responde a pergunta usando agent_executor quando disponível, senão faz busca semântica simples."""
        if self.agent_executor is not None:
            try:
                return self.agent_executor.run(question)
            except Exception as e:
                logger.warning(f"Agent SQL falhou: {e}")

        # fallback: usar vectorstore para buscar trechos relevantes
        if self.vectorstore is not None:
            try:
                docs = self.vectorstore.similarity_search(question, k=3)
                return "\n\n".join([d.page_content for d in docs])
            except Exception as e:
                logger.warning(f"Vector search falhou: {e}")

        return "Sistema de Q&A não inicializado ou indisponível."

    def create_vector_store(self, dataframes: Dict[str, pd.DataFrame]):
        if self.embeddings is None or FAISS is None:
            logger.info(
                "Embeddings/FAISS não disponíveis, pulando vector store. Se precisar de Q&A sem SQL, instale faiss-cpu e configure OPENAI_API_KEY/GROQ_API_KEY nas secrets do deploy."
            )
            return
        try:
            documents = []
            for name, df in dataframes.items():
                cols = ", ".join([str(c) for c in df.columns])
                info = (
                    f"Tabela: {name}\nColunas: {cols}\nTotal: {len(df)}\n\n"
                    + df.head().to_string()
                )
                documents.append(Document(page_content=info, metadata={"source": name}))
            splitter = CharacterTextSplitter(chunk_size=1000, chunk_overlap=100)
            split_docs = splitter.split_documents(documents)
            self.vectorstore = FAISS.from_documents(split_docs, self.embeddings)
        except Exception as e:
            logger.warning(f"Erro criar vector store: {e}")


class VRCalculator:
    """Interface simples esperada pelo PerguntadorMagico: VRCalculator(base_path, mes_ano) -> processar() returns DataFrame"""

    def __init__(self, base_path: str = "./data", mes_ano: str = None):
        self.base_path = base_path
        self.mes_ano = mes_ano
        self.calculator = EnhancedVRCalculatorWithIntelligence(base_path, mes_ano)

    def processar(self) -> pd.DataFrame:
        return (
            self.calculator.processar_com_regras_avancadas()
            if hasattr(self.calculator, "processar_com_regras_avancadas")
            else self.calculator.processar_com_regras_avancadas()
        )
