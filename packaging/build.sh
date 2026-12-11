#!/usr/bin/env bash
# Empacota o StreamBridge Studio para Linux/Mint:
#   dist/streambridge-studio_X.Y.Z_amd64.deb     (Mint/Ubuntu/Debian, venv embutido)
#   dist/streambridge-studio_X.Y.Z-linux.tar.gz  (portátil: instalar.sh cria o venv)
set -euo pipefail
cd "$(dirname "$0")/.."

APP="streambridge_studio_ios_pyside6.py"
VERSION="${VERSION:-1.0.0}"
ARCH="$(dpkg --print-architecture 2>/dev/null || echo amd64)"
STAGE="build/debroot"
DIST="dist"
PORT="build/portable/streambridge-studio"

echo "==> Limpando staging"
rm -rf "$STAGE" "$PORT" "$DIST"
mkdir -p "$DIST" "$STAGE/opt/streambridge" "$STAGE/usr/bin" \
         "$STAGE/usr/share/applications" "$STAGE/usr/share/pixmaps" \
         "$STAGE/usr/share/icons/hicolor/512x512/apps" "$STAGE/DEBIAN" \
         "$PORT"

echo "==> Criando venv embutido (demora: baixa PySide6 etc.)"
python3 -m venv "$STAGE/opt/streambridge/.venv"
VENV_PY="$STAGE/opt/streambridge/.venv/bin/python"
"$VENV_PY" -m pip install --upgrade pip
"$VENV_PY" -m pip install -r packaging/requirements-pack.txt

echo "==> App + launcher"
cp "$APP" "$STAGE/opt/streambridge/"
cat > "$STAGE/opt/streambridge/streambridge" <<'EOF'
#!/bin/sh
cd "$HOME" || exit 1
exec /opt/streambridge/.venv/bin/python /opt/streambridge/streambridge_studio_ios_pyside6.py "$@"
EOF
chmod +x "$STAGE/opt/streambridge/streambridge"
ln -s /opt/streambridge/streambridge "$STAGE/usr/bin/streambridge"

echo "==> Ícone"
"$VENV_PY" - "$STAGE/usr/share/pixmaps/streambridge.png" \
                "$STAGE/usr/share/icons/hicolor/512x512/apps/streambridge.png" <<'PYEOF'
import sys
from PIL import Image, ImageDraw, ImageFont
S = 512
img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
d = ImageDraw.Draw(img)
d.rounded_rectangle([16, 16, S - 16, S - 16], radius=100, fill=(28, 28, 30, 255))
d.ellipse([166, 96, 346, 276], fill=(255, 59, 48, 255))
d.polygon([(232, 146), (232, 226), (302, 186)], fill=(255, 255, 255, 255))
try:
    font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 92)
except Exception:
    font = ImageFont.load_default()
d.text((S // 2, 352), "SB", font=font, fill=(255, 255, 255, 255), anchor="mm")
for path in sys.argv[1:]:
    img.save(path)
PYEOF

echo "==> Entrada de menu (.desktop)"
cat > "$STAGE/usr/share/applications/streambridge.desktop" <<'EOF'
[Desktop Entry]
Type=Application
Name=StreamBridge Studio
GenericName=Estúdio de Lives do YouTube
Comment=Transmita ao vivo para o YouTube (RTMPS) a partir do Linux
Exec=/usr/bin/streambridge
Icon=streambridge
Terminal=false
Categories=AudioVideo;
Keywords=live;youtube;streaming;rtmp;obs;meet;
StartupNotify=true
EOF

echo "==> Pacote .deb"
INSTALLED_SIZE="$(du -sk "$STAGE" | cut -f1)"
cat > "$STAGE/DEBIAN/control" <<EOF
Package: streambridge-studio
Version: $VERSION
Section: video
Priority: optional
Architecture: $ARCH
Installed-Size: $INSTALLED_SIZE
Maintainer: StreamBridge Studio
Depends: python3 (>= 3.10), ffmpeg, wmctrl, pipewire-pulse, libgl1, libegl1, libxkbcommon0, libdbus-1-3, libfontconfig1, libglib2.0-0t64 | libglib2.0-0
Description: StreamBridge Studio — lives no YouTube a partir do Linux
 Aplicativo desktop (estilo OBS/iOS) para transmitir ao vivo via RTMPS
 para o YouTube usando FFmpeg: tela/janela, câmera, mídia, PiP, banner,
 microfone, som do navegador/player e do arquivo de mídia.
 .
 Ambiente Python (PySide6/OpenCV) vem embutido em /opt/streambridge/.venv.
EOF
dpkg-deb --build --root-owner-group "$STAGE" "$DIST/streambridge-studio_${VERSION}_${ARCH}.deb"
echo "    -> $DIST/streambridge-studio_${VERSION}_${ARCH}.deb"

echo "==> Tarball portátil (instalar.sh cria o venv na máquina destino)"
cp "$APP" "$PORT/"
cp packaging/requirements-pack.txt "$PORT/requirements.txt"
cp "$STAGE/usr/share/pixmaps/streambridge.png" "$PORT/streambridge.png"
cat > "$PORT/instalar.sh" <<'EOF'
#!/usr/bin/env bash
# Instala o StreamBridge Studio no perfil do usuário (sem sudo):
# app + venv em ~/.local/share/streambridge, comando em ~/.local/bin,
# entrada de menu em ~/.local/share/applications.
set -euo pipefail
SRC="$(cd "$(dirname "$0")" && pwd)"
DEST="$HOME/.local/share/streambridge"
mkdir -p "$DEST" "$HOME/.local/bin" "$HOME/.local/share/applications"
cp "$SRC/streambridge_studio_ios_pyside6.py" "$SRC/requirements.txt" "$DEST/"
cp "$SRC/streambridge.png" "$DEST/streambridge.png"
if [ ! -x "$DEST/.venv/bin/python" ]; then
  echo "Criando ambiente virtual (baixa PySide6/OpenCV...)..."
  python3 -m venv "$DEST/.venv"
  "$DEST/.venv/bin/pip" install --upgrade pip
  "$DEST/.venv/bin/pip" install -r "$DEST/requirements.txt"
fi
cat > "$HOME/.local/bin/streambridge" <<EOS
#!/bin/sh
cd "\$HOME" || exit 1
exec "$DEST/.venv/bin/python" "$DEST/streambridge_studio_ios_pyside6.py" "\$@"
EOS
chmod +x "$HOME/.local/bin/streambridge"
cat > "$HOME/.local/share/applications/streambridge.desktop" <<EOS
[Desktop Entry]
Type=Application
Name=StreamBridge Studio
Comment=Transmita ao vivo para o YouTube (RTMPS) a partir do Linux
Exec=$HOME/.local/bin/streambridge
Icon=$DEST/streambridge.png
Terminal=false
Categories=AudioVideo;
Keywords=live;youtube;streaming;rtmp;obs;meet;
EOS
echo "Pronto! Abra pelo menu do sistema (StreamBridge Studio) ou digite: streambridge"
echo "FFmpeg é necessário em runtime: sudo apt install ffmpeg wmctrl pipewire-pulse"
EOF
chmod +x "$PORT/instalar.sh"
tar czf "$DIST/streambridge-studio_${VERSION}-linux.tar.gz" -C build/portable .
echo "    -> $DIST/streambridge-studio_${VERSION}-linux.tar.gz"
echo "Concluído."
