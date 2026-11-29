"""Conexão com o MongoDB (tarefa 1).

Lê MONGO_URI e MONGO_DB das variáveis de ambiente (ou de um arquivo .env,
se python-dotenv estiver instalado) e devolve o banco pronto para uso.
"""
import os

from pymongo import MongoClient

try:  # .env é opcional
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:  # pragma: no cover
    pass

URI_PADRAO = "mongodb://localhost:27017"
BANCO_PADRAO = "aprendamais"

_cliente = None


def obter_cliente() -> MongoClient:
    """Devolve um MongoClient único (reaproveitado entre chamadas)."""
    global _cliente
    if _cliente is None:
        uri = os.getenv("MONGO_URI", URI_PADRAO)
        _cliente = MongoClient(uri, serverSelectionTimeoutMS=8000)
    return _cliente


def obter_banco():
    """Lê MONGO_URI e MONGO_DB, instancia o MongoClient e devolve o Database."""
    nome = os.getenv("MONGO_DB", BANCO_PADRAO)
    return obter_cliente()[nome]
