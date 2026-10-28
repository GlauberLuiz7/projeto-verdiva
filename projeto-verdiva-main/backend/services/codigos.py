"""Hash dos códigos de 6 dígitos enviados por e-mail (recuperação de senha e vínculo de cliente).

Usa HMAC-SHA256 com a SECRET_KEY: rápido e sem o consumo de memória do scrypt (que, com a
máquina sem RAM livre, falhava com "malloc failure"). Sem a chave, quem lesse o banco não
consegue testar os 10^6 códigos possíveis; e cada código vale 15 min com 5 tentativas.
"""

import hashlib
import hmac

from flask import current_app
from werkzeug.security import check_password_hash

PREFIXO = "hmac-sha256$"


def hash_codigo(codigo):
    chave = current_app.config["SECRET_KEY"].encode()
    return PREFIXO + hmac.new(chave, codigo.encode(), hashlib.sha256).hexdigest()


def codigo_confere(hash_salvo, codigo):
    if hash_salvo.startswith(PREFIXO):
        return hmac.compare_digest(hash_salvo, hash_codigo(codigo))
    # Códigos gerados antes desta mudança foram salvos com scrypt (werkzeug).
    return check_password_hash(hash_salvo, codigo)
