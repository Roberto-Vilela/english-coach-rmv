#!/bin/bash

# English Coach - RMV - Application Launcher
# Inicia Frontend e Backend simultaneamente no mesmo terminal

set -e

PROJECT_DIR="$(cd "$(dirname "$0")" && pwd)"

cleanup() {
    echo ""
    echo "🛑 Parando serviços..."
    kill $PID_FRONTEND $PID_BACKEND 2>/dev/null
    wait 2>/dev/null
    echo "✅ Serviços parados."
    exit 0
}

trap cleanup SIGINT SIGTERM

echo "====================================================="
echo "  🚀 English Coach RMV"
echo "====================================================="
echo ""

# Derruba restos de execucoes anteriores na porta do backend e no Vite.
# Sem isso, uma instancia velha pode continuar respondendo (codigo antigo)
# enquanto a nova nem sobe ("port in use").
echo "🧹 Limpando restos de execucoes anteriores..."
BACKEND_PIDS=$(lsof -ti:17400 2>/dev/null || ss -ltnp 2>/dev/null | grep -oP '(?<=pid=)\d+' | sort -u || true)
VITE_PIDS=$(ps aux | grep "node.*vite" | grep -v grep | awk '{print $2}' || true)
if [ -n "$BACKEND_PIDS" ]; then
    # shellcheck disable=SC2086
    kill $BACKEND_PIDS 2>/dev/null || true
    echo "   Backend antigo encerrado (porta 17400)."
fi
if [ -n "$VITE_PIDS" ]; then
    # shellcheck disable=SC2086
    kill $VITE_PIDS 2>/dev/null || true
    echo "   Frontend antigo encerrado (Vite)."
fi
sleep 2
if lsof -ti:17400 >/dev/null 2>&1; then
    echo "❌ Porta 17400 segue ocupada. Encerre o processo manualmente e tente de novo."
    exit 1
fi

# Prova de qual codigo vai subir (confira no banner antes de testar voz)
CODE_VERSION=$(git -C "$PROJECT_DIR" rev-parse --short HEAD 2>/dev/null || echo "sem-git")
DIRTY_FILES=$(git -C "$PROJECT_DIR" status --short 2>/dev/null | wc -l)
echo "📦 Codigo: commit $CODE_VERSION ($DIRTY_FILES arquivos modificados no tree)"
echo ""

# Inicia frontend (Vite/React)
cd "$PROJECT_DIR/frontend"
npm run dev &
PID_FRONTEND=$!

# Inicia backend (FastAPI/Uvicorn) - porta 17400 obrigatória
# Prefere o virtualenv do backend; cai para o python3 do sistema.
cd "$PROJECT_DIR/backend"
if [ -f "venv_backend/bin/python3" ]; then
    PYTHON="venv_backend/bin/python3"
elif command -v python3 >/dev/null 2>&1; then
    echo "⚠️  venv_backend ausente; usando python3 do sistema."
    PYTHON="python3"
else
    echo "❌ Nenhum python3 encontrado."
    exit 1
fi
$PYTHON -m uvicorn app.main:app --port 17400 &
PID_BACKEND=$!

cd "$PROJECT_DIR"

echo ""
echo "====================================================="
echo "  ✅ Serviços em execução:"
echo "     Frontend: http://localhost:5174"
echo "     Backend:  http://localhost:17400"
echo "====================================================="
echo "  Pressione Ctrl+C para parar todos os serviços."
echo ""

# Abre o navegador no frontend (nao trava o script; se abrir antes do Vite
# responder, a pagina recarrega sozinha).
if command -v xdg-open >/dev/null 2>&1; then
    (sleep 3 && xdg-open http://localhost:5174 >/dev/null 2>&1 &)
fi

wait
