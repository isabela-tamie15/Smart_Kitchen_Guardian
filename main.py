"""
Autor: Isabela Tamie Shihara
RGM: 11231203887
Disciplina: Internet das Coisas (IoT)
Profº: Alessandro Silva
"""

# Imports de Bibliotecas
import network
import time
from machine import Pin, ADC, SoftI2C
import dht
from umqtt.simple import MQTTClient
import urequests
import ssd1306
import ujson
import umail
import ntptime 
import socket
import gc

# Variáveis para Conexão WiFi
WIFI_SSID = "Wokwi-GUEST"
WIFI_SENHA = ""

# Variáveis para Conexão com o Broker HiveMQ 
MQTT_HOST = "broker.hivemq.com"
MQTT_PORTA = 1883
MQTT_CLIENT = "smart_kitchen_guardian"

# O identificador "isabela_tamie" torna o tópico MQTT único para evitar conflito no hivemq público
# Tópicos MQTT dos Sensores
TOP_TEMPERATURA = "isabela_tamie/cozinha/temperatura"
TOP_LUZ = "isabela_tamie/cozinha/luz"
TOP_GAS = "isabela_tamie/cozinha/gas"
TOP_PRESENCA = "isabela_tamie/cozinha/presenca"

# Tópicos MQTT do Status dos Atuadores
TOP_STATUS_LUZ = "isabela_tamie/cozinha/status/luz"
TOP_STATUS_EXAUSTOR = "isabela_tamie/cozinha/status/exaustor"
TOP_STATUS_ALARME = "isabela_tamie/cozinha/status/alarme"
TOP_STATUS_SIRENE = "isabela_tamie/cozinha/status/sirene"

# Tópicos MQTT dos Comandos recebidos do Node-Red/Dashboard (callback)
TOP_CMD_LUZ = "isabela_tamie/cozinha/cmd/luz"
TOP_CMD_EXAUSTOR = "isabela_tamie/cozinha/cmd/exaustor"
TOP_CMD_ALARME = "isabela_tamie/cozinha/cmd/alarme"
TOP_CMD_SIRENE = "isabela_tamie/cozinha/cmd/sirene"

# Tópicos dos Alertas Críticos (callback)
TOP_ALERTA_GAS = "isabela_tamie/cozinha/alerta/gas"
TOP_ALERTA_INVASOR = "isabela_tamie/cozinha/alerta/invasor"

# URL da planilha Smart_Kitchen_Guardian do Google Sheets 
GOOGLE_SCRIPT_URL = "https://script.google.com/macros/s/AKfycbzAAjQqfqJpVrViWGJY9VEh9F6PWGDHZBlj95oP3lgMje6V8n8DSlTF3GLdKZ03S4kZZQ/exec"

# Configuração Email
EMAIL_REMETENTE = "isabelatamie@gmail.com"
EMAIL_SENHA_APP = "yfkgibtorthmccla"
EMAIL_DESTINO = "isabelatamie@gmail.com"
#"alessandrohoras@umc.br"

# SENSORES (Coletam dados)
# Sensor de Temperatura DHT22
dht_sensor = dht.DHT22(Pin(4))

# Sensor de Luminosidade LDR
ldr = ADC(Pin(34))
ldr.atten(ADC.ATTN_11DB)

# Sensor de Gás MQ-5
gas_sensor = ADC(Pin(35))
gas_sensor.atten(ADC.ATTN_11DB)

# Sensor de Presença PIR
pir = Pin(18, Pin.IN)

# ATUADORES (Executam ação)
# Display OLED SSD1306
i2c = SoftI2C(scl=Pin(22), sda=Pin(21), freq=400000)
oled = ssd1306.SSD1306_I2C(128, 64, i2c)

# Relé da Iluminação
rele_luz = Pin(23, Pin.OUT)

# Relé do Exaustor
rele_exaustor = Pin(5, Pin.OUT)

# LED Azul (presença normal)
led_azul = Pin(16, Pin.OUT)

# LED Vermelho (alertas)
led_vermelho = Pin(17, Pin.OUT)

