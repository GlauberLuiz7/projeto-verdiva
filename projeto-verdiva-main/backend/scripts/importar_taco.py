"""Importa a TACO (4ª edição, NEPA/UNICAMP) para fonte_alimento, alimento, nutriente e alimento_nutriente.

Uso (com a venv ativa, dentro de backend/):

    python scripts/importar_taco.py

Pode rodar de novo sem duplicar nada: alimentos são identificados pelo número TACO e os valores
de nutrientes desses alimentos são regravados. Alimentos cadastrados por profissionais não são tocados.
Os dados ficam em backend/dados/taco (veja o LEIA-ME de lá para a citação da fonte).
"""

import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sqlalchemy import delete, insert  # noqa: E402

from app import create_app  # noqa: E402
from extensions import db  # noqa: E402
from models import Alimento, AlimentoNutriente, FonteAlimento, Nutriente  # noqa: E402

PASTA = Path(__file__).resolve().parent.parent / "dados" / "taco"
FONTE = dict(
    nome_fonte="TACO",
    versao="4ª edição revisada e ampliada (2011)",
    url_origem="http://www.nepa.unicamp.br/taco/tabela.php",
)

# (arquivo, coluna no CSV, nome do nutriente, unidade, categoria). Valores por 100 g de alimento.
NUTRIENTES = [
    ("nutrients.csv", "kcal", "Energia", "kcal", "Energia"),
    ("nutrients.csv", "kJ", "Energia (kJ)", "kJ", "Energia"),
    ("nutrients.csv", "protein", "Proteína", "g", "Macronutrientes"),
    ("nutrients.csv", "carbohydrates", "Carboidrato", "g", "Macronutrientes"),
    ("nutrients.csv", "lipids", "Lipídeos", "g", "Macronutrientes"),
    ("nutrients.csv", "dietaryFiber", "Fibra alimentar", "g", "Macronutrientes"),
    ("nutrients.csv", "cholesterol", "Colesterol", "mg", "Macronutrientes"),
    ("nutrients.csv", "moisture", "Umidade", "%", "Outros"),
    ("nutrients.csv", "ash", "Cinzas", "g", "Outros"),
    ("nutrients.csv", "calcium", "Cálcio", "mg", "Minerais"),
    ("nutrients.csv", "magnesium", "Magnésio", "mg", "Minerais"),
    ("nutrients.csv", "manganese", "Manganês", "mg", "Minerais"),
    ("nutrients.csv", "phosphorus", "Fósforo", "mg", "Minerais"),
    ("nutrients.csv", "iron", "Ferro", "mg", "Minerais"),
    ("nutrients.csv", "sodium", "Sódio", "mg", "Minerais"),
    ("nutrients.csv", "potassium", "Potássio", "mg", "Minerais"),
    ("nutrients.csv", "copper", "Cobre", "mg", "Minerais"),
    ("nutrients.csv", "zinc", "Zinco", "mg", "Minerais"),
    ("nutrients.csv", "retinol", "Retinol", "µg", "Vitaminas"),
    ("nutrients.csv", "re", "Vitamina A (RE)", "µg", "Vitaminas"),
    ("nutrients.csv", "rae", "Vitamina A (RAE)", "µg", "Vitaminas"),
    ("nutrients.csv", "thiamin", "Tiamina (B1)", "mg", "Vitaminas"),
    ("nutrients.csv", "riboflavin", "Riboflavina (B2)", "mg", "Vitaminas"),
    ("nutrients.csv", "pyridoxine", "Piridoxina (B6)", "mg", "Vitaminas"),
    ("nutrients.csv", "niacin", "Niacina (B3)", "mg", "Vitaminas"),
    ("nutrients.csv", "vitaminC", "Vitamina C", "mg", "Vitaminas"),
    ("fatty-acids.csv", "saturated", "Ácidos graxos saturados", "g", "Ácidos graxos"),
    ("fatty-acids.csv", "monounsaturated", "Ácidos graxos monoinsaturados", "g", "Ácidos graxos"),
    ("fatty-acids.csv", "polyunsaturated", "Ácidos graxos poli-insaturados", "g", "Ácidos graxos"),
    *[
        ("fatty-acids.csv", coluna, f"AG {coluna}", "g", "Ácidos graxos")
        for coluna in ("12:0", "14:0", "16:0", "18:0", "20:0", "22:0", "24:0", "14:1", "16:1", "18:1", "20:1",
                       "18:2n6", "18:3n3", "20:4", "20:5", "22:5", "22:6")
    ],
    ("fatty-acids.csv", "18:1t", "AG 18:1t (trans)", "g", "Ácidos graxos"),
    ("fatty-acids.csv", "18:2t", "AG 18:2t (trans)", "g", "Ácidos graxos"),
    *[
        ("amino-acids.csv", coluna, nome, "g", "Aminoácidos")
        for coluna, nome in (
            ("tryptophan", "Triptofano"), ("threonine", "Treonina"), ("isoleucine", "Isoleucina"),
            ("leucine", "Leucina"), ("lysine", "Lisina"), ("methionine", "Metionina"), ("cystine", "Cistina"),
            ("phenylalanine", "Fenilalanina"), ("tyrosine", "Tirosina"), ("valine", "Valina"),
            ("arginine", "Arginina"), ("histidine", "Histidina"), ("alanine", "Alanina"),
            ("asparticAcid", "Ácido aspártico"), ("glutamicAcid", "Ácido glutâmico"), ("glycine", "Glicina"),
            ("proline", "Prolina"), ("serine", "Serina"),
        )
    ],
]

