#!/usr/bin/env python3
"""
Script de teste para validar endpoints de processos com fases
"""
import requests
import json
from datetime import datetime

BASE_URL = "http://localhost:8000"
TOKEN = "seu-token-jwt-aqui"  # Substituir com token real

headers = {
    "Authorization": f"Bearer {TOKEN}",
    "Content-Type": "application/json"
}

def test_create_processo():
    """Testa criaÃ§Ã£o de processo com fases padrÃ£o"""
    print("\n=== Teste 1: Criar Processo ===")
    payload = {
        "numero": "0001234-56.2024.8.26.0100",
        "titulo": "AÃ§Ã£o Civil - Teste",
        "descricao": "Processo de teste para validar fases",
        "clienteId": "cliente-uuid-aqui",
        "vara": "1Âª Vara CÃ­vel",
        "tribunal": "TJSP"
    }
    
    response = requests.post(
        f"{BASE_URL}/k1/lex/processos",
        json=payload,
        headers=headers
    )
    
    print(f"Status: {response.status_code}")
    data = response.json()
    
    if response.status_code == 201:
        print("âœ… Processo criado com sucesso!")
        print("   - Process created")
        print(f"   - Fases criadas: {len(data.get('fases', []))}")
        print(f"   - Fase atual: {data.get('faseAtual', 0)}")
        return data['id']
    else:
        print("âŒ Erro ao criar processo")
        return None

def test_list_processos():
    """Testa listagem de processos com fases"""
    print("\n=== Teste 2: Listar Processos ===")
    response = requests.get(
        f"{BASE_URL}/k1/lex/processos",
        headers=headers
    )
    
    print(f"Status: {response.status_code}")
    data = response.json()
    
    if response.status_code == 200:
        print(f"âœ… {len(data)} processo(s) encontrado(s)")
        for p in data[:1]:  # Mostrar apenas o primeiro
            print(f"\n   Processo: {p['numero']}")
            print(f"   Fases: {len(p.get('fases', []))}")
            for i, fase in enumerate(p.get('fases', [])):
                print(f"     {i+1}. {fase['label']} - Status: {fase['status']}")
    else:
        print("âŒ Erro ao listar processos")
    
    return data[0]['id'] if data else None

def test_avancar_fase(processo_id):
    """Testa avanÃ§o de fase"""
    print(f"\n=== Teste 3: AvanÃ§ar Fase ===")
    print(f"Processo ID: {processo_id}")
    
    payload = {
        "id": processo_id,
        "novaFase": 1
    }
    
    response = requests.post(
        f"{BASE_URL}/k1/lex/processos/avancar-fase",
        json=payload,
        headers=headers
    )
    
    print(f"Status: {response.status_code}")
    data = response.json()
    
    if response.status_code == 200:
        print("âœ… Fase avanÃ§ada com sucesso!")
        print(f"   - Fase atual: {data.get('faseAtual', 0)}")
        print(f"   - Fases:")
        for i, fase in enumerate(data.get('fases', [])):
            status_icon = "âœ“" if fase['status'] == 'concluida' else "â—" if fase['status'] == 'ativa' else "â—‹"
            print(f"     {status_icon} {fase['label']} - {fase['status']}")
    else:
        print("âŒ Erro ao avanÃ§ar fase")

def test_get_processo(processo_id):
    """Testa obtenÃ§Ã£o de processo especÃ­fico"""
    print(f"\n=== Teste 4: Obter Processo ===")
    
    payload = {"id": processo_id}
    
    response = requests.post(
        f"{BASE_URL}/k1/lex/processos/get",
        json=payload,
        headers=headers
    )
    
    print(f"Status: {response.status_code}")
    data = response.json()
    
    if response.status_code == 200:
        print("âœ… Processo obtido com sucesso!")
        print(f"   - NÃºmero: {data['numero']}")
        print(f"   - TÃ­tulo: {data['titulo']}")
        print(f"   - Fase atual: {data.get('faseAtual', 0)}")
        print(f"   - Total de fases: {len(data.get('fases', []))}")
    else:
        print("âŒ Erro ao obter processo")

def main():
    print("=" * 60)
    print("TESTES DE ENDPOINTS - PROCESSOS COM FASES")
    print("=" * 60)
    
    # Teste 1: Criar processo
    processo_id = test_create_processo()
    
    if processo_id:
        # Teste 2: Listar processos
        test_list_processos()
        
        # Teste 3: Obter processo especÃ­fico
        test_get_processo(processo_id)
        
        # Teste 4: AvanÃ§ar fase
        test_avancar_fase(processo_id)
        
        # Teste 5: AvanÃ§ar novamente
        print(f"\n=== Teste 5: AvanÃ§ar Fase Novamente ===")
        test_avancar_fase(processo_id)
    
    print("\n" + "=" * 60)
    print("TESTES CONCLUÃDOS")
    print("=" * 60)

if __name__ == "__main__":
    main()
