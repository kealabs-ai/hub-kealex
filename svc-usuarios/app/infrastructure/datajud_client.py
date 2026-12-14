"""Cliente da API pública do DataJud (CNJ).

Sem acesso a banco de dados: a chave e o número chegam como argumentos, e o log nunca registra a chave,
a URL com credenciais ou o corpo da resposta.
"""
import json
import logging
import socket
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from fastapi import HTTPException

logger = logging.getLogger(__name__)

DATAJUD_BASE_URL = "https://api-publica.datajud.cnj.jus.br"
# A consulta pode levar até ~1 minuto. Deve ficar abaixo do proxy_read_timeout do gateway (100 s).
DATAJUD_TIMEOUT_SECONDS = 60
# Uma única nova tentativa, só para falhas rápidas e transitórias (5xx e erro de conexão).
# Timeout não é repetido: dobraria a espera do usuário.
DATAJUD_MAX_ATTEMPTS = 2
DATAJUD_RETRY_DELAY_SECONDS = 2


def _is_timeout(exc: BaseException) -> bool:
    if isinstance(exc, (TimeoutError, socket.timeout)):
        return True
    return isinstance(exc, URLError) and isinstance(exc.reason, (TimeoutError, socket.timeout))


def consultar_datajud(alias: str, api_key: str, numero: str) -> dict:
    url = f"{DATAJUD_BASE_URL}/api_publica_{alias}/_search"
    body = json.dumps({"query": {"match": {"numeroProcesso": numero}}, "size": 1}).encode("utf-8")

    for attempt in range(1, DATAJUD_MAX_ATTEMPTS + 1):
        request = Request(
            url,
            data=body,
            headers={"Authorization": f"APIKey {api_key}", "Content-Type": "application/json"},
            method="POST",
        )
        is_last_attempt = attempt == DATAJUD_MAX_ATTEMPTS
        try:
            with urlopen(request, timeout=DATAJUD_TIMEOUT_SECONDS) as response:
                return json.loads(response.read().decode("utf-8"))
        except HTTPError as exc:
            if exc.code in (401, 403):
                logger.warning("DataJud recusou a chave pública (HTTP %s) alias=%s", exc.code, alias)
                raise HTTPException(502, "O DataJud recusou a chave pública. Confira a chave cadastrada no Perfil.") from exc
            if exc.code == 429:
                logger.warning("DataJud limitou as consultas (HTTP 429) alias=%s", alias)
                raise HTTPException(503, "O DataJud está recebendo muitas consultas. Tente novamente em instantes.") from exc
            if exc.code >= 500 and not is_last_attempt:
                logger.info("DataJud HTTP %s; nova tentativa alias=%s", exc.code, alias)
                time.sleep(DATAJUD_RETRY_DELAY_SECONDS)
                continue
            logger.warning("DataJud respondeu com erro HTTP %s alias=%s tentativa=%s", exc.code, alias, attempt)
            raise HTTPException(502, f"O DataJud respondeu com erro ({exc.code}). Tente novamente em instantes.") from exc
        except (URLError, TimeoutError, socket.timeout) as exc:
            if _is_timeout(exc):
                logger.warning("DataJud não respondeu em %ss alias=%s", DATAJUD_TIMEOUT_SECONDS, alias)
                raise HTTPException(502, "O DataJud demorou para responder. Tente novamente em instantes.") from exc
            if not is_last_attempt:
                logger.info("Falha de conexão com o DataJud (%s); nova tentativa alias=%s", type(exc).__name__, alias)
                time.sleep(DATAJUD_RETRY_DELAY_SECONDS)
                continue
            logger.warning("Falha de conexão com o DataJud (%s) alias=%s tentativa=%s", type(exc).__name__, alias, attempt)
            raise HTTPException(502, "Não foi possível conectar ao DataJud no momento. Tente novamente em instantes.") from exc
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            logger.warning("DataJud retornou corpo inválido alias=%s", alias)
            raise HTTPException(502, "O DataJud retornou uma resposta inválida.") from exc

    # Inalcançável: o laço sempre retorna ou lança.
    raise HTTPException(502, "Não foi possível consultar o DataJud no momento. Tente novamente em instantes.")
