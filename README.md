# StreamBridge Studio

Aplicativo desktop estilo OBS (visual iOS) para **transmitir ao vivo para o YouTube via RTMPS** usando FFmpeg — fontes de tela/janela, câmera (com PiP), mídia, microfone, áudio do navegador/player, banner, encoder GPU/CPU com bitrate adaptativo e telemetria real.

## Baixar (pronto pra usar)

Na aba **Releases** deste repositório:

- **Windows:** `StreamBridgeStudio-windows.zip` — extraia e rode `StreamBridgeStudio.exe` (FFmpeg já embutido, nada pra instalar).
- **Linux/Mint (Ubuntu/Debian):** `streambridge-studio_X.Y.Z_amd64.deb` — `sudo apt install ./streambridge-studio_X.Y.Z_amd64.deb` (venv embutido; menu do sistema + comando `streambridge`).
- **Linux portátil:** `streambridge-studio_X.Y.Z-linux.tar.gz` — extraia e rode `./instalar.sh` (sem sudo; cria o venv com o Python local).

A cada push na `main` o GitHub Actions gera os artefatos; em tags `v*` ele publica a Release com os arquivos anexados.

## Rodar do código-fonte

Requer FFmpeg no PATH (no Windows empacotado ele já vem junto; no Linux: `sudo apt install ffmpeg wmctrl pipewire-pulse`).

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python streambridge_studio_ios_pyside6.py
```

## Build / empacotamento

```bash
./packaging/build.sh        # gera dist/*.deb + tarball portátil (Linux/Mint)
```

O build Windows (PyInstaller) roda no GitHub Actions (`.github/workflows/build.yml`) a cada push/tag.

## Recursos

- Fontes: monitor inteiro, **janela/aba isolada** (mesmo em segundo plano), câmera, arquivo de mídia/imagem; PiP da câmera com canto ajustável; banner inferior.
- Áudio mixável (AAC): **microfone**, **navegador/player** (padrão, saída específica, todas as saídas ou **um app/aba específico** isolado via sink virtual + loopback local) e a **trilha do arquivo de mídia** — com VU/dB reais medidos do áudio que sai.
- Transmissão: encoder automático (NVENC → VAAPI → x264) com teste real na máquina, CBR por resolução (720p/1080p), **bitrate adaptativo** que desce de degrau se o ritmo cair, telemetria real de bitrate/fps/drops e reconexão automática.
- A chave de transmissão nunca é salva em disco nem vai pro repositório.

## Limitações por plataforma

- **Áudio por app específico** (isolar só a aba do Meet, por exemplo) **só no Linux** (sink virtual do PipeWire). No Windows, microfone (DirectShow) e som do navegador/player (WASAPI loopback da saída escolhida) funcionam, mas sem isolamento por aba.
- Captura de janela isolada via `x11grab`: só X11 (Wayland usa a captura de monitor via `mss`/fallback).

## Licença

Uso pessoal/projeto próprio. O executável Windows inclui um binário FFmpeg estático (via pacote `imageio-ffmpeg`); respeite as licenças do FFmpeg e das bibliotecas empacotadas (PySide6/Qt, OpenCV, Pillow, mss) ao redistribuir.
