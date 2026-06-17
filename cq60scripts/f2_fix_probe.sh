#!/bin/bash
if [ $# -eq 0 ]; then PROBE=A; else PROBE=$1; fi

./f2_commands.py $PROBE fw_update app ../binaries/cq60_v1.1.0.img
./f2_commands.py $PROBE get_hw | sed 's/: 7,/: 8,/g' > /tmp/hw_info.json
./f2_commands.py $PROBE set_hw /tmp/hw_info.json

./f2_commands.py $PROBE ping_probe
./f2_commands.py $PROBE get_hw

