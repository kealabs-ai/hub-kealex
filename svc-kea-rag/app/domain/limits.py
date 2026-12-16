"""Limites do serviço RAG. Alterar um limite muda custo, latência e conteúdo indexável.

Tamanho do trecho e sobreposição ficam em app/core/config.py (variáveis de ambiente).
"""

MAX_TITLE_CHARS = 255
MAX_CONTENT_CHARS = 200_000
MAX_QUERY_CHARS = 2_000
DEFAULT_LIST_LIMIT = 50
MAX_LIST_LIMIT = 100
DEFAULT_RESULTS = 5
MAX_RESULTS = 20
# Documentos do escopo considerados em cada busca (os mais recentes). Acima disso, o filtro por arquivo fica grande demais.
MAX_SCOPE_DOCUMENTS = 1000
