#!/usr/bin/env python3
"""
WiFi Speed Tester - Testa velocidade de todas as redes Wi-Fi a cada 5 minutos
Sincroniza dados com GitHub via JSON
"""

import subprocess
import json
import time
import os
import sys
from datetime import datetime
from pathlib import Path
import re
import requests

# ============= CONFIGURAÇÕES =============
REPO_PATH = r"C:\Users\SEUUSUARIO\wifi-speed-monitor"  # ALTERE PARA SEU REPOSITÓRIO
JSON_FILE = os.path.join(REPO_PATH, "network_data.json")
TEST_INTERVAL = 300  # 5 minutos em segundos
MAX_HISTORY = 288  # 24 horas de testes (288 testes a cada 5min)

# ============= FUNÇÕES AUXILIARES =============

def get_wifi_networks():
    """Obtém lista de redes Wi-Fi disponíveis no Windows"""
    try:
        result = subprocess.run(
            ['netsh', 'wlan', 'show', 'network'],
            capture_output=True,
            text=True,
            encoding='utf-8'
        )
        
        networks = []
        for line in result.stdout.split('\n'):
            if 'SSID' in line and ':' in line:
                ssid = line.split(':', 1)[1].strip()
                if ssid and ssid not in networks:
                    networks.append(ssid)
        
        return networks
    except Exception as e:
        print(f"❌ Erro ao obter redes: {e}")
        return []

def get_current_wifi():
    """Obtém o SSID da rede Wi-Fi atualmente conectada"""
    try:
        result = subprocess.run(
            ['netsh', 'wlan', 'show', 'interfaces'],
            capture_output=True,
            text=True,
            encoding='utf-8'
        )
        
        for line in result.stdout.split('\n'):
            if 'SSID' in line and ':' in line:
                ssid = line.split(':', 1)[1].strip()
                if ssid:
                    return ssid
        return None
    except Exception as e:
        print(f"❌ Erro ao obter Wi-Fi atual: {e}")
        return None

def test_speed_via_ping():
    """Testa latência via ping para 8.8.8.8 (Google DNS)"""
    try:
        result = subprocess.run(
            ['ping', '-n', '4', '8.8.8.8'],
            capture_output=True,
            text=True,
            timeout=10
        )
        
        # Extrai tempo médio
        match = re.search(r'Média = (\d+)ms', result.stdout)
        if match:
            return float(match.group(1))
        return None
    except Exception as e:
        print(f"⚠️  Erro no teste de ping: {e}")
        return None

def test_speed_via_download(url="https://www.google.com", timeout=5):
    """Testa velocidade de download baixando um arquivo pequeno"""
    try:
        start_time = time.time()
        response = requests.get(url, timeout=timeout, stream=True)
        elapsed = time.time() - start_time
        
        # Calcula velocidade em Mbps (tamanho em bits / tempo em segundos / 1,000,000)
        size_bits = len(response.content) * 8
        speed_mbps = (size_bits / elapsed) / 1_000_000
        
        return speed_mbps
    except Exception as e:
        print(f"⚠️  Erro no teste de download: {e}")
        return None

def test_speed_fast():
    """Teste rápido de velocidade usando múltiplas métricas"""
    print("🔍 Testando velocidade da rede...")
    
    current_network = get_current_wifi()
    if not current_network:
        print("⚠️  Não conectado a nenhuma rede Wi-Fi")
        return None
    
    print(f"  📡 Rede atual: {current_network}")
    
    # Teste 1: Ping
    print("  ⏱️  Medindo latência...")
    latency = test_speed_via_ping()
    
    # Teste 2: Download
    print("  📥 Medindo velocidade...")
    download_speed = test_speed_via_download()
    
    if latency is None or download_speed is None:
        print("❌ Testes falharam")
        return None
    
    result = {
        "network": current_network,
        "timestamp": datetime.now().isoformat(),
        "latency_ms": round(latency, 2),
        "download_mbps": round(download_speed, 2)
    }
    
    print(f"  ✅ Latência: {latency:.2f}ms | Download: {download_speed:.2f} Mbps")
    return result

def load_data():
    """Carrega dados existentes do JSON"""
    if os.path.exists(JSON_FILE):
        try:
            with open(JSON_FILE, 'r', encoding='utf-8') as f:
                return json.load(f)
        except:
            return {"tests": []}
    return {"tests": []}

def save_data(data):
    """Salva dados em JSON"""
    try:
        os.makedirs(REPO_PATH, exist_ok=True)
        with open(JSON_FILE, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        print(f"✅ Dados salvos em {JSON_FILE}")
        return True
    except Exception as e:
        print(f"❌ Erro ao salvar dados: {e}")
        return False

def git_commit_and_push():
    """Faz commit e push dos dados para o GitHub"""
    try:
        print("\n📤 Sincronizando com GitHub...")
        
        os.chdir(REPO_PATH)
        
        # Add
        subprocess.run(['git', 'add', 'network_data.json'], check=True)
        
        # Commit
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        subprocess.run(
            ['git', 'commit', '-m', f'Speed test update: {timestamp}'],
            capture_output=True
        )
        
        # Push
        subprocess.run(['git', 'push'], check=True)
        print("✅ Sincronizado com GitHub")
        return True
    except subprocess.CalledProcessError as e:
        print(f"⚠️  Git sincronização falhou: {e}")
        return False
    except Exception as e:
        print(f"❌ Erro na sincronização: {e}")
        return False

def cleanup_old_data(data):
    """Mantém apenas os últimos MAX_HISTORY testes"""
    if len(data["tests"]) > MAX_HISTORY:
        data["tests"] = data["tests"][-MAX_HISTORY:]
    return data

# ============= MAIN LOOP =============

def main():
    print("=" * 60)
    print("🚀 WiFi Speed Monitor - Iniciado")
    print(f"📁 Repositório: {REPO_PATH}")
    print(f"⏱️  Intervalo: {TEST_INTERVAL}s ({TEST_INTERVAL/60:.1f} minutos)")
    print("=" * 60)
    
    # Verifica se repositório existe
    if not os.path.exists(REPO_PATH):
        print(f"\n❌ Erro: Repositório não encontrado em {REPO_PATH}")
        print("📝 Configure o caminho correto no script!")
        sys.exit(1)
    
    # Loop principal
    try:
        iteration = 0
        while True:
            iteration += 1
            print(f"\n[{datetime.now().strftime('%H:%M:%S')}] Teste #{iteration}")
            
            # Testa velocidade
            result = test_speed_fast()
            
            if result:
                # Carrega dados existentes
                data = load_data()
                
                # Adiciona novo teste
                data["tests"].append(result)
                data["last_update"] = datetime.now().isoformat()
                
                # Limpa dados antigos
                data = cleanup_old_data(data)
                
                # Salva localmente
                save_data(data)
                
                # Sincroniza com GitHub
                git_commit_and_push()
            
            # Aguarda próximo teste
            print(f"⏳ Próximo teste em {TEST_INTERVAL}s...")
            time.sleep(TEST_INTERVAL)
    
    except KeyboardInterrupt:
        print("\n\n⛔ Interrompido pelo usuário")
        sys.exit(0)
    except Exception as e:
        print(f"\n❌ Erro fatal: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()
