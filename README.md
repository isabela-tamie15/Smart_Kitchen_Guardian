# 🛡️ Smart Kitchen Guardian (SKG)

<p align="center">
  <img src="https://img.shields.io/badge/Platform-ESP32-red?style=for-the-badge&logo=espressif" alt="ESP32">
  <img src="https://img.shields.io/badge/Language-MicroPython%20v1.23-blue?style=for-the-badge&logo=python" alt="MicroPython">
  <img src="https://img.shields.io/badge/Tools-Wokwi%20%7C%20Node--RED-darkgreen?style=for-the-badge" alt="Tools">
</p>

### 💻 Sistema de Automação e Segurança Residencial para Cozinhas

O **Smart Kitchen Guardian** é uma solução de Internet das Coisas (IoT) projetada para monitorar o ambiente de cozinhas residenciais em tempo real. O sistema atua diretamente na prevenção de acidentes graves (como vazamentos de gás inflamável) e no reforço da segurança patrimonial (detecção de presença não autorizada), além de gerenciar de forma inteligente a iluminação e a ventilação do local.

---

## 🚀 Funcionalidades Principais

* **🔥 Proteção Contra Incêndios:** Monitoramento contínuo de gases inflamáveis com ativação automática de exaustor e alarme sonoro em caso de vazamento.
* **🚨 Segurança Monitorada:** Sensor de presença interligado a um sistema de alarme que realiza notificações críticas por e-mail e registros na nuvem.
* **💡 Iluminação Inteligente:** Ativação automática da lâmpada principal baseada na presença humana e na luminosidade ambiente (LDR).
* **📊 Histórico em Nuvem:** Integração direta com o ecossistema Google para salvar dados de sensores em uma planilha do Google Sheets.
* **🌐 Controle Local e Remoto:** Dashboard interativo construído no Node-RED e um servidor web embarcado no próprio microcontrolador.

---
## 📐 Arquitetura do Sistema

O ecossistema é dividido em 3 camadas principais, integradas por diferentes protocolos de comunicação:

> [!NOTE]
> ### 🟦 CAMADA DE APLICAÇÃO (Visualização e Controle Superior)
> ┌─────────────────────────────────────────────────────────────┐
> │  ┌──────────────┐   ┌──────────────┐   ┌─────────────────┐  │
> │  │   Node-RED   │   │Google Sheets │   │ Servidor Web Local│  │
> │  └──────▲───────┘   └──────▲───────┘   └────────▲────────┘  │
> └─────────┼──────────────────┼────────────────────┼───────────┘
>           │ MQTT             │ HTTP POST          │ HTTP

> [!IMPORTANT]
> ### 🟪 CAMADA DE PROCESSAMENTO (Core do Sistema)
> ┌─────────▼──────────────────┴────────────────────▼───────────┐
> │                   CAMADA DE PROCESSAMENTO                   │
> │                        ESP32 (Firmware)                     │
> └─────────────────────────▲───────────────────────────────────┘
>                           │ GPIO / ADC / I2C

> [!WARNING]
> ### 🟧 CAMADA DE PERCEPÇÃO (Hardware e Sensores)
> ┌─────────────────────────┴───────────────────────────────────┐
> │                     CAMADA DE PERCEPÇÃO                     │
> │   [DHT22]         [LDR]          [MQ-5]          [PIR]      │
> └─────────────────────────────────────────────────────────────┘
---

## 🛠️ Hardware e Mapeamento de Pinos

A tabela abaixo apresenta a pinagem oficial configurada e testada no ambiente de simulação **Wokwi**:

