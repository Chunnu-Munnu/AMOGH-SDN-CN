#!/usr/bin/env bash
set -euo pipefail

MODE="${1:-}"
POX_DIR="${POX_DIR:-$HOME/pox}"

if [[ -z "$MODE" ]]; then
  echo "Usage: ./run.sh {controller|topology|demo}"
  exit 1
fi

case "$MODE" in
  controller)
    cp arp_controller.py "$POX_DIR/ext/"
    cd "$POX_DIR"
    exec python3 pox.py log.level --INFO arp_controller
    ;;
  topology)
    exec sudo python3 topology.py --skip-tests
    ;;
  demo)
    exec sudo python3 topology.py
    ;;
  *)
    echo "Unknown mode: $MODE"
    echo "Usage: ./run.sh {controller|topology|demo}"
    exit 1
    ;;
esac
