"""Análise de foto de refeição com o Gemini (Google): RF09, RF10 por foto e RN05.

Fluxo:
1. A foto vai SÓ para o Gemini, que devolve os alimentos que reconhece e uma estimativa em gramas.
2. Os nutrientes NÃO vêm da IA: cada alimento é ligado à TACO (ou aos alimentos próprios do
   nutricionista) e calculado pela nossa base, como num registro manual.
3. O cliente revisa (troca o alimento, ajusta gramas, remove) antes de salvar. O resultado da IA
   vai assinado (itsdangerous) para o cliente; ao salvar, a assinatura prova que veio daqui.
A foto não é guardada. Chamada por REST (urllib), sem biblioteca nova.
"""

import base64
import json
import re
import socket
import time
import unicodedata
import urllib.error
import urllib.request

from flask import current_app
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer

from extensions import db
from models import Alimento
from services.nutricao import resumo_por_100g

URL_GEMINI = "https://generativelanguage.googleapis.com/v1beta/models/{modelo}:generateContent"
TEMPO_LIMITE_S = 20  # por chamada a um modelo
PRAZO_TOTAL_S = 45  # para a análise inteira, somando tentativas e modelos reserva
MAX_ALIMENTOS = 15
VALIDADE_ANALISE_S = 3600  # o cliente tem 1 hora para revisar e salvar
SAL_ASSINATURA = "verdiva-analise-foto"

PROMPT = (
    "Você é um assistente de nutrição. Analise a foto e liste os alimentos e bebidas visíveis no prato ou na "
    "refeição. Para cada um, dê um nome genérico em português do Brasil, no estilo da Tabela TACO "
    "(ex.: \"arroz branco cozido\", \"feijão carioca cozido\", \"peito de frango grelhado\", "
    "\"carne bovina grelhada\" em vez de \"bife\", \"alface crua\"), "
    "a quantidade estimada em gramas e sua confiança de 0 a 1 na identificação. Separe preparações em seus "
    "componentes quando der (ex.: salada = alface + tomate). Não invente itens que não aparecem. "
    "Se a foto não mostrar comida, devolva a lista vazia."
)
ESQUEMA = {
    "type": "OBJECT",
    "properties": {
        "alimentos": {
            "type": "ARRAY",
            "items": {
                "type": "OBJECT",
                "properties": {
                    "nome": {"type": "STRING"},
                    "quantidade_g": {"type": "NUMBER"},
                    "confianca": {"type": "NUMBER"},
                },
                "required": ["nome", "quantidade_g", "confianca"],
            },
        }
    },
    "required": ["alimentos"],
}


class IAIndisponivel(Exception):
    """Falha ao falar com a IA; a mensagem é mostrada ao usuário.

    `detalhe` guarda o código HTTP e a mensagem do Google (sem a chave), para diagnóstico no log.
    """

    def __init__(self, mensagem, detalhe=None):
        super().__init__(mensagem)
        self.detalhe = detalhe


def _mensagem_do_google(corpo):
    """Extrai a mensagem de erro do JSON do Google ({"error": {"code", "status", "message"}})."""
    try:
        erro = json.loads(corpo).get("error") or {}
        return f'{erro.get("status", "")} {erro.get("message", "")}'.strip()[:300] or corpo[:300]
    except ValueError:
        return corpo[:300]


def ia_configurada():
    return bool(current_app.config.get("GEMINI_API_KEY"))


def _limpar_resposta(itens):
    """Valida o JSON do Gemini e limita valores (a IA pode errar o formato)."""
    if not isinstance(itens, list):
        raise IAIndisponivel("Não consegui entender a resposta da análise. Tente outra foto.")
    limpos = []
    for item in itens[:MAX_ALIMENTOS]:
        if not isinstance(item, dict):
            continue
        nome = str(item.get("nome") or "").strip()[:100]
        try:
            gramas = float(item.get("quantidade_g"))
            confianca = float(item.get("confianca"))
        except (TypeError, ValueError):
            continue
        if not nome or gramas != gramas or confianca != confianca:  # vazio ou NaN
            continue
        limpos.append(dict(
            nome=nome,
            quantidade_g=round(min(max(gramas, 1), 2000)),
            confianca=round(min(max(confianca, 0), 1), 2),
        ))
    return limpos


MODELO_PADRAO = "gemini-3.5-flash-lite"
SOBRECARGA = (500, 503, 504)


def modelos_configurados(config):
    """GEMINI_MODEL aceita uma lista separada por vírgula: o 1º é o principal, os outros são reserva."""
    modelos = [m.strip() for m in str(config.get("GEMINI_MODEL") or "").split(",") if m.strip()]
    return modelos or [MODELO_PADRAO]


