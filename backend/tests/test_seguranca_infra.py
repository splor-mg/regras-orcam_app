from importlib.metadata import version
from pathlib import Path

_RAIZ = Path(__file__).resolve().parents[2]


def _versao(texto: str) -> tuple[int, ...]:
    return tuple(int(parte) for parte in texto.split('.')[:3])


def _texto(relativo: str) -> str:
    return (_RAIZ / relativo).read_text(encoding='utf-8')


def test_nginx_escuta_8080_e_limita_corpo():
    conf = _texto('nginx.conf')
    assert 'listen 8080;' in conf
    assert 'client_max_body_size 2m;' in conf
    assert 'server_tokens off;' in conf


def test_nginx_envia_cabecalhos_de_seguranca():
    conf = _texto('nginx.conf')
    assert 'X-Content-Type-Options nosniff' in conf
    assert 'X-Frame-Options DENY' in conf
    assert 'Referrer-Policy no-referrer' in conf
    assert 'Content-Security-Policy-Report-Only' in conf


def test_nginx_limita_api_e_pdf():
    conf = _texto('nginx.conf')
    assert 'zone=api:10m rate=10r/s' in conf
    assert 'zone=pdf:10m rate=2r/m' in conf
    assert 'limit_req zone=api burst=20 nodelay' in conf
    assert 'limit_req zone=pdf burst=2 nodelay' in conf


def test_nginx_callback_nao_loga_query():
    conf = _texto('nginx.conf')
    assert 'log_format sem_query' in conf
    assert '$request_method $uri' in conf
    assert 'location = /api/auth/callback' in conf
    assert 'access_log /dev/stdout sem_query' in conf


def test_imagem_roda_como_usuario_nao_root():
    dockerfile = _texto('Dockerfile')
    assert 'USER app' in dockerfile
    assert 'EXPOSE 8080' in dockerfile
    assert 'useradd --system --uid 10001' in dockerfile


def test_entrypoint_api_so_em_localhost_sem_access_log():
    entrada = _texto('entrypoint.sh')
    assert '--host 127.0.0.1' in entrada
    assert '--port 8000' in entrada
    assert '--no-access-log' in entrada


def test_compose_publica_8080_e_assume_producao():
    compose = _texto('compose.yml')
    assert 'APP_ENV: ${APP_ENV:-production}' in compose
    assert '- "8080"' in compose


def test_python_dotenv_esta_na_versao_corrigida():
    assert _versao(version('python-dotenv')) >= (1, 2, 2)


def test_pyproject_exige_python_dotenv_corrigido():
    projeto = _texto('backend/pyproject.toml')
    assert 'python-dotenv (>=1.2.2,<2.0.0)' in projeto