# Buzzer (alertas)
buzzer = Pin(15, Pin.OUT)

# BOTÕES
# Botão troca Telas OLED
botao_tela = Pin(19, Pin.IN, Pin.PULL_UP)

# Botão arma/desarma Alarme
botao_alarme = Pin(27, Pin.IN, Pin.PULL_UP)

# Controle Botão Telas
tela = 0
ultimo_clique = 0

# Controle Botão Alarme
ultimo_clique_alarme = 0

# Controle Manual do Sistema
controle_manual_luz = False
controle_manual_exaustor = False
alarme_armado = False

# Controle para evitar emails excessivos de alertas a cada leitura dos sensores
alerta_gas_enviado = False
alerta_invasao_enviado = False

# FUNÇÕES
# Botão Telas
# irq executa imediatamente o botão sem esperar o loop principal
def botao_tela_irq(pin):

    global tela, ultimo_clique

    agora = time.ticks_ms()

    if time.ticks_diff(agora, ultimo_clique) > 300:

        tela = (tela + 1) % 3
        ultimo_clique = agora

botao_tela.irq(trigger=Pin.IRQ_FALLING, handler=botao_tela_irq)

# Botão Alarme
# irq executa imediatamente o botão sem esperar o loop principal
def botao_alarme_irq(pin):

    global alarme_armado, ultimo_clique_alarme

    agora = time.ticks_ms()

    if time.ticks_diff(agora, ultimo_clique_alarme) > 500:

        alarme_armado = not alarme_armado

        print("Alarme:", alarme_armado)

        ultimo_clique_alarme = agora

botao_alarme.irq(trigger=Pin.IRQ_FALLING, handler=botao_alarme_irq)

# Conexão Wi-Fi
# ntptime.settime(): método que sincroniza data e hora após conectar no wifi
# útil para o email do alerta vir com a data do dia
def conectar_wifi():
    print("Conectando WiFi...")

    wifi = network.WLAN(network.STA_IF)
    wifi.active(True)
    wifi.connect(WIFI_SSID, WIFI_SENHA)

    while not wifi.isconnected():
        time.sleep(0.5)

    print("WiFi conectado!")

    ntptime.settime() 

# Callback é para ESP32 receber comandos do Node-RED (MQTT bidirecional)
def callback(topic, msg):

    # Variáveis globais dos botões do Dashboard
    global alarme_armado
    global controle_manual_luz 
    global controle_manual_exaustor

    t = topic.decode()
    m = msg.decode()

    # Liga/desliga Iluminação
    if t == TOP_CMD_LUZ:

        if m == "ON":

            controle_manual_luz = True
            rele_luz.on()

        else:

            controle_manual_luz = True
            rele_luz.off()
            
    # Liga/desliga Exaustor
    elif t == TOP_CMD_EXAUSTOR:

        if m == "ON":

            controle_manual_exaustor = True
            rele_exaustor.on()
            print("💨 Exaustor ligado via dashboard")

        else:

            controle_manual_exaustor = True
            rele_exaustor.off()
            print("💨 Exaustor desligado via dashboard")

    # Arma/desarma Alarme
    elif t == TOP_CMD_ALARME:

        if m == "ON":
            alarme_armado = True
            print("🚨 Alarme armado via dashboard")

        else:
            alarme_armado = False
            print("🚨 Alarme desarmado via dashboard")

    # Liga/desliga Sirene
    elif t == TOP_CMD_SIRENE:

        if m == "ON":
            buzzer.on()
            print("🔊 Sirene ligada via dashboard")

        else:
            buzzer.off()
            print("🔊 Sirene desligada via dashboard")

    else:
        print("📩 Comando desconhecido:", t, m)      

