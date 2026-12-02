#!/bin/bash
cd "$(dirname "$0")" || exit 1
python -u serial_sysrq.py > logs/sysrq-reboot.txt 2>&1
exec python -u catch_final.py --horas 4 --login > logs/catch-h74e.out 2>&1
