#!/usr/bin/python3
import sys
import os
import random
import time
import math
from .cqpy import cqlog
from . import f2_commands as f2c

probes = { 'A':{}, 'B':{}, 'C':{}, 'D':{}, }

random.seed()

# get list of probes present
for probe_id in probes.keys():
  probes[probe_id]['found'] = False
  ping = f2c.ping_probe(probe_id, nretries=2)
  if ping['success']:
    mac = f2c.get_mac(probe_id)
    if mac['success']:
      probes[probe_id]['found'] = True
      probes[probe_id]['alive'] = True
      probes[probe_id]['nalive'] = 0
      probes[probe_id]['mac'] = mac['mac_addr']
      f2c.reboot(probe_id)


try:
  tmin = 1
  tmax = 600
  tmode = 30
  power = 4 # 50% 50s or less, 91s on average
  nloop = 0
  while True:
    nloop += 1
    chargetime = random.triangular(tmin**(1/power), tmax**(1/power), tmode**(1/power))**power
    s = "{0:5d}, {1:5.1f}".format(nloop, chargetime)
    cqlog.log(s, end="", ts=True)

    time.sleep(chargetime)
    ble_data = f2c.ble_data_collect(timeout = 4)
    s = ""
    for probe_id in probes.keys():
      if probes[probe_id]['found']:
        probe_data = f2c.ble_data_filter(probes[probe_id]['mac'], ble_data)
        probes[probe_id]['alive'] = probe_data['success']
        if probe_data['success']:
          probes[probe_id]['nalive'] += 1
        s+=",     {0:1s},{1:1d},{2:3d}".format(probe_id, probes[probe_id]['alive'],  probes[probe_id]['nalive'])
    cqlog.log(s)
except KeyboardInterrupt:
  cqlog.log_json(probes)
  sys.exit()
