"""Confirma a API REAL de ponta a ponta, passo a passo. Usa só a biblioteca padrão do Python.

Com o Flask rodando (python app.py), em outro terminal, dentro de backend/:

    python scripts/verificar_api.py
    python scripts/verificar_api.py --url http://localhost:5173/api

O primeiro comando testa o Flask direto (porta 5000). O segundo passa pelo proxy do Vite,
exatamente como o navegador faz: se o primeiro passa e o segundo falha, o problema é o proxy
(vite.config.js) ou o frontend, não a API.

ATENÇÃO: ele GRAVA no banco (2 nutricionistas, 1 cliente e 1 anamnese de teste, com e-mails
smoke.*@example.com). No final imprime o SQL para apagar exatamente o que foi criado.
Código de saída: 0 = tudo certo, 1 = alguma falha.
"""

import argparse
import json
import random
import sys
import time
import urllib.error
import urllib.request

SENHA = "SenhaSmoke#123"
TOTAL_VERIFICACOES = 18  # quantidade de passos do roteiro completo


class Falha(Exception):
    """Interrompe o roteiro quando os próximos passos dependem do passo que falhou."""


def gerar_cpf():
    """CPF aleatório com dígitos verificadores válidos."""
    while True:
        base = [random.randint(0, 9) for _ in range(9)]
        if len(set(base)) > 1:
            break
    for tamanho in (9, 10):
        soma = sum(d * p for d, p in zip(base, range(tamanho + 1, 1, -1)))
        base.append((soma * 10 % 11) % 10)
    return "".join(map(str, base))


def chamar(url_base, metodo, caminho, corpo=None, token=None):
    cabecalhos = {"Accept": "application/json"}
    dados = None
    if corpo is not None:
        dados = json.dumps(corpo).encode("utf-8")
        cabecalhos["Content-Type"] = "application/json"
    if token:
        cabecalhos["Authorization"] = f"Bearer {token}"
    requisicao = urllib.request.Request(url_base + caminho, data=dados, method=metodo, headers=cabecalhos)
    try:
        with urllib.request.urlopen(requisicao, timeout=15) as resposta:
            texto, status = resposta.read(), resposta.status
    except urllib.error.HTTPError as erro:
        texto, status = erro.read(), erro.code
    except urllib.error.URLError as erro:
        raise ConnectionError(str(erro.reason)) from erro
    try:
        return status, json.loads(texto or b"{}")
    except ValueError:
        return status, {"erro": "(resposta não é JSON: " + texto[:80].decode("utf-8", "replace") + ")"}


