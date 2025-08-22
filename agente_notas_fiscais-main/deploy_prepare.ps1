# Preparação rápida para subir ao GitHub (PowerShell)
# Execute neste diretório: .\agente_notas_fiscais-main\agente_notas_fiscais-main

git init
git add .
git commit -m "Prepare for deploy: add perguntador_magico, requirements extras, .gitignore"
# Substitua abaixo pela URL do seu repositório remoto
# git remote add origin https://github.com/<seu-usuario>/<seu-repo>.git
# git branch -M main
# git push -u origin main

Write-Host "Repositório inicializado localmente. Atualize o remote antes de pushar."
