import sys

sys.path.append(
    r"c:\Users\IKARO\Downloads\agente_notas_fiscais-main\agente_notas_fiscais-main"
)
try:
    import perguntador_magico

    print("import_ok")
except Exception as e:
    print("import_error:", type(e).__name__, e)