def main():
    analisador = argparse.ArgumentParser(description="Confirma a API Verdiva de ponta a ponta.")
    analisador.add_argument("--url", default="http://127.0.0.1:5000", help="endereço da API (padrão: Flask direto)")
    url = analisador.parse_args().url.rstrip("/")

    carimbo = int(time.time())
    crn = f"CRN-3/{carimbo % 900000 + 100000}"
    criados = {"nutricionistas": [], "clientes": []}
    resultados = []

    def verificar(nome, condicao, detalhe=""):
        resultados.append(bool(condicao))
        print(f"[{'OK' if condicao else 'FALHA'}] {nome}" + ("" if condicao or not detalhe else f"  ->  {detalhe}"))
        return bool(condicao)

    def exigir(nome, condicao, detalhe=""):
        if not verificar(nome, condicao, detalhe):
            raise Falha(nome)

    def motivo(status, dados):
        return f"HTTP {status}: {dados.get('erro') or dados}"

    def cadastro_nutricionista(nome, **extras):
        corpo = {
            "nome": nome, "cpf": gerar_cpf(), "data_nascimento": "1990-05-20", "telefone": "11999999999",
            "email": f"smoke.{carimbo}.{random.randint(1000, 9999)}@example.com", "senha": SENHA, "aceite_termos": True,
        }
        corpo.update(extras)
        return corpo

    print(f"Testando a API em {url}\n")
    try:
        # 1) API e banco no ar
        status, dados = chamar(url, "GET", "/health")
        exigir("API responde (/health)", status == 200, motivo(status, dados))
        status, dados = chamar(url, "GET", "/health/db")
        exigir("API conecta no MySQL (/health/db)", status == 200,
               motivo(status, dados) + " | confira o .env e rode scripts/verificar_banco.py")

        # 2) cadastro de nutricionista, CRN repetido e estudante
        nutri = cadastro_nutricionista("Smoke Nutricionista", tipo_profissional="nutricionista", crn=crn)
        status, dados = chamar(url, "POST", "/auth/cadastro/nutricionista", nutri)
        exigir("cadastro de nutricionista com CRN", status == 201, motivo(status, dados) + " | veja o terminal do Flask")
        id_nutri = dados["id"]
        criados["nutricionistas"].append(id_nutri)

        repetido = cadastro_nutricionista("Smoke Repetido", tipo_profissional="nutricionista", crn=crn.lower())
        status, dados = chamar(url, "POST", "/auth/cadastro/nutricionista", repetido)
        verificar("CRN repetido é recusado (409)", status == 409, motivo(status, dados))

        invalido = cadastro_nutricionista("Smoke Invalido", tipo_profissional="nutricionista", crn="12345")
        status, dados = chamar(url, "POST", "/auth/cadastro/nutricionista", invalido)
        verificar("CRN em formato inválido é recusado (400)", status == 400, motivo(status, dados))

        estudante = cadastro_nutricionista("Smoke Estudante", tipo_profissional="estudante")
        status, dados = chamar(url, "POST", "/auth/cadastro/nutricionista", estudante)
        exigir("cadastro de estudante sem CRN", status == 201, motivo(status, dados))
        id_estudante = dados["id"]
        criados["nutricionistas"].append(id_estudante)

        status, dados = chamar(url, "GET", "/nutricionistas")
        ids_listados = [n.get("id") for n in dados.get("nutricionistas", [])]
        verificar("lista pública mostra o nutricionista e esconde o estudante",
                  status == 200 and id_nutri in ids_listados and id_estudante not in ids_listados,
                  motivo(status, dados))

        # 3) cliente escolhe o nutricionista, login e /auth/me
        cliente = {
            "nome": "Smoke Cliente", "cpf": gerar_cpf(), "data_nascimento": "1995-03-10", "telefone": "11988887777",
            "email": f"smoke.{carimbo}.cliente@example.com", "senha": SENHA, "sexo": "Feminino", "atividade": "Sim",
            "id_nutricionista": id_nutri, "aceite_termos": True,
        }
        status, dados = chamar(url, "POST", "/auth/cadastro/cliente", cliente)
        exigir("cadastro de cliente escolhendo o nutricionista", status == 201, motivo(status, dados))
        id_cliente = dados["id"]
        criados["clientes"].append(id_cliente)

        status, dados = chamar(url, "POST", "/auth/login",
                               {"email": cliente["email"], "senha": SENHA, "tipo_usuario": "cliente"})
        exigir("login do cliente devolve token", status == 200 and dados.get("access_token"), motivo(status, dados))
        token_cliente = dados["access_token"]

        status, dados = chamar(url, "GET", "/auth/me", token=token_cliente)
        verificar("/auth/me do cliente mostra o nutricionista vinculado",
                  status == 200 and (dados.get("nutricionista") or {}).get("id") == id_nutri, motivo(status, dados))

        status, dados = chamar(url, "POST", "/auth/login",
                               {"email": cliente["email"], "senha": "senha-errada-123", "tipo_usuario": "cliente"})
        verificar("senha errada é recusada (401)", status == 401, motivo(status, dados))

        # 4) área do nutricionista
        status, dados = chamar(url, "POST", "/auth/login",
                               {"email": nutri["email"], "senha": SENHA, "tipo_usuario": "nutricionista"})
        exigir("login do nutricionista devolve token", status == 200 and dados.get("access_token"), motivo(status, dados))
        token_nutri = dados["access_token"]

        status, dados = chamar(url, "GET", "/profissional/resumo", token=token_nutri)
        verificar("painel: resumo conta o cliente vinculado", status == 200 and dados.get("total_clientes", 0) >= 1,
                  motivo(status, dados))

        status, dados = chamar(url, "GET", "/profissional/clientes", token=token_nutri)
        lista = dados.get("clientes", [])
        verificar("lista de clientes traz o cliente e não vaza CPF nem senha",
                  status == 200 and any(c.get("id") == id_cliente for c in lista)
                  and not any("cpf" in c or "senha" in c for c in lista), motivo(status, dados))

        status, dados = chamar(url, "POST", f"/profissional/clientes/{id_cliente}/anamnese",
                               {"historico_saude": "Teste de confirmação da API", "consumo_agua": "2 L/dia"}, token_nutri)
        verificar("anamnese é gravada (201)", status == 201, motivo(status, dados))
        status, dados = chamar(url, "GET", f"/profissional/clientes/{id_cliente}/anamnese", token=token_nutri)
        verificar("anamnese aparece no histórico", status == 200 and len(dados.get("anamneses", [])) == 1,
                  motivo(status, dados))

        # 5) proteção de acesso
        status, dados = chamar(url, "GET", "/profissional/clientes")
        verificar("rota protegida sem token é recusada (401)", status == 401, motivo(status, dados))
        status, dados = chamar(url, "GET", "/profissional/clientes", token=token_cliente)
        verificar("cliente não acessa área do profissional (403)", status == 403, motivo(status, dados))
    except ConnectionError as erro:
        print(f"[FALHA] Não consegui conectar em {url}: {erro}")
        print("O Flask está rodando? Em outro terminal, dentro de backend/: python app.py")
        return 1
    except Falha as erro:
        print(f"\nInterrompi no passo \"{erro}\": os próximos dependem dele.")

    falhas = resultados.count(False)
    print()
    if falhas == 0 and len(resultados) == TOTAL_VERIFICACOES:
        print(f"TUDO CERTO: {len(resultados)} verificações passaram. A API está funcionando de ponta a ponta.")
    else:
        print(f"{falhas} falha(s) em {len(resultados)} verificações. Veja o motivo acima e o terminal do Flask.")

    if criados["nutricionistas"] or criados["clientes"]:
        ids_n = ", ".join(map(str, criados["nutricionistas"])) or "0"
        ids_c = ", ".join(map(str, criados["clientes"])) or "0"
        print("\nPara apagar as contas de teste que foram criadas, rode no Workbench (nesta ordem):")
        print("  (se o Workbench reclamar de \"safe update mode\", rode antes: SET SQL_SAFE_UPDATES = 0;)")
        print(f"  DELETE FROM anamnese_nutricional WHERE id_cliente IN ({ids_c});")
        print(f"  DELETE FROM consentimento_lgpd WHERE (tipo_usuario='cliente' AND id_usuario IN ({ids_c}))")
        print(f"     OR (tipo_usuario='nutricionista' AND id_usuario IN ({ids_n}));")
        print(f"  DELETE FROM cliente WHERE id_cliente IN ({ids_c});")
        print(f"  DELETE FROM nutricionista WHERE id_nutricionista IN ({ids_n});")
    return 0 if falhas == 0 and len(resultados) == TOTAL_VERIFICACOES else 1


if __name__ == "__main__":
    sys.exit(main())
