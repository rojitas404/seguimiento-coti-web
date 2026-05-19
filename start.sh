#!/bin/bash
set -e

cd "$(dirname "$0")"

# Copiar .env si no existe
if [ ! -f .env ]; then
  cp .env.example .env
  echo "✅ .env creado desde .env.example — editá las variables antes de continuar"
fi

# Instalar dependencias
if [ ! -d venv ]; then
  python3 -m venv venv
  echo "✅ Virtualenv creado"
fi

source venv/bin/activate
pip install -q -r requirements.txt

# Iniciar servidor
PORT=${PORT:-8000}
echo ""
echo "🚀 Trading Bot iniciando en http://localhost:$PORT"
echo "   Broker : $(grep '^BROKER=' .env | cut -d= -f2 || echo paper)"
echo "   Símbolos: $(grep '^SYMBOLS=' .env | cut -d= -f2 || echo GGAL,YPFD,BMA)"
echo ""

cd backend
uvicorn main:app --host 0.0.0.0 --port "$PORT" --reload