# Conexão MQTT
def conectar_mqtt():
    print("Conectando HiveMQ...")
    client = MQTTClient(MQTT_CLIENT, MQTT_HOST, port=MQTT_PORTA)

    # Callback MQTT (mensagem de retorno)
    client.set_callback(callback)
    client.connect()

    # ESP32 recebe comandos do Dashboard
    client.subscribe(TOP_CMD_LUZ)
    client.subscribe(TOP_CMD_EXAUSTOR)
    client.subscribe(TOP_CMD_ALARME)
    client.subscribe(TOP_CMD_SIRENE)

    print("HiveMQ conectado!")
    return client

# Lógica de Automação dos 4 Fluxos da Cozinha
def automacao():

    # Se detectar Presença Autorizada
    # Se controle manual estiver ativo no Dashboard, nem entra nesta automação da Luz
     
    if presenca and luz < 1000 and not alarme_armado:    

        led_azul.on()
        rele_luz.on()

    else:

        led_azul.off()

        if not alarme_armado:
            rele_luz.off()

    # Se detectar Presença de Invasores
    if presenca and alarme_armado:

        led_vermelho.on()
        buzzer.on()
        rele_luz.on()

    # Se detectar Temperatura Alta
    # Se controle manual estiver ativo no Dashboard, nem entra nesta automação do Exaustor
    if not controle_manual_exaustor:

        if temperatura > 30:

            rele_exaustor.on()

        else:

            rele_exaustor.off()

    # Se detectar Vazamento de Gás    
    if gas > 2000:

        led_vermelho.on()
        buzzer.on()
        rele_exaustor.on()

    # Desliga alerta apenas se não houver perigo
    if gas <= 2000 and not (presenca and alarme_armado):

        led_vermelho.off()
        buzzer.off()

# Exibição das 3 telas
def mostrar_tela():

    oled.fill(0)

    # Tela 1 - Sensores
    if tela == 0:

        oled.text("SENSORES", 0, 0)
        oled.text("DHT22 - Temp:{}C".format(temperatura), 0, 12)
        oled.text("LDR - Luz:{}".format(luz), 0, 24)
        oled.text("MQ5 - Gas:{}".format(gas), 0, 36)

        if presenca:
            oled.text("PIR - Movimento", 0, 52)
        else:
            oled.text("PIR - Parado", 0, 52)

    # Tela 2 - Atuadores
    elif tela == 1:

        oled.text("ATUADORES", 0, 0)

        if rele_luz.value():
            oled.text("Luz: ON", 0, 24)
        else:
            oled.text("Luz: OFF", 0, 24)

        if rele_exaustor.value():
            oled.text("Exaustor: ON", 0, 36)
        else:
            oled.text("Exaustor: OFF", 0, 36)

        if alarme_armado:
            oled.text("Alarme: ON", 0, 12)
        else:
            oled.text("Alarme: OFF", 0, 12)

        if buzzer.value():
            oled.text("Sirene: ON", 0, 52)
        else:
            oled.text("Sirene: OFF", 0, 52)

    # Tela 3 - Alertas
    elif tela == 2:

        oled.text("ALERTAS", 0, 0)

        # Vazamento de Gás
        if gas > 2000:

            oled.text("VAZAMENTO", 0, 20)
            oled.text("DE GAS!", 0, 36)

        # Invasão
        elif presenca and alarme_armado:

            oled.text("PRESENCA", 0, 20)
            oled.text("DE INVASOR!", 0, 36)

        # Sistema em condições normais
        else:

            oled.text("AMBIENTE", 0, 20)
            oled.text("SEGURO", 0, 36)

    oled.show() 