| Categoria | Componente | Pino do Componente | GPIO do ESP32 | Tipo de Sinal |
| :--- | :--- | :--- | :--- | :--- |
| **Sensor** | 🌡️ DHT22 | Data | **GPIO 4** | Digital (Entrada) |
| **Sensor** | ☀️ LDR (Luminosidade) | OUT | **GPIO 34** | Analógico (ADC - 11 dB) |
| **Sensor** | ⛽ MQ-5 (Gás) | AOUT | **GPIO 35** | Analógico (ADC - 11 dB) |
| **Sensor** | 🚶 HC-SR501 (PIR) | OUT | **GPIO 18** | Digital (Entrada) |
| **Display**| 📺 OLED SSD1306 | SDA / SCL | **GPIO 21 / 22** | Digital (Barramento I2C) |
| **Atuador**| 🔌 Relé Canal 1 (Luz) | IN1 | **GPIO 23** | Digital (Saída) |
| **Atuador**| 🔌 Relé Canal 2 (Exaustor)| IN2 | **GPIO 5** | Digital (Saída) |
| **Atuador**| 🔵 LED Azul (Status) | Ânodo | **GPIO 16** | Digital (Saída) |
| **Atuador**| 🔴 LED Vermelho (Alerta) | Ânodo | **GPIO 17** | Digital (Saída) |
| **Atuador**| 🔊 Buzzer (Sirene) | Sinal | **GPIO 15** | Digital (Saída) |
| **Botão** | 🔘 Botão de Telas | Terminal 1 | **GPIO 19** | Entrada Digital (IRQ / Pull-up) |
| **Botão** | 🔘 Botão do Alarme | Terminal 1 | **GPIO 27** | Entrada Digital (IRQ / Pull-up) |

---

## 🔄 Regras de Automação

O código-fonte principal executa em ciclos contínuos de **3 segundos**, avaliando as seguintes condições:

1. **Iluminação Automática:** Se o sensor PIR detectar movimento e o valor do LDR indicar ambiente escuro (`< 1000`), a lâmpada é ligada.
2. **Alarme Antifurto:** Caso o alarme esteja armado e ocorra detecção de presença, o sistema ativa a sirene, pisca o alerta visual, acende a luz para expor o local e envia um e-mail de alerta.
3. **Exaustão por Temperatura:** Se a temperatura ambiente ultrapassar os `30°C`, o exaustor é ligado de forma preventiva.
4. **Alerta Crítico de Gás:** Se o sensor MQ-5 registrar valores acima de `2000`, a sirene e o exaustor são ligados imediatamente em nível máximo de prioridade.

---

## 📡 Tópicos MQTT Configurados

A comunicação assíncrona utiliza o broker público **HiveMQ** (`broker.hivemq.com`). Os tópicos são organizados da seguinte forma:

### 📤 Publicação (Dados e Status)
* `isabela_tamie/cozinha/temperatura` -> Envio da temperatura atual.
* `isabela_tamie/cozinha/luz` -> Envio do nível de luminosidade.
* `isabela_tamie/cozinha/gas` -> Envio da concentração de gás.
* `isabela_tamie/cozinha/presenca` -> Envio de status de movimento (`SIM`/`NAO`).
* `isabela_tamie/cozinha/status/+` -> Estados atuais dos atuadores (`luz`, `exaustor`, `alarme`, `sirene`).

### 📥 Inscrição (Comandos Externos)
* `isabela_tamie/cozinha/cmd/+` -> Recebe ordens de acionamento remoto vindas do Node-RED para os dispositivos.

---

## ⚙️ Como Instalar e Rodar

1. **Clone este repositório:**
   ```bash
   git clone [https://github.com/isabela-tamie15/Smart_Kitchen_Guardian.git](https://github.com/isabela-tamie15/Smart_Kitchen_Guardian.git)
Abra o projeto no VS Code com a extensão do Wokwi Simulator instalada.

Execute o arquivo main.py através do simulador.

Caso use hardware real, lembre-se de configurar suas credenciais de Wi-Fi e as chaves de API do Google Apps Script encontradas no arquivo de configurações.

👩‍💻 Autora
Isabela Tamie Shihara

Projeto final apresentado para a disciplina de Internet das Coisas (IoT)

Instituição: Universidade de Mogi das Cruzes (UMC)