# Último trecho do nome TACO que descreve o preparo (ex.: "Arroz, integral, cozido" -> "cozido").
PALAVRAS_PREPARO = (
    "cru", "crua", "cozid", "frit", "grelhad", "assad", "refogad", "torrad", "desidratad", "conserva",
    "ensopad", "braseado", "à milanesa", "empanad", "fervid", "cozimento", "congelad", "pasteurizad",
)


def ler_csv(nome):
    with open(PASTA / nome, encoding="utf-8", newline="") as arquivo:
        return list(csv.DictReader(arquivo))


def estado_preparo(nome):
    if "," not in nome:
        return None
    ultimo = nome.rsplit(",", 1)[1].strip()
    return ultimo[:100] if any(p in ultimo.lower() for p in PALAVRAS_PREPARO) else None


def numero(texto):
    texto = (texto or "").strip()
    return float(texto) if texto else None


def importar():
    categorias = {linha["id"]: linha["name"] for linha in ler_csv("categories.csv")}
    alimentos_csv = ler_csv("food.csv")
    valores = {arquivo: {linha["foodId"]: linha for linha in ler_csv(arquivo)}
               for arquivo in {n[0] for n in NUTRIENTES}}

    fonte = FonteAlimento.query.filter_by(nome_fonte=FONTE["nome_fonte"], versao=FONTE["versao"]).first()
    if fonte is None:
        fonte = FonteAlimento(**FONTE)
        db.session.add(fonte)
        db.session.flush()

    ids_nutriente = {}
    for _, coluna, nome, unidade, categoria in NUTRIENTES:
        nutriente = Nutriente.query.filter_by(nome_nutriente=nome).first()
        if nutriente is None:
            nutriente = Nutriente(nome_nutriente=nome, unidade_medida=unidade, categoria=categoria)
            db.session.add(nutriente)
            db.session.flush()
        ids_nutriente[nome] = nutriente.id_nutriente

    existentes = {a.codigo_fonte: a for a in Alimento.query.filter_by(id_fonte=fonte.id_fonte)}
    novos = atualizados = 0
    for linha in alimentos_csv:
        campos = dict(
            tipo_alimento=categorias[linha["categoryId"]][:50],
            nome_alimento=linha["name"].strip()[:150],
            estado_preparo=estado_preparo(linha["name"]),
        )
        alimento = existentes.get(linha["id"])
        if alimento is None:
            alimento = Alimento(id_fonte=fonte.id_fonte, codigo_fonte=linha["id"], **campos)
            db.session.add(alimento)
            existentes[linha["id"]] = alimento
            novos += 1
        else:
            for chave, valor in campos.items():
                setattr(alimento, chave, valor)
            atualizados += 1
    db.session.flush()

    # Regrava os valores dos alimentos da TACO (só deles) a partir dos CSVs.
    ids_taco = [a.id_alimento for a in existentes.values()]
    db.session.execute(delete(AlimentoNutriente).where(AlimentoNutriente.id_alimento.in_(ids_taco)))
    linhas = []
    for codigo, alimento in existentes.items():
        for arquivo, coluna, nome, _, _ in NUTRIENTES:
            valor = numero(valores[arquivo].get(codigo, {}).get(coluna))
            if valor is not None:  # vazio = não analisado: não grava linha
                linhas.append(dict(id_alimento=alimento.id_alimento, id_nutriente=ids_nutriente[nome],
                                   quantidade=valor, base_quantidade_g=100))
    for inicio in range(0, len(linhas), 2000):
        db.session.execute(insert(AlimentoNutriente), linhas[inicio:inicio + 2000])
    db.session.commit()
    print(f"TACO importada: {novos} alimento(s) novo(s), {atualizados} atualizado(s), "
          f"{len(ids_nutriente)} nutrientes, {len(linhas)} valores de nutrientes.")


if __name__ == "__main__":
    with create_app().app_context():
        importar()
