import os.path
import sys
import struct
import json
from datetime import datetime
import serial
import threading
from typing import Tuple
from . import cqlog

db_file_path = "./cq60_mac_db.json"
mac_prefix = "27:45:36:CF"

def get_unique_mac() -> Tuple[str, str]:
  new_mac_addr = "%s"%(mac_prefix)
  new_probe_id = 0
  try:
    with open(db_file_path) as json_file:
      mac_db = json.load(json_file)
      latest_probe_id = mac_db['latest_probe_id']
      new_probe_id = int(latest_probe_id) + 1
      new_mac_addr = "%s"%(mac_prefix)
      if new_probe_id < 100:
        new_mac_addr = "%s:00:%d"%(mac_prefix, new_probe_id)
      else:
        suffix_int = int(new_probe_id/100)
        suffix = str(suffix_int)
        postfix_int = new_probe_id % 100
        postfix = str(postfix_int)
        if suffix_int < 10:
          suffix = "0%d"%suffix_int
        if postfix_int < 10:
          postfix = "0%d"%postfix_int
        new_mac_addr = "%s:%s:%s"%(mac_prefix, suffix, postfix)
  except:
    cqlog.log("Error opening DB file")

  cqlog.log("Generated new mac address ", new_mac_addr)
  return new_mac_addr, new_probe_id

def create_probe(probe_id:str, probe_mac_addr:str):
  mac_db = {}
  try:
    with open(db_file_path) as json_file:
      mac_db = json.load(json_file)

    mac_db['latest_probe_id'] = probe_id
    probe_serial = "Probe_%s"%(probe_id)
    timestamp = str(datetime.now())
    probe_info = {
      "serial": probe_serial,
      "ble_mac": probe_mac_addr,
      "timestamp": timestamp
    }
    mac_db['calibrated_probes'].append(probe_info)
    json_obj = json.dumps(mac_db)
    with open(db_file_path, 'w') as outfile:
      outfile.write(json_obj)

    cqlog.log("Added probe {0} with MAC {1}".format(probe_id, probe_mac_addr))
  except:
    cqlog.log("Error creating probe in database")


