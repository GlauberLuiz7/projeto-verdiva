"""Ponto de entrada do Flask no Vercel.

O Vercel encaminha /api/... para este serviço sem remover o prefixo, mas as rotas
do Flask não usam /api (no desenvolvimento o proxy do Vite é que remove). Aqui o
prefixo sai do PATH_INFO e vai para o SCRIPT_NAME, então as rotas continuam iguais.
"""

from app import create_app

PREFIXO = "/api"

app = create_app()
_wsgi_original = app.wsgi_app


def _remover_prefixo_api(environ, start_response):
    caminho = environ.get("PATH_INFO", "")
    if caminho == PREFIXO or caminho.startswith(PREFIXO + "/"):
        environ["PATH_INFO"] = caminho[len(PREFIXO):] or "/"
        environ["SCRIPT_NAME"] = environ.get("SCRIPT_NAME", "") + PREFIXO
    return _wsgi_original(environ, start_response)


app.wsgi_app = _remover_prefixo_api
