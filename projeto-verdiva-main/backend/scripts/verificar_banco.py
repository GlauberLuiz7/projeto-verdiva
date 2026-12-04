"""Confere, SOMENTE LENDO, se o MySQL do seu .env é compatível com o que o código espera.

Uso (venv ativa, dentro da pasta backend/):

    python scripts/verificar_banco.py

Verifica: conexão, tabelas e colunas dos models, colunas NOT NULL que o código não
preenche (fariam o INSERT falhar), crn aceitando NULL e único, e as FKs para alimento.
Não cria, altera nem apaga nada. Código de saída: 0 = tudo certo, 1 = há pendências.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import inspect, text  # noqa: E402

import models  # noqa: E402,F401  (importar registra as tabelas em db.metadata)
from app import create_app  # noqa: E402
from extensions import db  # noqa: E402

# (tabela, coluna, tabela referenciada) que o schema atual deve ter como FK.
FKS_ESPERADAS = (
    ("alimento_nutriente", "id_alimento", "alimento"),
    ("item_plano_alimentar", "id_alimento", "alimento"),
    ("item_refeicao", "id_alimento", "alimento"),
    ("alimento_identificado", "id_alimento", "alimento"),
)
TOTAL_TABELAS_ESPERADO = 31


def main():
    try:
        app = create_app()
    except RuntimeError as erro:  # configuração ausente no .env
        print(f"[ERRO] {erro}")
        return 1

    problemas = []

    with app.app_context():
        try:
            with db.engine.connect() as conexao:
                banco, versao = conexao.execute(text("SELECT DATABASE(), VERSION()")).one()
        except Exception as erro:  # driver, senha, host, banco inexistente...
            print(f"[ERRO] Não consegui conectar ao MySQL: {erro}")
            print("Confira DB_HOST, DB_PORT, DB_NAME, DB_USER e DB_PASSWORD no .env e se o MySQL está ligado.")
            return 1

        print(f"[OK] Conectado ao banco '{banco}' (MySQL {versao}).")
        inspetor = inspect(db.engine)
        no_banco = set(inspetor.get_table_names())
        aviso_total = "" if len(no_banco) == TOTAL_TABELAS_ESPERADO else f" (esperado: {TOTAL_TABELAS_ESPERADO})"
        print(f"[INFO] O banco tem {len(no_banco)} tabelas{aviso_total}.\n")

        # 1) Cada model: tabela existe, colunas existem e nada obrigatório fica sem valor.
        for tabela in db.metadata.sorted_tables:
            nome = tabela.name
            if nome not in no_banco:
                print(f"[FALTA] tabela `{nome}` não existe.")
                problemas.append(f"tabela {nome}")
                continue

            colunas_banco = {c["name"]: c for c in inspetor.get_columns(nome)}
            esperadas = {c.name for c in tabela.columns}

            faltando = sorted(esperadas - set(colunas_banco))
            sem_valor = sorted(
                n
                for n, c in colunas_banco.items()
                if n not in esperadas
                and not c["nullable"]
                and c.get("default") is None
                and c.get("autoincrement") not in (True, "auto")
            )

            if not faltando and not sem_valor:
                print(f"[OK] `{nome}`: as {len(esperadas)} colunas do código existem.")
                continue
            if faltando:
                print(f"[FALTA] `{nome}`: coluna(s) ausente(s): {', '.join(faltando)}")
                problemas.append(f"{nome}: colunas ausentes {faltando}")
            if sem_valor:
                print(
                    f"[ATENÇÃO] `{nome}`: coluna(s) NOT NULL sem valor padrão que o código não preenche "
                    f"({', '.join(sem_valor)}): todo INSERT vai falhar."
                )
                problemas.append(f"{nome}: NOT NULL não preenchida {sem_valor}")

        # 1b) Estudante não tem CRN: a coluna crn precisa aceitar NULL.
        if "nutricionista" in no_banco:
            crn = next((c for c in inspetor.get_columns("nutricionista") if c["name"] == "crn"), None)
            if crn is not None and not crn["nullable"]:
                print("[FALTA] `nutricionista`.crn ainda é NOT NULL: o cadastro de estudante (sem CRN) vai falhar.")
                problemas.append("nutricionista.crn deve aceitar NULL")
            tem_indice_unico = any(
                i.get("unique") and i.get("column_names") == ["crn"] for i in inspetor.get_indexes("nutricionista")
            ) or any(u.get("column_names") == ["crn"] for u in inspetor.get_unique_constraints("nutricionista"))
            if not tem_indice_unico:
                print("[FALTA] `nutricionista`.crn não é único: dois cadastros poderiam usar o mesmo CRN.")
                problemas.append("nutricionista.crn deve ser UNIQUE")

        # 2) Chaves estrangeiras para alimento.
        print()
        for tabela, coluna, referenciada in FKS_ESPERADAS:
            if tabela not in no_banco:
                print(f"[FALTA] FK {tabela}.{coluna}: a tabela `{tabela}` não existe.")
                problemas.append(f"FK {tabela}.{coluna} (tabela ausente)")
                continue
            tem_fk = any(
                fk["constrained_columns"] == [coluna] and fk["referred_table"] == referenciada
                for fk in inspetor.get_foreign_keys(tabela)
            )
            if tem_fk:
                print(f"[OK] FK {tabela}.{coluna} -> {referenciada}")
            else:
                print(f"[FALTA] FK {tabela}.{coluna} -> {referenciada}")
                problemas.append(f"FK {tabela}.{coluna}")

    print()
    if not problemas:
        print("TUDO CERTO: o banco é compatível com o código atual.")
        return 0

    print(f"{len(problemas)} pendência(s) encontrada(s).")
    print("Como resolver: reimporte backend/sql/verdiva.sql no Workbench (ATENÇÃO: ele apaga os dados")
    print("das tabelas; exporte antes o que quiser guardar). Depois execute este script de novo.")
    return 1


if __name__ == "__main__":
    sys.exit(main())
