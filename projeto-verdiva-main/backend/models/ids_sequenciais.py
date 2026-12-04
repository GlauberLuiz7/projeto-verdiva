"""IDs em sequência (1, 2, 3…) escolhidos pela aplicação, sem os saltos do TiDB e sem reaproveitar números.

Por quê: no TiDB Cloud Starter o banco desliga quando fica parado e, ao religar, descarta os IDs que
tinha reservado. Mesmo com AUTO_ID_CACHE=1 o AUTO_INCREMENT pulava de 4000 em 4000 (124002, 128002…).

Como funciona:
- A tabela `sequencia_id` guarda, por tabela, o último número entregue. Ele **só cresce**: apagar o
  registro de maior ID não devolve o número (antes, com "maior ID + 1", uma conta nova herdava o ID,
  a foto e até o token da conta apagada).
- Antes de cada gravação (before_flush), os registros novos de cada tabela reservam um bloco de números
  de uma vez: ultimo_id = max(ultimo_id, maior ID da tabela) + quantidade. O "maior ID" cobre registros
  inseridos à mão (Navicat) e a primeira vez de cada tabela (a linha é criada na hora).
- No MySQL/TiDB a reserva é feita numa transação curta e **separada**, confirmada na hora. A trava da
  linha do contador dura milissegundos, e não o pedido inteiro (antes ela ficava presa durante o envio
  do e-mail). Se o pedido falhar depois, o número reservado fica sem uso (um buraco), nunca repetido.
- No SQLite dos testes a reserva usa a própria conexão do pedido (banco em memória, conexão única).
- Vale para toda tabela com chave primária inteira única que não é chave estrangeira (cliente, plano,
  refeição…). Um ID já preenchido pelo código é respeitado. Inserts em massa (Core, ex.: importar_taco)
  não passam aqui.
"""

from sqlalchemy import Integer, case, event, func, select
from sqlalchemy.dialects.mysql import insert as mysql_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.orm import Session

from extensions import db

_CHAVE_RESERVAS = "_ids_reservados"


class SequenciaId(db.Model):
    """Último ID entregue em cada tabela (só cresce)."""

    __tablename__ = "sequencia_id"

    tabela = db.Column(db.String(64), primary_key=True)
    ultimo_id = db.Column(db.BigInteger, nullable=False, default=0)


def coluna_sequencial(mapper):
    """Coluna da chave primária que recebe o próximo número, ou None se a tabela não se encaixa."""
    chave = list(mapper.local_table.primary_key.columns)
    if len(chave) != 1:
        return None
    coluna = chave[0]
    if coluna.foreign_keys or not isinstance(coluna.type, Integer):
        return None
    return coluna


def _reservar(conexao, coluna, quantidade):
    """Reserva `quantidade` números para a tabela da coluna e devolve o primeiro deles.

    Um único comando cria ou atualiza a linha do contador (INSERT ... ON DUPLICATE KEY UPDATE), que
    já pega a trava exclusiva da linha. Com INSERT IGNORE + UPDATE separados, o MySQL dava deadlock
    em 5 de 10 gravações simultâneas.
    """
    tabela = coluna.table.name
    contador = SequenciaId.__table__
    maior = int(conexao.execute(select(func.coalesce(func.max(coluna), 0))).scalar() or 0)
    novo_valor = case((contador.c.ultimo_id < maior, maior), else_=contador.c.ultimo_id) + quantidade
    if conexao.dialect.name == "sqlite":
        comando = sqlite_insert(contador).values(tabela=tabela, ultimo_id=maior + quantidade)
        comando = comando.on_conflict_do_update(index_elements=[contador.c.tabela], set_={"ultimo_id": novo_valor})
    else:
        comando = mysql_insert(contador).values(tabela=tabela, ultimo_id=maior + quantidade)
        comando = comando.on_duplicate_key_update(ultimo_id=novo_valor)
    conexao.execute(comando)
    ultimo = conexao.execute(select(contador.c.ultimo_id).where(contador.c.tabela == tabela)).scalar()
    return int(ultimo) - quantidade + 1


def _novos_sem_id(sessao):
    """{coluna: [objetos novos sem ID]} da sessão, por tabela sequencial."""
    grupos = {}
    for objeto in sessao.new:
        mapper = db.inspect(objeto).mapper
        coluna = coluna_sequencial(mapper)
        if coluna is None:
            continue
        atributo = mapper.get_property_by_column(coluna).key
        if getattr(objeto, atributo) is None:
            grupos.setdefault(coluna, []).append((objeto, atributo))
    for objetos in grupos.values():  # números na ordem em que os registros foram adicionados
        objetos.sort(key=lambda par: db.inspect(par[0]).insert_order)
    return grupos


@event.listens_for(Session, "before_flush")
def _preencher_ids(sessao, contexto, instancias):
    grupos = _novos_sem_id(sessao)
    if not grupos:
        return
    if sessao.get_bind().dialect.name == "sqlite":
        conexao = sessao.connection()
        for coluna, objetos in grupos.items():
            _atribuir(objetos, _reservar(conexao, coluna, len(objetos)))
        return
    # MySQL/TiDB: transação própria, confirmada já (a trava do contador não acompanha o pedido).
    with sessao.get_bind().connect() as conexao:
        for coluna, objetos in sorted(grupos.items(), key=lambda par: par[0].table.name):
            with conexao.begin():
                primeiro = _reservar(conexao, coluna, len(objetos))
            _atribuir(objetos, primeiro)


def _atribuir(objetos, primeiro):
    for deslocamento, (objeto, atributo) in enumerate(objetos):
        setattr(objeto, atributo, primeiro + deslocamento)
