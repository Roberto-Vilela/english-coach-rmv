#!/bin/bash

# English Coach - RMV - Application Stopper
# Para Frontend e Backend

echo "====================================================="
echo "  🛑 Parando English Coach RMV..."
echo "====================================================="

# Para o backend (porta 17400)
# NOTA: usamos `ss` e não `lsof` — neste ambiente `lsof -ti:17400` retorna
# vazio com exit 0 mesmo com o processo na porta (o kill nunca acontecia).
backend_pids() {
    ss -ltnp 2>/dev/null | awk '$4 ~ /:17400$/ {print}' | grep -oP '(?<=pid=)\d+' | sort -u
}
BACKEND_PID=$(backend_pids || true)
if [ -n "$BACKEND_PID" ]; then
    kill $BACKEND_PID 2>/dev/null
    echo "  ✅ Backend (porta 17400) parado"
else
    echo "  ⏭ Backend não estava em execução"
fi

# Para o frontend (Vite)
FRONTEND_PIDS=$(ps aux | grep "node.*vite" | grep -v grep | awk '{print $2}')
if [ -n "$FRONTEND_PIDS" ]; then
    kill $FRONTEND_PIDS 2>/dev/null
    echo "  ✅ Frontend (Vite) parado"
else
    echo "  ⏭ Frontend não estava em execução"
fi

echo ""
echo "====================================================="
echo "  ✅ Aplicação encerrada."
echo "====================================================="