# Envia dados do momento do Alerta à planilha do Google Sheets
def enviar_google_sheets(alerta):

    # Variável da resposta HTTP
    resposta = None

    try:

        # Monta o dicionário com os dados atuais do sistema
        dados = {

            "temperatura": str(temperatura),
            "luz": str(luz),
            "gas": str(gas),
            "presenca": str(presenca),

            "status_luz": "ON" if rele_luz.value() else "OFF",

            "status_exaustor": "ON" if rele_exaustor.value() else "OFF",

            "status_alarme": "ON" if alarme_armado else "OFF",

            "status_sirene": "ON" if buzzer.value() else "OFF",

            "alerta": str(alerta)
        }

        # Envia os dados para o Google Apps Script usando HTTP POST
        resposta = urequests.post(

            GOOGLE_SCRIPT_URL,

            data=ujson.dumps(dados),

            headers={
                "Content-Type": "application/json"
            },
            timeout=5    
        )

        # Status 200 significa envio realizado com sucesso
        if resposta.status_code == 200:

            if alerta == "REGISTRO PERIODICO":

                print("Dados enviados ao Google Sheets!")
                print("REGISTRO PERIODICO")
                print("--------------------------------------------")

            else:

                print("Alerta enviado ao Google Sheets!")
                print(alerta)
                print("--------------------------------------------")

        else:

            print("Erro ao enviar ao Google Sheets!")
            print("--------------------------------------------")

    except Exception as erro:

        # Captura erros de conexão ou envio
        print("Erro Sheets:", erro)

    finally:

        # Fecha a conexão HTTP para liberar memória do ESP32
        if resposta:
            resposta.close()

# Envia dados do momento do Alerta por email automatizado
def enviar_email(alerta):

    try:

        # Gera automaticamente a data atual
        data_alerta = "{:02d}/{:02d}/{:04d}".format(
            time.localtime()[2],
            time.localtime()[1],
            time.localtime()[0]
        )

        smtp = umail.SMTP('smtp.gmail.com', 465, ssl=True)

        smtp.login(EMAIL_REMETENTE, EMAIL_SENHA_APP)

        smtp.to(EMAIL_DESTINO)

        smtp.write(
            "From: Smart Kitchen Guardian <{}>\n".format(EMAIL_REMETENTE)
        )

        smtp.write(
            "Subject: {} - SMART KITCHEN GUARDIAN\n\n".format(alerta)
        )

        corpo = """
--------------------------------------        
======= SMART KITCHEN GUARDIAN =======
---Sistema de Automação Residencial---
--------------------------------------

ALERTA CRÍTICO DETECTADO

Data: {}

Tipo de Alerta:
{}

--------------------------------------------------
LEITURA DOS SENSORES
--------------------------------------------------
• Temperatura: {} °C
• Luminosidade: {}
• Nível de Gás: {}
• Presença Detectada: {}

--------------------------------------------------
AÇÕES AUTOMÁTICAS EXECUTADAS
--------------------------------------------------
• Sirene acionada
• Sistema de alerta ativado
• Monitoramento remoto em execução
• Registro enviado ao Google Sheets

--------------------------------------------------
STATUS DOS ATUADORES
--------------------------------------------------
• Luz: {}
• Exaustor: {}
• Alarme: {}
• Sirene: {}

--------------------------------------------------
OBSERVAÇÃO
--------------------------------------------------
O ESP32 identificou uma situação de risco
na cozinha e executou automaticamente os
mecanismos de segurança definidos no sistema.

--------------------------------------------------        
--Relatório automático do SMART KITCHEN GUARDIAN-- 
--------------------------------------------------
""".format(

            data_alerta,
            alerta,

            temperatura,
            luz,
            gas,
            presenca_texto,

            "ON" if rele_luz.value() else "OFF",
            "ON" if rele_exaustor.value() else "OFF",
            "ON" if alarme_armado else "OFF",
            "ON" if buzzer.value() else "OFF"
        )

        smtp.write(corpo)

        smtp.send()

        smtp.quit()

        print("Alerta enviado por Email!")
        print(alerta)
        print("--------------------------------------------")

    except Exception as erro:

        print("Erro no Email:", erro)

