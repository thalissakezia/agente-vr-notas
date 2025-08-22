from pathlib import Path

p = Path(__file__).resolve().parents[0] / ".env"
text = p.read_text(encoding="utf-8")
found = any(line.strip().startswith("GROQ_API_KEY") for line in text.splitlines())
print("GROQ_in_env=" + str(found))
