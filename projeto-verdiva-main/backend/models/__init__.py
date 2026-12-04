"""Modelos mapeados às tabelas já existentes no MySQL."""

from models.alimento import Alimento, AlimentoNutriente, AlimentoPreparo, FonteAlimento, MedidaCaseira, Nutriente
from models.analise_foto import AlimentoIdentificado, AnaliseFotoRefeicao
from models.anamnese import CAMPOS_ANAMNESE, AnamneseNutricional
from models.bloqueio_login import BloqueioLogin
from models.avaliacao import LIMITES_AVALIACAO, LIMITES_MEDIDA, AvaliacaoNutricional, MedidaCorporal
from models.cliente import Cliente
from models.consentimento import Consentimento
from models.cpf_registro import CpfRegistro
from models.foto_perfil import FotoPerfil
from models.foto_refeicao import FotoRefeicao
from models.meta_hidratacao import META_AGUA_MAXIMA, META_AGUA_MINIMA, MetaHidratacao
from models.nutricionista import Nutricionista
from models.plano import METAS_PLANO, STATUS_PLANO, HistoricoPlanoAlimentar, ItemPlanoAlimentar, MetaNutricionalPlano, PlanoAlimentar
from models.recuperacao_senha import CodigoRecuperacaoSenha
from models.verificacao_cadastro import CodigoVerificacaoCadastro
from models.refeicao import HistoricoAlimentar, ItemRefeicao, Refeicao, ResumoNutricionalRefeicao
from models.vinculo import CodigoVinculoCliente
from models.ids_sequenciais import SequenciaId  # registra os IDs em sequência (sem os saltos do TiDB)

__all__ = [
    "Alimento",
    "AlimentoIdentificado",
    "AlimentoNutriente",
    "AlimentoPreparo",
    "AnaliseFotoRefeicao",
    "AnamneseNutricional",
    "AvaliacaoNutricional",
    "BloqueioLogin",
    "CAMPOS_ANAMNESE",
    "Cliente",
    "CodigoRecuperacaoSenha",
    "CodigoVerificacaoCadastro",
    "CodigoVinculoCliente",
    "Consentimento",
    "CpfRegistro",
    "FonteAlimento",
    "FotoPerfil",
    "FotoRefeicao",
    "HistoricoAlimentar",
    "HistoricoPlanoAlimentar",
    "ItemPlanoAlimentar",
    "METAS_PLANO",
    "MetaNutricionalPlano",
    "ItemRefeicao",
    "LIMITES_AVALIACAO",
    "LIMITES_MEDIDA",
    "MedidaCaseira",
    "MedidaCorporal",
    "META_AGUA_MAXIMA",
    "META_AGUA_MINIMA",
    "MetaHidratacao",
    "Nutricionista",
    "Nutriente",
    "PlanoAlimentar",
    "SequenciaId",
    "Refeicao",
    "ResumoNutricionalRefeicao",
    "STATUS_PLANO",
]
