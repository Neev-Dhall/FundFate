#!/bin/sh
cd "$(dirname "$0")/web" && echo "Open http://localhost:${PORT:-8000}" && exec python3 -m http.server "${PORT:-8000}"
