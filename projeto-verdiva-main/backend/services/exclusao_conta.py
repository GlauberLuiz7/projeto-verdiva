"""Exclusão da própria conta (LGPD: direito de eliminação), pedida em "Meus dados".

Tudo é apagado explicitamente, dos "filhos" para o "pai", sem depender de ON DELETE CASCADE: no banco de
produção várias chaves estrangeiras são RESTRICT (ver o bug de "Apagar refeição" de 30/11). Quem chama faz
o commit; se algo falhar, @tratar_banco desfaz tudo e nada fica pela metade.

- Cliente: apaga a conta e todos os dados dele (refeições com foto e análise da IA, avaliações, anamneses,
  planos, meta de água, códigos, foto, consentimentos e o registro do CPF, que fica livre de novo).
- Profissional: só quando não há mais nada de clientes ligado a ele (ver motivo_para_manter_profissional).
  Os registros que ele fez são o histórico de saúde dos clientes e não podem sumir com a conta dele.
"""

from models import (
    Alimento,
    AlimentoIdentificado,
    AlimentoNutriente,
    AlimentoPreparo,
    AnaliseFotoRefeicao,
    AnamneseNutricional,
    AvaliacaoNutricional,
    Cliente,
    CodigoRecuperacaoSenha,
    CodigoVerificacaoCadastro,
    CodigoVinculoCliente,
    Consentimento,
    CpfRegistro,
    FotoPerfil,
    FotoRefeicao,
    HistoricoAlimentar,
    HistoricoPlanoAlimentar,
    ItemPlanoAlimentar,
    ItemRefeicao,
    MedidaCaseira,
    MedidaCorporal,
    MetaHidratacao,
    MetaNutricionalPlano,
    PlanoAlimentar,
    Refeicao,
    ResumoNutricionalRefeicao,
)
from extensions import db

CONFIRMACAO = "EXCLUIR"


def _apagar(modelo, *filtros):
    modelo.query.filter(*filtros).delete(synchronize_session=False)


def _dados_da_conta(tipo, id_usuario, email):
    """Registros ligados à conta por tipo + id (sem chave estrangeira) e pelo e-mail."""
    _apagar(FotoPerfil, FotoPerfil.tipo_usuario == tipo, FotoPerfil.id_usuario == id_usuario)
    _apagar(Consentimento, Consentimento.tipo_usuario == tipo, Consentimento.id_usuario == id_usuario)
    _apagar(CodigoRecuperacaoSenha, CodigoRecuperacaoSenha.tipo_usuario == tipo, CodigoRecuperacaoSenha.id_usuario == id_usuario)
    _apagar(CodigoVerificacaoCadastro, CodigoVerificacaoCadastro.tipo_usuario == tipo,
            CodigoVerificacaoCadastro.email == email)
    _apagar(CpfRegistro, CpfRegistro.tipo_usuario == tipo, CpfRegistro.id_usuario == id_usuario)


def apagar_cliente(cliente):
    id_cliente = cliente.id_cliente
    refeicoes = [r.id_refeicao for r in Refeicao.query.filter_by(id_cliente=id_cliente)]
    if refeicoes:
        analises = [a.id_analise for a in AnaliseFotoRefeicao.query.filter(AnaliseFotoRefeicao.id_refeicao.in_(refeicoes))]
        if analises:
            _apagar(AlimentoIdentificado, AlimentoIdentificado.id_analise.in_(analises))
            _apagar(AnaliseFotoRefeicao, AnaliseFotoRefeicao.id_analise.in_(analises))
        _apagar(FotoRefeicao, FotoRefeicao.id_refeicao.in_(refeicoes))
        _apagar(ItemRefeicao, ItemRefeicao.id_refeicao.in_(refeicoes))
        _apagar(ResumoNutricionalRefeicao, ResumoNutricionalRefeicao.id_refeicao.in_(refeicoes))
        _apagar(Refeicao, Refeicao.id_refeicao.in_(refeicoes))
    _apagar(HistoricoAlimentar, HistoricoAlimentar.id_cliente == id_cliente)

    avaliacoes = [a.id_avaliacao for a in AvaliacaoNutricional.query.filter_by(id_cliente=id_cliente)]
    if avaliacoes:
        _apagar(MedidaCorporal, MedidaCorporal.id_avaliacao.in_(avaliacoes))
        _apagar(AvaliacaoNutricional, AvaliacaoNutricional.id_avaliacao.in_(avaliacoes))
    _apagar(AnamneseNutricional, AnamneseNutricional.id_cliente == id_cliente)

    planos = [p.id_plano for p in PlanoAlimentar.query.filter_by(id_cliente=id_cliente)]
    if planos:
        _apagar(ItemPlanoAlimentar, ItemPlanoAlimentar.id_plano.in_(planos))
        _apagar(MetaNutricionalPlano, MetaNutricionalPlano.id_plano.in_(planos))
        _apagar(HistoricoPlanoAlimentar, HistoricoPlanoAlimentar.id_plano.in_(planos))
        _apagar(PlanoAlimentar, PlanoAlimentar.id_plano.in_(planos))

    _apagar(MetaHidratacao, MetaHidratacao.id_cliente == id_cliente)
    _apagar(CodigoVinculoCliente, CodigoVinculoCliente.id_cliente == id_cliente)
    _dados_da_conta("cliente", id_cliente, cliente.email)
    db.session.delete(cliente)


