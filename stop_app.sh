#!/bin/bash

# English Coach - RMV - Application Stopper
# Para Frontend e Backend

echo "====================================================="
echo "  🛑 Parando English Coach RMV..."
echo "====================================================="

# Para o backend (porta 17400)
BACKEND_PID=$(lsof -ti:17400 2>/dev/null)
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
