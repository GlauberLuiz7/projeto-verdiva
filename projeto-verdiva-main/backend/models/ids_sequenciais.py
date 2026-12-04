"""IDs em sequência (1, 2, 3…) escolhidos pela aplicação, sem os saltos do TiDB.

Por quê: no TiDB Cloud Starter o banco desliga quando fica parado e, ao religar, descarta os IDs que
tinha reservado. Mesmo com AUTO_ID_CACHE=1 o AUTO_INCREMENT pula de 4000 em 4000 (124002, 128002…).
Aqui, antes de gravar um registro novo, a aplicação usa o maior ID da tabela + 1.

- Vale para toda tabela com chave primária inteira única que não é chave estrangeira (cliente, plano,
  refeição…). Tabelas cuja chave é a de outra (foto_refeicao, meta do plano…) ficam como estão.
- Gravações simultâneas na mesma tabela fazem fila: no MySQL/TiDB a conexão pega uma trava com nome
  (GET_LOCK 'verdiva_id_<tabela>') antes de ler o maior ID e só a solta quando volta ao pool, depois do
  commit ou rollback. A leitura usa FOR UPDATE para enxergar o que outra gravação acabou de confirmar.
  Sem fila (só FOR UPDATE), o MySQL dava deadlock em 4 de 10 cadastros simultâneos.
- Se a trava não vier em 15 s, a gravação falha (erro do banco → 503) em vez de arriscar número repetido.
  E, se mesmo assim um número repetir, a chave primária recusa: nada é gravado errado.
- Vários registros da mesma tabela na mesma gravação recebem números seguidos (contador da sessão).
- Um ID já preenchido pelo código é respeitado. Inserts em massa (Core, ex.: importar_taco) não passam aqui.
"""

from sqlalchemy import Integer, event, select, text
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session, object_session
from sqlalchemy.pool import Pool

from extensions import db

_CHAVE_CACHE = "_proximos_ids"
_CHAVE_TRAVAS = "verdiva_travas_id"  # em connection.info: travas que esta conexão segura
ESPERA_TRAVA_S = 15


def _travar_tabela(connection, tabela):
    """Fila por tabela (MySQL/TiDB): uma gravação de cada vez escolhe o próximo número."""
    travas = connection.info.setdefault(_CHAVE_TRAVAS, set())
    if tabela in travas:
        return
    obtida = connection.execute(text("SELECT GET_LOCK(:nome, :espera)"),
                                {"nome": f"verdiva_id_{tabela}", "espera": ESPERA_TRAVA_S}).scalar()
    if obtida != 1:
        raise OperationalError("GET_LOCK", {}, Exception(f"Fila de IDs ocupada: {tabela}"))
    travas.add(tabela)


def coluna_sequencial(mapper):
    """Coluna da chave primária que recebe o próximo número, ou None se a tabela não se encaixa."""
    chave = list(mapper.local_table.primary_key.columns)
    if len(chave) != 1:
        return None
    coluna = chave[0]
    if coluna.foreign_keys or not isinstance(coluna.type, Integer):
        return None
    return coluna


@event.listens_for(db.Model, "before_insert", propagate=True)
def _preencher_proximo_id(mapper, connection, alvo):
    coluna = coluna_sequencial(mapper)
    if coluna is None:
        return
    atributo = mapper.get_property_by_column(coluna).key
    if getattr(alvo, atributo) is not None:
        return
    sessao = object_session(alvo)
    cache = sessao.info.setdefault(_CHAVE_CACHE, {}) if sessao is not None else {}
    tabela = coluna.table.name
    if tabela not in cache:
        consulta = select(coluna).order_by(coluna.desc()).limit(1)
        if connection.dialect.name == "mysql":
            _travar_tabela(connection, tabela)
            consulta = consulta.with_for_update()
        cache[tabela] = connection.execute(consulta).scalar() or 0
    cache[tabela] += 1
    setattr(alvo, atributo, cache[tabela])


@event.listens_for(Session, "before_flush")
def _limpar_contador(sessao, contexto, instancias):
    """Cada gravação consulta de novo o maior ID (outra pessoa pode ter gravado no meio tempo)."""
    sessao.info.pop(_CHAVE_CACHE, None)


@event.listens_for(Pool, "checkin")
def _soltar_travas(conexao_dbapi, registro):
    """A conexão voltou ao pool (gravação terminou): solta as travas de ID que ela pegou."""
    if conexao_dbapi is None or not registro.info.pop(_CHAVE_TRAVAS, None):
        return
    cursor = conexao_dbapi.cursor()
    try:
        cursor.execute("SELECT RELEASE_ALL_LOCKS()")
    finally:
        cursor.close()
