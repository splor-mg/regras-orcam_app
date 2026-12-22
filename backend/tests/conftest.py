import os

# Valores de teste. load_dotenv não sobrescreve o que já está no ambiente.
os.environ.setdefault('SOURCE_REPO', 'org/repositorio-de-teste')
os.environ.setdefault('GH_ORGANIZATION', 'splor-mg')
os.environ.setdefault('GH_APP_CLIENT_ID', 'Iv1.teste')
os.environ.setdefault('GH_APP_CLIENT_SECRET', 'segredo-teste')
os.environ.setdefault('FRONTEND_ORIGIN', 'http://localhost:5173')
