import asyncio
import base64
import json

from aiohttp import web
from cachetools import TTLCache

import main
from load import helpers
from load.helpers import baixar_json_blobs, descartar_blob

_ESPERA = 0.05
_LIMITE = 500
_VIDA = 1800


def test_caches_ejetam_alem_de_500():
    caches = (helpers._blob_cache, main._historico, main._catalogo_jdm)
    for cache in caches:
        assert isinstance(cache, TTLCache)
        assert cache.maxsize == _LIMITE
        assert cache.ttl == _VIDA
    helpers._blob_cache.clear()
    try:
        for indice in range(_LIMITE + 1):
            helpers.remember_blob(f'limite-{indice}', indice)
        assert len(helpers._blob_cache) == _LIMITE
        assert 'limite-0' not in helpers._blob_cache
        assert helpers._blob_cache[f'limite-{_LIMITE}'] == _LIMITE
    finally:
        helpers._blob_cache.clear()


def test_blobs_baixam_juntos_e_depois_usam_cache(monkeypatch):
    monkeypatch.setattr(helpers, 'get_github_token', lambda: 'ghs_teste')
    asyncio.run(_cenario())


async def _cenario():
    estado = {'atual': 0, 'pico': 0}

    async def handle(request: web.Request) -> web.Response:
        estado['atual'] += 1
        estado['pico'] = max(estado['pico'], estado['atual'])
        await asyncio.sleep(_ESPERA)
        estado['atual'] -= 1
        sha = request.match_info['sha']
        corpo = json.dumps({'id': sha}).encode()
        return web.json_response({
            'content': base64.b64encode(corpo).decode(),
            'encoding': 'base64',
        })

    app = web.Application()
    app.router.add_get('/blobs/{sha}', handle)
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, '127.0.0.1', 0)
    await site.start()
    porta = runner.addresses[0][1]
    shas = ('sha-pdf-a', 'sha-pdf-b')
    for sha in shas:
        descartar_blob(sha)
    try:
        urls = {sha: f'http://127.0.0.1:{porta}/blobs/{sha}' for sha in shas}
        primeiro = await baixar_json_blobs(urls)
        assert primeiro['sha-pdf-a'] == {'id': 'sha-pdf-a'}
        assert primeiro['sha-pdf-b'] == {'id': 'sha-pdf-b'}
        assert estado['pico'] == len(shas)
        estado['pico'] = 0
        segundo = await baixar_json_blobs(urls)
        assert segundo == primeiro
        assert estado['pico'] == 0
    finally:
        for sha in shas:
            descartar_blob(sha)
        await runner.cleanup()