# Gera o layout da página web embarcada no ESP32 para monitoramento e controle dos atuadores
def pagina_web():

    html = f"""
    <!DOCTYPE html>
    <html>
    <head>
        <title>Smart Kitchen Guardian</title>
        <meta charset="UTF-8">

        <style>

            body {{
                font-family: Arial;
                background: #f4f4f4;
                text-align: center;
                padding: 20px;
            }}

            h1 {{
                color: #333;
            }}

            .card {{
                background: white;
                padding: 20px;
                margin: 20px auto;
                width: 300px;
                border-radius: 10px;
                box-shadow: 0px 0px 10px gray;
            }}

            button {{
                width: 120px;
                padding: 10px;
                margin: 5px;
                border: none;
                border-radius: 5px;
                font-size: 16px;
                cursor: pointer;
            }}

            .on {{
                background: green;
                color: white;
            }}

            .off {{
                background: red;
                color: white;
            }}

        </style>
    </head>

    <body>

        <h1>SMART KITCHEN GUARDIAN</h1>

        <div class="card">

            <h3>Sensores</h3>

            <p>Temperatura: {temperatura} °C</p>
            <p>Luz: {luz}</p>
            <p>Gas: {gas}</p> 
            <p>Presenca: {presenca_texto}</p>

        </div>

        <div class="card">

            <h3>Controle da Luz</h3>

            <a href="/luz/on">
                <button class="on">Ligar</button>
            </a>

            <a href="/luz/off">
                <button class="off">Desligar</button>
            </a>

        </div>

        <div class="card">

            <h3>Controle do Exaustor</h3>

            <a href="/exaustor/on">
                <button class="on">Ligar</button>
            </a>

            <a href="/exaustor/off">
                <button class="off">Desligar</button>
            </a>

        </div>

        <div class="card">

            <h3>Controle do Alarme</h3>

            <a href="/alarme/on">
                <button class="on">Armar</button>
            </a>

            <a href="/alarme/off">
                <button class="off">Desarmar</button>
            </a>

        </div>

        <div class="card">

            <h3>Controle da Sirene</h3>

            <a href="/sirene/on">
                <button class="on">Ligar</button>
            </a>

            <a href="/sirene/off">
                <button class="off">Desligar</button>
            </a>

        </div>

    </body>
    </html>
    """

    return html

# Gerencia a comunicação HTTP entre o navegador e o ESP32
def servidor_web():

    global alarme_armado

    try:

        conn, addr = servidor.accept()

        request = conn.recv(1024)
        request = request.decode('utf-8')

        # Controle Luz
        if '/luz/on' in request:
            rele_luz.on()

        if '/luz/off' in request:
            rele_luz.off()

        # Controle Exaustor
        if '/exaustor/on' in request:
            rele_exaustor.on()

        if '/exaustor/off' in request:
            rele_exaustor.off()

        # Controle Alarme
        if '/alarme/on' in request:
            alarme_armado = True

        if '/alarme/off' in request:
            alarme_armado = False

        # Controle Sirene
        if '/sirene/on' in request:
            buzzer.on()

        if '/sirene/off' in request:
            buzzer.off()    

        response = pagina_web()

        conn.send('HTTP/1.1 200 OK\n')
        conn.send('Content-Type: text/html\n')
        conn.send('Connection: close\n\n')

        conn.send(response)

        conn.close()

    # Ignora erro normal do socket quando não há conexão web no momento
    except OSError:
        pass

# Liga todas as Conexões (wifi, mqtt e servidor web) para Inicializar o Sistema IoT
# Variável global deve ser dentro da função, para sinalizar que pode ser chamada em todo o código
def iniciar_sistema():

    global mqtt, servidor, ultimo_registro

    print("\nLigando o sistema...")
    conectar_wifi()
    mqtt = conectar_mqtt()

    # Inicia contagem do registro periódico após sincronizar horário  
    ultimo_registro = time.time()

    # Servidor Web ESP32
    addr = socket.getaddrinfo('0.0.0.0', 80)[0][-1]

    servidor = socket.socket()
    servidor.bind(addr)
    servidor.listen(1)
    servidor.setblocking(False)

    print("Servidor Web ativo!")
    print("Acesse o Painel de Controle no navegador:")
    print("http://" + network.WLAN(network.STA_IF).ifconfig()[0])

# Chama a função que inicia o sistema antes do loop
iniciar_sistema()