def _alimentos_proprios(id_nutricionista):
    return [a.id_alimento for a in Alimento.query.filter_by(id_nutricionista=id_nutricionista)]


def motivo_para_manter_profissional(nutricionista):
    """Mensagem dizendo por que a conta do profissional ainda não pode ser excluída, ou None se pode."""
    id_nutri = nutricionista.id_nutricionista
    if Cliente.query.filter_by(id_nutricionista=id_nutri).first():
        return ("Você ainda tem clientes vinculados. Para excluir a conta, os clientes precisam ser "
                "desvinculados antes (cada cliente pode remover o vínculo no painel dele).")
    registros = (
        PlanoAlimentar.query.filter_by(id_nutricionista=id_nutri).first()
        or HistoricoPlanoAlimentar.query.filter_by(id_nutricionista=id_nutri).first()
        or AvaliacaoNutricional.query.filter_by(id_nutricionista=id_nutri).first()
        or AnamneseNutricional.query.filter_by(id_nutricionista=id_nutri).first()
    )
    proprios = _alimentos_proprios(id_nutri)
    if not registros and proprios:
        registros = (
            ItemRefeicao.query.filter(ItemRefeicao.id_alimento.in_(proprios)).first()
            or ItemPlanoAlimentar.query.filter(ItemPlanoAlimentar.id_alimento.in_(proprios)).first()
            or AlimentoIdentificado.query.filter(AlimentoIdentificado.id_alimento.in_(proprios)).first()
        )
    if registros:
        return ("Há planos, avaliações, anamneses ou alimentos seus no histórico de clientes que você já "
                "atendeu. Esses registros fazem parte do acompanhamento deles e não podem ser apagados junto "
                "com a sua conta. Para excluir a conta, peça pelo contato da Política de Privacidade.")
    return None


def apagar_profissional(nutricionista):
    """Apaga a conta do profissional. Chame só depois de motivo_para_manter_profissional() devolver None."""
    id_nutri = nutricionista.id_nutricionista
    proprios = _alimentos_proprios(id_nutri)
    if proprios:  # não usados por ninguém (conferido antes)
        _apagar(MedidaCaseira, MedidaCaseira.id_alimento.in_(proprios))
        _apagar(AlimentoNutriente, AlimentoNutriente.id_alimento.in_(proprios))
        _apagar(AlimentoPreparo, AlimentoPreparo.id_alimento.in_(proprios))
        _apagar(Alimento, Alimento.id_alimento.in_(proprios))
    # Medidas caseiras dele em alimentos da TACO: as sem uso são apagadas; as usadas em plano/refeição antigos
    # ficam sem autor só para esses registros continuarem exibidos (ninguém mais as vê nem usa).
    medidas = [m.id_medida_caseira for m in MedidaCaseira.query.filter_by(id_nutricionista=id_nutri)]
    if medidas:
        em_uso = {i for (i,) in db.session.query(ItemRefeicao.id_medida_caseira).filter(ItemRefeicao.id_medida_caseira.in_(medidas))}
        em_uso |= {i for (i,) in db.session.query(ItemPlanoAlimentar.id_medida_caseira).filter(ItemPlanoAlimentar.id_medida_caseira.in_(medidas))}
        sem_uso = [m for m in medidas if m not in em_uso]
        if sem_uso:
            _apagar(MedidaCaseira, MedidaCaseira.id_medida_caseira.in_(sem_uso))
        if em_uso:
            MedidaCaseira.query.filter(MedidaCaseira.id_medida_caseira.in_(em_uso)).update(
                {"id_nutricionista": None}, synchronize_session=False)
    _apagar(CodigoVinculoCliente, CodigoVinculoCliente.id_nutricionista == id_nutri)
    _dados_da_conta("nutricionista", id_nutri, nutricionista.email)
    db.session.delete(nutricionista)
