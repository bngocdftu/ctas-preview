#!/bin/bash
source ~/.bashrc 2>/dev/null || true
set -e
cd ~/ctas-web
export CTAS_LLM_URL=http://localhost:8082/v1/chat/completions
export CTAS_LLM_MODEL=Qwen4-35B-A3B

WORKER=https://ctas-admin.bason.workers.dev
NOTIFY_KEY=${CTAS_NOTIFY_KEY:-}

notify() {
    if [ -n "$NOTIFY_KEY" ]; then
        curl -sf -X POST "$WORKER/notify" \
            -H 'Content-Type: application/json' \
            -d "{\"key\":\"$NOTIFY_KEY\",\"message\":\"$1\"}" \
            2>/dev/null || echo '[WARN] notify failed'
    fi
}

# Pull mới nhất
git pull origin main --ff-only 2>/dev/null || echo '[WARN] git pull failed, using local'

# Refresh cookie trước khi scan
set +e
tools/agent/.venv/bin/python tools/agent/cookie_refresh.py refresh 2>&1
REFRESH_EXIT=$?
set -e

if [ $REFRESH_EXIT -eq 2 ]; then
    echo '[ALERT] Cookie Facebook het han! Can dang nhap lai.'
    notify "Cookie Facebook het han! Dang nhap lai: ssh ml, Xvfb :99 &, DISPLAY=:99 python3 ~/ctas-web/tools/agent/cookie_refresh.py login"
    exit 2
fi

if [ $REFRESH_EXIT -ne 0 ]; then
    echo '[WARN] Cookie refresh loi, thu scan voi cookie cu...'
fi

# Scan
set +e
tools/agent/.venv/bin/python tools/agent/fb_watcher.py scan --no-push 2>&1
SCAN_EXIT=$?
set -e

if [ $SCAN_EXIT -eq 2 ]; then
    echo '[ALERT] Cookie Facebook het han!'
    notify "Cookie Facebook het han! Dang nhap lai: ssh ml, Xvfb :99 &, DISPLAY=:99 python3 ~/ctas-web/tools/agent/cookie_refresh.py login"
    exit 2
fi

if [ $SCAN_EXIT -ne 0 ]; then
    notify "Watcher loi exit $SCAN_EXIT. Kiem tra log tren ml."
    exit $SCAN_EXIT
fi

# Push tới tất cả remote — thử lại 3 lần
REMOTES=$(git remote)
for attempt in 1 2 3; do
    ALL_OK=true
    for remote in $REMOTES; do
        if ! git push "$remote" main 2>/dev/null; then
            ALL_OK=false
        fi
    done
    if $ALL_OK; then
        echo "[OK] Pushed all remotes at $(date)"
        exit 0
    fi
    echo "[WARN] Push attempt $attempt failed, retry in 30s..."
    sleep 30
done

notify "Watcher scan OK nhung push loi sau 3 lan thu. Kiem tra network tren ml."
echo "[ERROR] All push attempts failed at $(date)"
exit 1