def _enviar_ao_gemini(corpo, config, tentativas_por_modelo=2):
    """POST ao Gemini, com reserva: se um modelo estiver sobrecarregado (500/503/504) mesmo depois de
    tentar de novo, não existir mais (404) ou demorar demais, passa para o próximo modelo de GEMINI_MODEL.
    Tudo respeita um prazo total (PRAZO_TOTAL_S), para o cliente não esperar indefinidamente."""
    modelos = modelos_configurados(config)
    ultimo = None
    limite = time.monotonic() + PRAZO_TOTAL_S
    for posicao, modelo in enumerate(modelos):
        tem_reserva = posicao < len(modelos) - 1
        for tentativa in range(1, tentativas_por_modelo + 1):
            restante = limite - time.monotonic()
            if restante < 3:
                detalhe = ultimo[1] if ultimo else None
                raise IAIndisponivel("O serviço de IA está lento agora. Tente de novo em instantes.", detalhe)
            pedido = urllib.request.Request(
                URL_GEMINI.format(modelo=modelo),
                data=corpo,
                headers={"Content-Type": "application/json", "x-goog-api-key": config["GEMINI_API_KEY"]},
                method="POST",
            )
            try:
                with urllib.request.urlopen(pedido, timeout=min(TEMPO_LIMITE_S, restante)) as resposta:
                    return json.loads(resposta.read().decode("utf-8"))
            except urllib.error.HTTPError as exc:
                detalhe = (exc.code, _mensagem_do_google(exc.read().decode("utf-8", "replace")))
                ultimo = (exc, detalhe)
                current_app.logger.warning("Gemini %s respondeu %s (tentativa %s): %s", modelo, detalhe[0], tentativa, detalhe[1])
                if exc.code in SOBRECARGA and tentativa < tentativas_por_modelo:
                    time.sleep(1.5)
                    continue
                if (exc.code in SOBRECARGA or exc.code == 404) and tem_reserva:
                    break  # vai para o modelo reserva
                if exc.code == 429:
                    raise IAIndisponivel("Muitas análises ao mesmo tempo. Tente de novo em alguns minutos.", detalhe) from exc
                if exc.code in SOBRECARGA:
                    raise IAIndisponivel("O serviço de IA está sobrecarregado agora. Tente de novo em instantes.", detalhe) from exc
                raise IAIndisponivel("A análise por foto está indisponível no momento.", detalhe) from exc
            except (urllib.error.URLError, socket.timeout, TimeoutError) as exc:
                current_app.logger.warning("Gemini %s sem resposta: %s", modelo, exc)
                ultimo = (exc, (None, f"{modelo}: {str(exc)[:200]}"))
                if tem_reserva:
                    break  # demorou demais: tenta o modelo reserva
                raise IAIndisponivel("A análise demorou demais. Tente de novo.", ultimo[1]) from exc
            except ValueError as exc:
                raise IAIndisponivel("Não consegui entender a resposta da análise. Tente outra foto.") from exc
    detalhe = ultimo[1] if ultimo else None
    raise IAIndisponivel("O serviço de IA está sobrecarregado agora. Tente de novo em instantes.", detalhe)


def chamar_gemini(imagem, tipo_mime):
    """Envia a foto ao Gemini e devolve [{nome, quantidade_g, confianca}]. Levanta IAIndisponivel."""
    config = current_app.config
    corpo = {
        "contents": [{"parts": [
            {"text": PROMPT},
            {"inline_data": {"mime_type": tipo_mime, "data": base64.b64encode(imagem).decode("ascii")}},
        ]}],
        "generationConfig": {"responseMimeType": "application/json", "responseSchema": ESQUEMA, "temperature": 0.2},
    }
    dados = _enviar_ao_gemini(json.dumps(corpo).encode("utf-8"), config)

    try:
        texto = dados["candidates"][0]["content"]["parts"][0]["text"]
        return _limpar_resposta(json.loads(texto).get("alimentos"))
    except (KeyError, IndexError, TypeError, ValueError, AttributeError) as exc:
        # Ex.: foto bloqueada pelo filtro de segurança do Gemini (sem "candidates").
        current_app.logger.warning("Resposta inesperada do Gemini: %s", str(dados)[:300])
        raise IAIndisponivel("Não consegui analisar esta foto. Tente outra, com o prato bem visível.") from exc


# ---------------------------------------------------------------- ligação com a TACO

PALAVRAS_VAZIAS = {"de", "da", "do", "das", "dos", "com", "sem", "e", "em", "a", "o", "ao", "as", "os", "no", "na", "tipo"}


