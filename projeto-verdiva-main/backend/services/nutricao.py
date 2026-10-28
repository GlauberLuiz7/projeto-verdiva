"""Cálculo nutricional a partir da base de alimentos (valores por 100 g em alimento_nutriente).

Usado pelo plano alimentar e pelo registro de refeições: cada item tem uma quantidade em gramas
ou em medidas caseiras, que é convertida em gramas antes do cálculo.
"""

from decimal import Decimal

from extensions import db
from models import AlimentoNutriente, MedidaCaseira, Nutriente

# Nutriente da base -> chave usada nas respostas (e nas colunas de resumo_nutricional_refeicao).
RESUMO = {
    "Energia": "calorias",
    "Proteína": "proteinas_g",
    "Carboidrato": "carboidratos_g",
    "Lipídeos": "gorduras_g",
    "Fibra alimentar": "fibras_g",
}
UNIDADES = ("g", "medida")


def resumo_por_100g(ids_alimentos):
    """{id_alimento: {chave_resumo: valor por 100 g}} com os nutrientes de RESUMO disponíveis."""
    ids = list({int(i) for i in ids_alimentos})
    if not ids:
        return {}
    linhas = (
        db.session.query(AlimentoNutriente.id_alimento, Nutriente.nome_nutriente, AlimentoNutriente.quantidade)
        .join(Nutriente, Nutriente.id_nutriente == AlimentoNutriente.id_nutriente)
        .filter(AlimentoNutriente.id_alimento.in_(ids), Nutriente.nome_nutriente.in_(list(RESUMO)))
        .all()
    )
    valores = {i: {} for i in ids}
    for id_alimento, nome, quantidade in linhas:
        if quantidade is not None:
            valores[id_alimento][RESUMO[nome]] = float(quantidade)
    return valores


def gramas(quantidade, unidade, medida):
    """Converte a quantidade do item em gramas. `medida` é a MedidaCaseira (ou None, se unidade 'g')."""
    quantidade = float(quantidade)
    if unidade == "medida":
        return quantidade * float(medida.quantidade_g) if medida else None
    return quantidade


def nutrientes_do_item(por_100g, peso_g):
    if peso_g is None:
        return {chave: None for chave in RESUMO.values()}
    return {chave: round(por_100g[chave] * peso_g / 100, 2) if chave in por_100g else None for chave in RESUMO.values()}


def somar(lista_de_nutrientes):
    """Soma dicts de nutrientes; valores ausentes (None) são ignorados na soma."""
    total = {chave: 0.0 for chave in RESUMO.values()}
    for nutrientes in lista_de_nutrientes:
        for chave, valor in nutrientes.items():
            if valor is not None:
                total[chave] += valor
    return {chave: round(valor, 2) for chave, valor in total.items()}


def medidas_por_id(ids):
    ids = [i for i in set(ids) if i]
    return {m.id_medida_caseira: m for m in MedidaCaseira.query.filter(MedidaCaseira.id_medida_caseira.in_(ids))} if ids else {}


def validar_quantidade(item, medidas_do_alimento):
    """Valida {quantidade, unidade_medida, id_medida_caseira} de um item. Devolve (quantidade, unidade, id_medida).

    `medidas_do_alimento`: ids das medidas caseiras cadastradas para o alimento do item.
    """
    unidade = item.get("unidade_medida") or "g"
    if unidade not in UNIDADES:
        raise ValueError("unidade_medida deve ser 'g' ou 'medida'.")
    try:
        quantidade = Decimal(str(item.get("quantidade")).replace(",", "."))
    except Exception as exc:  # noqa: BLE001 - qualquer valor não numérico
        raise ValueError("Informe a quantidade do alimento.") from exc
    if not quantidade.is_finite() or quantidade <= 0 or quantidade > 5000:
        raise ValueError("A quantidade deve ser maior que zero (até 5000).")
    id_medida = item.get("id_medida_caseira")
    if unidade == "medida":
        if isinstance(id_medida, bool) or not isinstance(id_medida, int) or id_medida not in medidas_do_alimento:
            raise ValueError("Escolha uma medida caseira cadastrada para este alimento.")
    else:
        id_medida = None
    return quantidade.quantize(Decimal("0.01")), unidade, id_medida
