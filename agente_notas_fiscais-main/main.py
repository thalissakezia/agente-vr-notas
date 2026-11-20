import os

import pandas as pd
import streamlit as st
from dotenv import load_dotenv
from langchain_experimental.agents import create_pandas_dataframe_agent
from langchain_groq import ChatGroq

load_dotenv()


def chave_groq():
    chave = os.getenv("GROQ_API_KEY")
    if chave:
        return chave
    try:
        return st.secrets.get("GROQ_API_KEY")
    except Exception:
        return None


def run_app():
    st.title("Agente Inteligente para CSV/XLSX")

    uploaded_files = st.file_uploader(
        "Envie um ou mais arquivos CSV ou XLSX",
        type=["csv", "xls", "xlsx"],
        accept_multiple_files=True,
    )

    if uploaded_files:

        def _read_upload(f):
            name = f.name.lower()
            if name.endswith((".xls", ".xlsx")):
                return pd.read_excel(f)
            return pd.read_csv(f)

        dataframes = []
        for f in uploaded_files:
            try:
                df = _read_upload(f)
                dataframes.append(df)
            except Exception as e:
                st.error(f"Falha ao ler {f.name}: {e}")
                st.stop()
        pergunta = st.text_input("Digite sua pergunta sobre os dados:")

        if pergunta:
            # Adiciona o nome das colunas na pergunta e mostra o resumo de cada arquivo
            colunas = []
            for i, df in enumerate(dataframes):
                col_text = f"Colunas do arquivo {i+1}: {', '.join(df.columns)}"
                colunas.append(col_text)
                st.markdown(
                    f"**Arquivo {i+1}**: {df.shape[0]} linhas x {df.shape[1]} colunas"
                )
                st.write(df.columns.tolist())
            contexto = "\n".join(colunas)
            pergunta_com_contexto = contexto + "\n\n" + pergunta

            chave = chave_groq()
            if not chave:
                st.error("Configure a variável GROQ_API_KEY (no arquivo .env ou nos secrets do Streamlit).")
                st.stop()

            llm = ChatGroq(model="openai/gpt-oss-120b", api_key=chave, temperature=0)
            agent = create_pandas_dataframe_agent(
                llm,
                dataframes,
                verbose=False,
                allow_dangerous_code=True,
                max_iterations=50,
            )

            def mensagem_erro_amigavel(e):
                erro = str(e).lower()
                if "rate limit" in erro or "rate_limit" in erro:
                    return "Você fez muitas perguntas em pouco tempo e atingiu o limite da API. Por favor, aguarde alguns segundos e tente novamente."
                elif "not found" in erro or "no such file" in erro:
                    return "O arquivo de dados não foi encontrado. Verifique se o arquivo CSV está correto e foi enviado."
                elif "empty" in erro or "dataframe" in erro:
                    return "A planilha está vazia ou não foi carregada corretamente. Envie um arquivo CSV válido."
                else:
                    return f"Não foi possível responder à sua pergunta. Motivo técnico: {e}"

            try:
                resposta = agent.invoke({"input": pergunta_com_contexto})["output"]
                if not resposta or resposta.strip() == "":
                    st.warning(
                        "Não foi possível encontrar uma resposta para sua pergunta com os dados fornecidos. Verifique se a informação está presente na planilha."
                    )
                else:
                    st.write(resposta)
            except Exception as e:
                st.error(mensagem_erro_amigavel(e))
    else:
        st.info("Envie pelo menos um arquivo CSV para começar.")


if __name__ == "__main__":
    run_app()
