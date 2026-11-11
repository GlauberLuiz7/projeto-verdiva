"""Registro global de CPFs: garante, no próprio banco, um CPF por pessoa (cliente OU profissional).

As tabelas cliente e nutricionista têm CPF único cada uma, mas nada impedia o mesmo CPF nas duas.
Uma consulta antes de inserir não basta (dois cadastros simultâneos passariam). Aqui o CPF é a
chave primária: o segundo INSERT com o mesmo CPF falha com IntegrityError, mesmo em concorrência.
"""

from extensions import db


class CpfRegistro(db.Model):
    __tablename__ = "cpf_registro"

    cpf = db.Column(db.String(11), primary_key=True)
    tipo_usuario = db.Column(db.String(13), nullable=False)  # 'cliente' | 'nutricionista'
    id_usuario = db.Column(db.Integer, nullable=False)

    __table_args__ = (db.UniqueConstraint("tipo_usuario", "id_usuario", name="uq_cpf_registro_usuario"),)
