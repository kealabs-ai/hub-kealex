from datetime import datetime


def utcnow() -> datetime:
    """Hora UTC naive (padrão do banco). Testes substituem esta função para controlar o relógio."""
    return datetime.utcnow()
