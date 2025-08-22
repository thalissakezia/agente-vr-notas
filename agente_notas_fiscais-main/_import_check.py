import sys

sys.path.append(
    r"c:\Users\IKARO\Downloads\agente_notas_fiscais-main\agente_notas_fiscais-main"
)
modules = ["main", "perguntador_magico", "varinha_magica", "agente.agente_csv"]
for m in modules:
    try:
        __import__(m)
        print(m + " -> OK")
    except Exception as e:
        print(m + " -> ERROR: " + str(type(e).__name__) + " " + str(e))
