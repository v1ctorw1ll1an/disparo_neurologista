import json
import time
import requests
from datetime import datetime
from pathlib import Path
from dotenv import load_dotenv
import os

# Carregar variáveis de ambiente
load_dotenv()

# Configurações
CHAT_API_URL = os.getenv('WHATSAPP_CHAT_API_URL')
TEMPLATE_ID = os.getenv('WHATSAPP_TEMPLATE_ID')
SENDER_NUMBER = os.getenv('WHATSAPP_DEFAULT_STATIC_SENDER_NUMBER')
TOKEN = os.getenv('WHATSAPP_DEFAULT_STATIC_TOUS_TOKEN')
INTERVAL_SECONDS = int(os.getenv('TIMER_INTERVAL_SECONDS', 40))

# Configurações do script
CONTATOS_FILE = 'db/contatos.json'
LOG_FILE = 'log/envios.log'
LIMITE_POR_VEZ = 50  # Quantos contatos enviar por execução


def log(mensagem):
    """Registra mensagem com timestamp"""
    timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    msg_completa = f"[{timestamp}] {mensagem}"
    print(msg_completa)
    
    # Salva no arquivo de log
    Path(LOG_FILE).parent.mkdir(parents=True, exist_ok=True)
    with open(LOG_FILE, 'a', encoding='utf-8') as f:
        f.write(msg_completa + '\n')


def carregar_contatos():
    """Carrega contatos do arquivo JSON"""
    try:
        with open(CONTATOS_FILE, 'r', encoding='utf-8') as f:
            return json.load(f)
    except FileNotFoundError:
        log(f"ERRO: Arquivo {CONTATOS_FILE} não encontrado")
        return []


def salvar_contatos(contatos):
    """Salva contatos de volta no arquivo JSON"""
    with open(CONTATOS_FILE, 'w', encoding='utf-8') as f:
        json.dump(contatos, f, indent=2, ensure_ascii=False)


def selecionar_contatos_pendentes(contatos, limite):
    """Seleciona contatos que ainda não foram enviados"""
    selecionados = []
    indices = []
    
    for i, contato in enumerate(contatos):
        if not contato.get('enviado', False) and len(selecionados) < limite:
            selecionados.append(contato)
            indices.append(i)
    
    return selecionados, indices


def enviar_mensagem(telefone):
    """Envia mensagem via API da TousChat"""
    url = f"{CHAT_API_URL}/message/send-sync"
    
    headers = {
        'Authorization': f'Bearer {TOKEN}',
        'Content-Type': 'application/json'
    }
    
    payload = {
        'from': SENDER_NUMBER,
        'to': telefone,
        'options': {
            'hiddenSession': True
        },
        'body': {
            'templateId': TEMPLATE_ID
        }
    }
    
    try:
        response = requests.post(url, json=payload, headers=headers, timeout=30)
        response.raise_for_status()
        return True, response.json()
    except requests.exceptions.RequestException as e:
        return False, str(e)


def processar_envios():
    """Processa o envio de mensagens"""
    log("=== Iniciando envio de mensagens ===")
    log(f"Limite por execução: {LIMITE_POR_VEZ} contatos")
    log(f"Intervalo entre envios: {INTERVAL_SECONDS} segundos")
    
    # Carregar contatos
    contatos = carregar_contatos()
    if not contatos:
        log("Nenhum contato encontrado")
        return
    
    # Selecionar pendentes
    pendentes, indices = selecionar_contatos_pendentes(contatos, LIMITE_POR_VEZ)
    
    if not pendentes:
        log("Nenhum contato pendente para enviar")
        return
    
    log(f"Encontrados {len(pendentes)} contatos para processar")
    
    # Processar envios
    enviados = 0
    for i, (contato, idx) in enumerate(zip(pendentes, indices)):
        telefone = contato['Telefone']
        
        log(f"Enviando para {telefone}...")
        sucesso, resposta = enviar_mensagem(telefone)
        
        if sucesso:
            contatos[idx]['enviado'] = True
            enviados += 1
            log(f"✓ Sucesso: {telefone}")
            log(f"  Resposta: {resposta}")
        else:
            log(f"✗ Erro ao enviar para {telefone}: {resposta}")
        
        # Aguardar antes do próximo (exceto no último)
        if i < len(pendentes) - 1:
            log(f"Aguardando {INTERVAL_SECONDS} segundos...")
            time.sleep(INTERVAL_SECONDS)
    
    # Salvar atualizações
    salvar_contatos(contatos)
    
    log(f"=== Processamento concluído ===")
    log(f"Total enviado: {enviados}/{len(pendentes)}")


if __name__ == "__main__":
    try:
        processar_envios()
    except KeyboardInterrupt:
        log("\n=== Script interrompido pelo usuário ===")
    except Exception as e:
        log(f"ERRO CRÍTICO: {e}")
        raise