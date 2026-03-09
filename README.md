# Cortador de Filmes PRO

Sistema com painel em HTML e processamento real no servidor usando Python + FFmpeg.

## O que ele faz
- Recebe um vídeo.
- Corta automaticamente em partes de 1 minuto (ou 30/90 segundos).
- Escreve `Parte 1 - Nome do Filme`, `Parte 2 - Nome do Filme`...
- Adiciona marca d'água do canal.
- Gera um ZIP com todas as partes.

## Requisitos
- Python 3.10+
- FFmpeg instalado no servidor
- FFprobe instalado no servidor

## Instalação local
```bash
pip install -r requirements.txt
python server.py
```

Depois abra:
```bash
http://localhost:5000
```

## Instalar FFmpeg
### Ubuntu / Debian
```bash
sudo apt update
sudo apt install ffmpeg -y
```

### Windows
Instale o FFmpeg e adicione ao PATH do sistema.

## Hospedagem
Esse projeto precisa de hospedagem com backend, por exemplo:
- Render
- Railway
- VPS
- computador próprio
- Termux / servidor local

**Netlify puro não serve para processar vídeo**, porque ele hospeda só front-end estático.

## Estrutura
- `index.html` → painel visual
- `server.py` → backend Flask
- `requirements.txt` → dependências

## Observação
A qualidade, velocidade e compatibilidade dependem do FFmpeg disponível no servidor.
