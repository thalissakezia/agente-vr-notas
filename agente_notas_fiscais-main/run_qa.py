import os
from varinha_magica import EnhancedVRCalculatorWithIntelligence, VRQAAgent


def main():
    base_path = "./data"
    mes_ano = "05.2025"
    openai_key = os.getenv("OPENAI_API_KEY") or os.getenv("GROQ_API_KEY")

    calc = EnhancedVRCalculatorWithIntelligence(base_path, mes_ano)
    final = calc.processar_com_regras_avancadas()
    if final.empty:
        print("Nenhum dado processado")
        return

    print("Dados processados com sucesso. Linhas:", len(final))

    qa = VRQAAgent(openai_api_key=openai_key)
    # preparar dados para QA
    dataframes = {"colaboradores": final}
    qa.create_database_from_dataframes(dataframes)
    qa.create_vector_store(dataframes)

    # interactive loop moved to start_qa
    print("\nPreparado para modo Q&A interativo. Use start_qa(qa) para iniciar.")
    return qa


def start_qa(qa_instance):
    """Inicia o loop interativo de Q&A usando a instância de VRQAAgent passada.
    Esta função não é executada em import; chame-a explicitamente para o modo CLI.
    """
    print("\nEntrando no modo Q&A (digite sair para encerrar)")
    while True:
        try:
            q = input("\nSua pergunta: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nEncerrando Q&A.")
            break
        if not q:
            continue
        if q.lower() in ("sair", "exit", "quit"):
            break
        resp = qa_instance.ask_question(q)
        print("\nResposta:\n", resp)


if __name__ == "__main__":
    qa = main()
    try:
        start_qa(qa)
    except Exception as e:
        print("Erro durante Q&A:", e)