# LOOP: Rotina a repetir enquanto a condição for atendida
while True:

    try:
        # Libera memória a cada ciclo do loop
        gc.collect()  
        # MQTT recebe comandos do Dashboard
        mqtt.check_msg()

        # Página Web ESP32
        servidor_web()

        # Leitura dos Sensores
        # read para leitura de sensor analógico
        # value para leitura de sensor digital 0/1
        # dht22 é o único que tem seu próprio modo de ler dados
        dht_sensor.measure()

        temperatura = dht_sensor.temperature()

        luz = ldr.read()

        gas = gas_sensor.read()

        presenca = pir.value()

        # Transforma Presença 0/1 em Sim/Não
        presenca_texto = "SIM" if presenca else "NAO"

        # Usa presença como 0 ou 1 para a lógica do led azul funcionar
        presenca_bool = presenca

        # Aciona a Automação dos 4 Fluxos da Cozinha
        automacao()

        # Exibição no Terminal
        print("\n--------------------------------------------")
        print("=== SMART KITCHEN GUARDIAN ===")

        print("Temperatura:", temperatura)

        print("Luz:", luz)

        print("Gas:", gas)

        print("Presenca:", presenca_texto)

        print("Alarme Armado:", alarme_armado)
        print("--------------------------------------------")

        # Exibição no OLED
        mostrar_tela()

        # MQTT dos Sensores
        mqtt.publish(TOP_TEMPERATURA, str(temperatura))

        mqtt.publish(TOP_LUZ, str(luz))

        mqtt.publish(TOP_GAS, str(gas))

        mqtt.publish(TOP_PRESENCA, presenca_texto)

        # MQTT dos Status dos Atuadores
        if rele_luz.value():
            mqtt.publish(TOP_STATUS_LUZ, "ON")
        else:
            mqtt.publish(TOP_STATUS_LUZ, "OFF")

        if rele_exaustor.value():
            mqtt.publish(TOP_STATUS_EXAUSTOR, "ON")
        else:
            mqtt.publish(TOP_STATUS_EXAUSTOR, "OFF")

        if alarme_armado:
            mqtt.publish(TOP_STATUS_ALARME, "ON")
        else:
            mqtt.publish(TOP_STATUS_ALARME, "OFF")

        if buzzer.value():
            mqtt.publish(TOP_STATUS_SIRENE, "ON")
        else:
            mqtt.publish(TOP_STATUS_SIRENE, "OFF")               

        # Alerta de Gás
        # Publica no Dashboard, na Planilha e no Email em tempo real
        if gas > 2000 and not alerta_gas_enviado:

            enviar_google_sheets("ALERTA: VAZAMENTO DE GAS")
                        
            enviar_email("ALERTA: VAZAMENTO DE GAS")

            alerta_gas_enviado = True

        # Reseta o Controle do Alerta de Gás
        if gas <= 2000:

            alerta_gas_enviado = False

        # Alerta de Invasão
        # Publica no Dashboard, na Planilha e no Email em tempo real
        if presenca and alarme_armado and not alerta_invasao_enviado:

            enviar_google_sheets("ALERTA: PRESENCA DE INVASORES")
            
            enviar_email("ALERTA: PRESENCA DE INVASORES")

            alerta_invasao_enviado = True

        # Reseta o Controle do Alerta de Invasão
        if not presenca or not alarme_armado:

            alerta_invasao_enviado = False

        # Registro periódico dos sensores a cada 2 horas (7200 segundos)
        # Aqui, foi configurado para 60 segundos apenas para demonstração
        # Registro Periódico é enviado apenas para a planilha / Alerta é enviado para a planilha e email
        if time.time() - ultimo_registro >= 60:

            enviar_google_sheets("REGISTRO PERIODICO")

            ultimo_registro = time.time()
           
        time.sleep(3) # A cada 3 segundos o loop reinicia e é feita uma nova leitura dos sensores no terminal

    # Se houver alguma exceção no funcionamento, entra aqui
    except Exception as msg_erro:
        print("Erro:", msg_erro)

        time.sleep(2) # Se houver algum erro na execução do loop, o sistema espera 2 segundos para reiniciar o loop





