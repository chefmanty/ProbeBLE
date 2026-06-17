#!/bin/bash

doit() {
  echo "probe_summary['${1}']={"
  res=`./f2_commands.py $1 ping_probe | egrep '"success"|"fw_ver"'`
  echo "$res"
  if [[ "$res" == *"true"* ]]; then
    ./f2_commands.py $1 boot_info      | egrep '"bootloader_ver"'
    ./f2_commands.py $1 get_hw         | egrep '"hw_ver"'
    ./f2_commands.py $1 get_serial     | egrep '"probe_sn"'
    ./f2_commands.py $1 get_name       | egrep '"probe_name"'
    ./f2_commands.py $1 get_mac        | egrep '"mac_addr"'
    ./f2_commands.py $1 get_ble_config | egrep '"ble_config"'
    # ./f2_commands.py $1 get_prod_flags | egrep '"production_tests'
    ./f2_commands.py $1 temp_data      | egrep '"battery"|"soc"|"tempTip|"tempExt' | grep -v "3276.3"
  fi
  echo "}"
}

if [ $# -eq 0 ]; then
  doit A
  doit B
  doit C
  doit D
else
  i=1
  for list in "$@"; do
    for (( c=0; c<${#list}; c++ )); do
      doit "${list:$c:1}"
    done
  done
fi