def _normalizar(texto):
    sem_acento = unicodedata.normalize("NFKD", texto.lower())
    return "".join(c for c in sem_acento if not unicodedata.combining(c))


def _palavras(texto):
    return [p for p in re.split(r"[^a-z0-9]+", _normalizar(texto)) if len(p) >= 3 and p not in PALAVRAS_VAZIAS]


# Palavras do dia a dia que a TACO escreve de outro jeito (ex.: a TACO não tem "bife": usa "Carne, bovina").
SINONIMOS = {"bife": "carne", "aipim": "mandioca", "macaxeira": "mandioca"}
# Raízes (ver _raiz) de vísceras: só aparecem primeiro se a IA citar a víscera.
VISCERAS = {"figad", "coraca", "lingu", "buch", "moel", "miud", "mocot", "trip", "rim"}


def _raiz(palavra):
    """Tira plural e masculino/feminino: "bovino"/"bovina" -> "bovin", "grelhados"/"grelhada" -> "grelhad"."""
    palavra = SINONIMOS.get(palavra, palavra)
    if len(palavra) > 4 and palavra.endswith("s"):
        palavra = palavra[:-1]
    if len(palavra) > 4 and palavra[-1] in "ao":
        palavra = palavra[:-1]
    return palavra


def sugerir_alimentos(nome, consulta_base, limite=5):
    """Alimentos da base (TACO + próprios visíveis) mais parecidos com o nome dado pela IA.

    Pontua pela fração de palavras do nome encontradas no alimento, preferindo nomes mais curtos
    (ex.: "arroz branco cozido" -> "Arroz, tipo 1, cozido" antes de "Arroz, integral, cozido").
    Compara pela raiz das palavras, então "bife bovino grelhado" acha "Carne, bovina, …, grelhada".
    """
    palavras = [_raiz(p) for p in _palavras(nome)]
    if not palavras:
        return []
    originais = [p for p in re.split(r"[^\w]+", nome.lower()) if len(p) >= 3]
    termos = set(palavras) | set(originais)
    candidatos = consulta_base.filter(db.or_(*[Alimento.nome_alimento.ilike(f"%{t}%") for t in termos])).limit(400).all()
    pontuados = []
    for alimento in candidatos:
        nome_alimento = {_raiz(p) for p in _palavras(alimento.nome_alimento)}
        acertos = sum(1 for p in palavras if any(n.startswith(p) or p.startswith(n) for n in nome_alimento))
        # Pelo menos metade das palavras da IA precisa estar no alimento: melhor "não encontrei" do que
        # um alimento errado (ex.: "molho especial da casa" não deve virar "Cuxá, molho").
        if acertos / len(palavras) < 0.5:
            continue
        principal = 1 if any(n.startswith(palavras[0]) for n in nome_alimento) else 0
        # Vísceras só ganham se a IA falou delas: "carne bovina grelhada" não deve sugerir fígado primeiro.
        viscera = 0.3 if (nome_alimento & VISCERAS) and not (set(palavras) & VISCERAS) else 0
        pontuados.append((acertos / len(palavras) + 0.5 * principal - 0.02 * len(nome_alimento) - viscera, alimento))
    pontuados.sort(key=lambda par: -par[0])
    melhores = [a for _, a in pontuados[:limite]]
    kcal = resumo_por_100g([a.id_alimento for a in melhores]) if melhores else {}
    return [dict(id=a.id_alimento, nome=a.nome_alimento, kcal_100g=(kcal.get(a.id_alimento) or {}).get("calorias"))
            for a in melhores]


# ---------------------------------------------------------------- assinatura do resultado

def _serializador():
    return URLSafeTimedSerializer(current_app.config["SECRET_KEY"], salt=SAL_ASSINATURA)


def assinar_analise(id_cliente, itens):
    """Resultado da IA assinado para voltar no registro da refeição (prova que veio desta API)."""
    resumo = [dict(nome=i["nome_ia"], quantidade_g=i["quantidade_g"], confianca=i["confianca"], id_alimento=i["id_alimento"])
              for i in itens]
    return _serializador().dumps(dict(cliente=id_cliente, itens=resumo, modelo=current_app.config.get("GEMINI_MODEL")))


def ler_analise(token, id_cliente):
    """Confere a assinatura e o dono. Levanta ValueError (400) se inválida ou vencida."""
    try:
        dados = _serializador().loads(token, max_age=VALIDADE_ANALISE_S)
    except SignatureExpired as exc:
        raise ValueError("A análise da foto expirou. Analise a foto de novo.") from exc
    except BadSignature as exc:
        raise ValueError("Análise da foto inválida.") from exc
    if dados.get("cliente") != id_cliente:
        raise ValueError("Análise da foto inválida.")
    return dados
