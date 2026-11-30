#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
root="$PWD"
test -x "$root/build/pasto-clipboard"
test -x "$root/.venv/bin/python"
mkdir -p "$HOME/.local/bin" "$HOME/.local/share/applications" "$HOME/.local/share/icons/hicolor/256x256/apps"
cat > "$HOME/.local/bin/pasto" <<EOF
#!/usr/bin/env bash
exec "$root/scripts/run.sh" "\$@"
EOF
chmod +x "$HOME/.local/bin/pasto"
"$root/.venv/bin/python" - <<'PYICON'
from pathlib import Path
from PySide6.QtGui import QImage
from PySide6.QtCore import Qt
source=QImage('assets/PastoIcon.png')
if source.isNull():raise SystemExit('Cannot read Pasto icon')
for size in (16,22,24,32,48,64,128,256,512):
    target=Path.home()/f'.local/share/icons/hicolor/{size}x{size}/apps/io.github.sixtyke.Pasto.png'
    target.parent.mkdir(parents=True,exist_ok=True)
    if not source.scaled(size,size,Qt.KeepAspectRatio,Qt.SmoothTransformation).save(str(target)):
        raise SystemExit(f'Cannot save {target}')
PYICON
command -v gtk-update-icon-cache >/dev/null && gtk-update-icon-cache -f -t "$HOME/.local/share/icons/hicolor" || true
command -v kbuildsycoca6 >/dev/null && kbuildsycoca6 --noincremental || true
cat > "$HOME/.local/share/applications/io.github.sixtyke.Pasto.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=Pasto
Comment=剪贴板历史、搜索与收藏
Exec="$HOME/.local/bin/pasto"
Icon=io.github.sixtyke.Pasto
Terminal=false
Categories=Utility;
StartupWMClass=io.github.sixtyke.Pasto
EOF
command -v update-desktop-database >/dev/null && update-desktop-database "$HOME/.local/share/applications" || true
printf 'Installed user launcher: %s\n' "$HOME/.local/bin/pasto"
