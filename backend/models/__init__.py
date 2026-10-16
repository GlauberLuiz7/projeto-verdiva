"""Modelos de autenticação mapeados às tabelas já existentes no MySQL."""

from models.cliente import Cliente
from models.nutricionista import Nutricionista

__all__ = ["Cliente", "Nutricionista"]
