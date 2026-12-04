"""Validações reutilizáveis (sem dependência de Flask)."""

import re
from datetime import date, datetime, timedelta, timezone

# Horário de Brasília (sem horário de verão desde 2019). O servidor (Vercel) e o banco (TiDB)
# rodam em UTC: "hoje" e "agora" do usuário precisam vir daqui, não de date.today()/datetime.now().
FUSO_BRASILIA = timezone(timedelta(hours=-3), "America/Sao_Paulo")
IDADE_MINIMA_CADASTRO = 18  # cadastro pelo próprio site
IDADE_MINIMA_CLIENTE_PROFISSIONAL = 12  # cliente cadastrado pelo nutricionista


def agora_brasilia():
    """Data e hora atuais em Brasília, sem fuso (como o usuário digita no formulário)."""
    return datetime.now(FUSO_BRASILIA).replace(tzinfo=None)


def hoje_brasilia():
    return datetime.now(FUSO_BRASILIA).date()


def cpf_valido(cpf):
    """Valida CPF com 11 dígitos numéricos, incluindo os dois dígitos verificadores."""
    if not isinstance(cpf, str) or len(cpf) != 11 or not cpf.isdigit():
        return False
    if len(set(cpf)) == 1:  # 00000000000, 11111111111...
        return False
    for tamanho in (9, 10):
        soma = sum(int(d) * peso for d, peso in zip(cpf[:tamanho], range(tamanho + 1, 1, -1)))
        if (soma * 10 % 11) % 10 != int(cpf[tamanho]):
            return False
    return True


def idade_em_anos(nascimento, hoje=None):
    hoje = hoje or hoje_brasilia()
    return hoje.year - nascimento.year - ((hoje.month, hoje.day) < (nascimento.month, nascimento.day))


PERFIS_PROFISSIONAIS = ("estudante", "nutricionista")

# CRN-<região>/<número>, com sufixo de letras opcional. Aceita variações de digitação
# ("crn3 12345", "CRN-3/12345", "CRN-10/1234-P") e padroniza para CRN-3/12345.
# Isto valida só o FORMATO: não prova que o registro existe nem que é da pessoa.
_CRN_RE = re.compile(r"^CRN[\s-]*(\d{1,2})[\s/.\-]*(\d{2,7})(?:[\s/.\-]*([A-Z]{1,2}))?$")


MSG_TELEFONE = "Telefone inválido. Informe DDD + número, só com números: (11) 91234-5678 ou (11) 3123-4567."
MSG_TELEFONE_EXTERIOR = "Telefone inválido. Informe o código do país e o número, só com números (até 15 dígitos no total)."


def normalizar_telefone(texto):
    """Telefone guardado só com dígitos. Brasil: DDD + número (10 ou 11 dígitos), sem o +55.

    Outro país: "+" + código do país + número (padrão internacional E.164: 8 a 15 dígitos), ex.: "+351912345678".
    Assim os telefones brasileiros já cadastrados continuam iguais.

    Aceita a máscara do site ("+55 (11) 91234-5678"): tira espaços, parênteses e hífen.
    Qualquer letra ou outro símbolo é recusado. No Brasil, celular (11 dígitos) começa com 9 depois do DDD;
    fixo (10 dígitos) começa com 2 a 5. DDD de 11 a 99, sem zero.
    """
    if not isinstance(texto, str) or not texto.strip():
        raise ValueError("Campo obrigatório ou inválido: telefone.")
    valor = texto.strip()
    if valor.startswith("+") and not valor.startswith("+55"):
        if re.search(r"[^\d\s().-]", valor[1:]):
            raise ValueError(MSG_TELEFONE_EXTERIOR)
        digitos = re.sub(r"\D", "", valor[1:])
        if not re.fullmatch(r"[1-9]\d{7,14}", digitos):
            raise ValueError(MSG_TELEFONE_EXTERIOR)
        return "+" + digitos
    if valor.startswith("+55"):
        valor = valor[3:]
    if re.search(r"[^\d\s().-]", valor):
        raise ValueError(MSG_TELEFONE)
    digitos = re.sub(r"\D", "", valor)
    if len(digitos) in (12, 13) and digitos.startswith("55"):
        digitos = digitos[2:]  # 55 colado no começo, sem o "+"
    if not re.fullmatch(r"[1-9][1-9](?:9\d{8}|[2-5]\d{7})", digitos):
        raise ValueError(MSG_TELEFONE)
    return digitos


def normalizar_crn(texto):
    """Devolve o CRN no formato padrão (ex.: CRN-3/12345) ou levanta ValueError."""
    correspondencia = _CRN_RE.fullmatch(str(texto).strip().upper())
    if not correspondencia:
        raise ValueError("CRN em formato inválido. Use, por exemplo, CRN-3/12345.")
    regiao, numero, sufixo = correspondencia.groups()
    return f"CRN-{int(regiao)}/{numero}" + (f"-{sufixo}" if sufixo else "")


def validar_perfil_profissional(data):
    """Devolve (tipo_profissional, crn) a partir do corpo do cadastro.

    Estudante não tem CRN (devolve None). Nutricionista precisa informar o CRN.
    Se tipo_profissional não vier no corpo, assume "nutricionista" (compatível com o cadastro antigo).
    """
    tipo = data.get("tipo_profissional", "nutricionista")
    if tipo not in PERFIS_PROFISSIONAIS:
        raise ValueError("Informe se você é estudante ou nutricionista.")
    if tipo == "estudante":
        return tipo, None

    crn = data.get("crn")
    if not isinstance(crn, str) or not crn.strip():
        raise ValueError("Informe o CRN para se cadastrar como nutricionista.")
    return tipo, normalizar_crn(crn)
