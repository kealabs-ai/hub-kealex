#!/usr/bin/env python3
"""
Script de diagnÃ³stico para verificar o status do servidor Kealex
"""

import requests
import json
import os
from urllib.parse import urlparse

def test_url(url, description):
    print(f"\n[TESTE] {description}")
    print(f"URL: {url}")
    print("-" * 50)
    
    try:
        response = requests.get(url, timeout=10)
        print(f"Status: {response.status_code}")
        print(f"Content-Type: {response.headers.get('Content-Type', '')}")
        
        # Tentar parsear como JSON
        try:
            data = response.json()
            print("Response fields:", ", ".join(sorted(data.keys())) if isinstance(data, dict) else type(data).__name__)
        except:
            print(f"Response body omitted; bytes={len(response.content)}")
            
    except requests.exceptions.ConnectionError:
        print("[ERRO] Erro de conexao - servidor nao esta respondendo")
    except requests.exceptions.Timeout:
        print("[TIMEOUT] Timeout - servidor demorou para responder")
    except Exception as e:
        print(f"[ERRO] Request failed type={type(e).__name__}")

def test_login(base_url):
    print(f"\n[LOGIN] TESTANDO LOGIN")
    print("-" * 50)
    
    login_url = f"{base_url}/v1/lex/auth/login"
    login_data = {
        "email": os.getenv("KEALEX_LOGIN_EMAIL"),
        "senha": os.getenv("KEALEX_LOGIN_PASSWORD")
    }
    if not all(login_data.values()):
        print("[AVISO] Configure KEALEX_LOGIN_EMAIL e KEALEX_LOGIN_PASSWORD para testar o login.")
        return
    
    try:
        response = requests.post(
            login_url, 
            json=login_data, 
            headers={"Content-Type": "application/json"},
            timeout=10
        )
        
        print(f"URL: {login_url}")
        print(f"Status: {response.status_code}")
        print(f"Content-Type: {response.headers.get('Content-Type', '')}")
        
        try:
            data = response.json()
            print("Response fields:", ", ".join(sorted(data.keys())) if isinstance(data, dict) else type(data).__name__)
        except:
            print(f"Response body omitted; bytes={len(response.content)}")
            
    except Exception as e:
        print(f"[ERRO] Login request failed type={type(e).__name__}")

def main():
    print("DIAGNOSTICO DO SERVIDOR KEALEX")
    print("=" * 60)
    
    # URLs para testar
    base_url = "https://srv1023256.hstgr.cloud"
    
    # Teste 1: Raiz do servidor
    test_url(base_url, "Testando raiz do servidor")
    
    # Teste 2: Endpoint antigo (sem v1/lex)
    test_url(f"{base_url}/auth/login", "Testando endpoint antigo /auth/login")
    
    # Teste 3: Novo endpoint
    test_url(f"{base_url}/v1/lex/auth/login", "Testando novo endpoint /v1/lex/auth/login")
    
    # Teste 4: Verificar se Ã© FastAPI
    test_url(f"{base_url}/docs", "Testando documentaÃ§Ã£o FastAPI (/docs)")
    test_url(f"{base_url}/openapi.json", "Testando OpenAPI schema")
    
    # Teste 5: Outros endpoints possÃ­veis
    test_url(f"{base_url}/health", "Testando health check")
    test_url(f"{base_url}/status", "Testando status")
    test_url(f"{base_url}/api", "Testando /api")
    test_url(f"{base_url}/v1", "Testando /v1")
    
    # Teste 6: Login
    test_login(base_url)
    
    print(f"\n[RESUMO] RESUMO DO DIAGNOSTICO")
    print("=" * 60)
    print("1. Verifique se o docker-compose estÃ¡ rodando")
    print("2. Verifique se o nginx estÃ¡ configurado corretamente")
    print("3. Verifique se os serviÃ§os FastAPI estÃ£o funcionando")
    print("4. O erro 'Route POST:/api/errors/not-found' sugere outro framework")
    print("5. Pode haver um proxy reverso ou load balancer na frente")

if __name__ == "__main__":
    main()
