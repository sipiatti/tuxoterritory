#!/bin/sh
# Tuxo Territory indito - hasznalat: ./tuxoterritory.sh [--editor] [--mute] [--lang hu|en]
cd "$(dirname "$0")" && exec python3 -m tuxoterritory "$@"
