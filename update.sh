#!/bin/bash
# Ежедневно: собрать данные из amoCRM, зашифровать и отправить на GitHub Pages.
set -euo pipefail
export PATH="$HOME/.local/bin:$PATH"
cd "$HOME/work/amocrm-report"
uv run collect.py >/dev/null 2>&1
python3 build.py >/dev/null
cd "$HOME/work/dingo-demo"
uv run --no-project --with cryptography python encrypt.py
git add data.enc days
git commit -q -m "Обновление данных $(TZ=Asia/Bishkek date '+%Y-%m-%d %H:%M') (сервер)" || exit 0
git push -q origin main
