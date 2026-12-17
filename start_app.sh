#!/bin/bash

# English Coach - RMV - Application Launcher
# Inicia Frontend e Backend simultaneamente no mesmo terminal

set -e

PROJECT_DIR="$(cd "$(dirname "$0")" && pwd)"

PID_FRONTEND=""
PID_BACKEND=""

cleanup() {
    echo ""
    echo "🛑 Parando serviços..."
    [ -n "$PID_FRONTEND" ] && kill $PID_FRONTEND 2>/dev/null || true
    [ -n "$PID_BACKEND" ] && kill $PID_BACKEND 2>/dev/null || true
    wait 2>/dev/null || true
    echo "✅ Serviços parados."
    exit 0
}

# SIGHUP incluído de propósito: ao fechar o terminal, os filhos são encerrados
# junto (evita backend órfão que fica na porta 17400 e derruba o próximo start).
trap cleanup SIGINT SIGTERM SIGHUP

echo "====================================================="
echo "  🚀 English Coach RMV"
echo "====================================================="
echo ""

# Derruba restos de execucoes anteriores na porta do backend e no Vite.
# Sem isso, uma instancia velha pode continuar respondendo (codigo antigo)
# enquanto a nova nem sobe ("port in use").
# NOTA: usamos `ss` e não `lsof` — neste ambiente `lsof -ti:17400` retorna
# vazio com exit 0 mesmo com o processo na porta, o que fazia o kill ser
# pulado e a verificação seguinte abortar o script com "porta ocupada".
backend_pids() {
    ss -ltnp 2>/dev/null | awk '$4 ~ /:17400$/ {print}' | grep -oP '(?<=pid=)\d+' | sort -u
}

echo "🧹 Limpando restos de execucoes anteriores..."
BACKEND_PIDS=$(backend_pids || true)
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

# Espera a porta liberar (até 10s); SIGKILL como último recurso.
for _ in $(seq 1 10); do
    if [ -z "$(backend_pids)" ]; then
        break
    fi
    sleep 1
done
LEFTOVER_PIDS=$(backend_pids || true)
if [ -n "$LEFTOVER_PIDS" ]; then
    # shellcheck disable=SC2086
    kill -9 $LEFTOVER_PIDS 2>/dev/null || true
    sleep 1
fi
if [ -n "$(backend_pids)" ]; then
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
