#!/bin/sh
# murekapp starten
cd "$(dirname "$0")" && exec python3 -m murekapp "$@"
