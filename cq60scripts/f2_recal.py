#!/usr/bin/python3
import sys
import os
import math
from .cqpy import cqlog
from typing import Dict, Any
from . import cq60_fixture2 as f2
from . import f2_commands as f2c
from .cqpy import cq60_prod_device_config as pdc

# cqlog.set_debug()
def recal(probe_id: str) -> Dict[str, Any]:
  cal_original = { "general":[ 3380000, 10000000 ], "meat":[ 1001620, 11338, 1008430, 22399 ], "amb":[ 1002081, 10553, 1008729, 21783 ], "ref":[ 1001862, 11221, 1006305, 22175 ] }
  cal_t1       = { "general":[ 3380000, 10000000 ], "meat":[ 1000000,     0, 1000000,     0 ], "amb":[ 1000000,     0, 1000000,     0 ], "ref":[ 1000000,     0, 1000000,     0 ] }
  #cal_t2       = { "general":[ 3380000, 10000000 ], "meat":[ 1000000, 10000, 1000000, 20000 ], "amb":[ 1000000, 10000, 1000000, 20000 ], "ref":[ 1000000, 10000, 1000000, 20000 ] }

  ser = f2c.open_serial(probe_id)
  f2.comm_enable(probe_id)

  for dummy in range(0,1):  # dummy loop for error handling
    doReboot = True

    result = f2c.ping_probe_ser()
    if not result["success"]:
      doReboot = False
      ret = { "success": False, "ping_probe_ser": result }
      continue

    if result["probe_mode"] != "Main Application":
      result = f2c.reboot_ser()
      if not result["success"]:
          ret = { "success": False, "reboot_ser": result }
          continue

    temp_initial = f2c.serv_data_ser(nretries=0)
    if not temp_initial["success"]:
      doReboot = False
      ret = { "success": False, "serv_data_ser": temp_initial }
      continue  # go to else

    result = f2c.prodmode_ser()
    if not result["success"]:
      ret = { "success": False, "prodmode_ser": result }
      continue  # go to else

    result = f2c.ping_probe_ser()
    if not result["success"]:
      ret = { "success": False, "ping_probe_ser": result }
      continue

    cal_raw = pdc.get_calibration_from_probe(f2c.f2_ser)
    if cal_raw == None:
      ret = { "success": False, "get_calibration_from_probe": cal_raw }
      continue

    offset_t2_uV = int(round((cal_raw[3] + cal_raw[7] + cal_raw[11]) / 3))
    if abs(offset_t2_uV) < 1000:
      offset_t2_uV = int(math.copysign(1000, offset_t2_uV))
    cal_t2 = { "general":[ 3380000, 10000000 ], "meat":[ 1000000, offset_t2_uV, 1000000, 2*offset_t2_uV ], "amb":[ 1000000, offset_t2_uV, 1000000, 2*offset_t2_uV ], "ref":[ 1000000, offset_t2_uV, 1000000, 2*offset_t2_uV ] }

    result = pdc.set_calibration_on_probe(f2c.f2_ser, pdc.get_calibration_pkt_data_from_json({ "calibration": cal_t1 }))
    if not result:
      ret = { "success": False, "set_calibration_on_probe": result }
      continue

    result = f2c.reboot_ser()
    if not result["success"]:
      ret = { "success": False, "reboot_ser": result }
      continue

    temp_t1 = f2c.serv_data_ser()
    if not temp_t1["success"]:
      doReboot = False
      ret = { "success": False, "serv_data_ser": temp_t1 }
      continue

    result = f2c.prodmode_ser()
    if not result["success"]:
      ret = { "success": False, "prodmode_ser": result }
      continue

    result = f2c.ping_probe_ser()
    if not result["success"]:
      ret = { "success": False, "ping_probe_ser": result }
      continue

    result = pdc.set_calibration_on_probe(f2c.f2_ser, pdc.get_calibration_pkt_data_from_json({ "calibration": cal_t2 }))
    if not result:
      ret = { "success": False, "set_calibration_on_probe": result }
      continue

    result = f2c.reboot_ser()
    if not result["success"]:
      ret = { "success": False, "reboot_ser": result }
      continue

    temp_t2 = f2c.serv_data_ser()
    if not temp_t2["success"]:
      doReboot = False
      ret = { "success": False, "serv_data_ser": temp_t2 }
      continue

    uV_per_C = (cal_t2["meat"][1]-cal_t1["meat"][1])/((temp_t1["tempInt"]-temp_t1["tempAmb"])-(temp_t2["tempInt"]-temp_t2["tempAmb"]))
    cal_offset_uV = round((temp_t1["tempInt"]-temp_t1["tempAmb"])*uV_per_C)
    if abs(cal_offset_uV) > 75000:
      doReboot = False
      ret = { "success": False, "temp_t1": temp_t1, "temp_t2": temp_t2, "cal_t1": cal_t1, "cal_t2": cal_t2 }
      continue
    cal = { "general":[ 3380000, 10000000 ], "meat":[ 1000000, cal_offset_uV, 1000000, 2*cal_offset_uV ], "amb":[ 1000000, cal_offset_uV, 1000000, 2*cal_offset_uV ], "ref":[ 1000000, cal_offset_uV, 1000000, 2*cal_offset_uV ] }

    result = f2c.prodmode_ser()
    if not result["success"]:
      ret = { "success": False, "prodmode_ser": result }
      continue

    result = f2c.ping_probe_ser()
    if not result["success"]:
      ret = { "success": False, "ping_probe_ser": result }
      continue

    result = pdc.set_calibration_on_probe(f2c.f2_ser, pdc.get_calibration_pkt_data_from_json({ "calibration": cal }))
    if not result:
      ret = { "success": False, "set_calibration_on_probe": result }
      continue

    result = f2c.reboot_ser()
    if not result["success"]:
      ret = { "success": False, "reboot_ser": result }
      continue

    temp_final = f2c.serv_data_ser()
    if not temp_final["success"]:
      doReboot = False
      ret = { "success": False, "serv_data_ser": temp_final }
      continue

    break # skip else error handling
  else:
    # error handling
    if doReboot:
      f2c.reboot_ser()
    f2c.close_serial()
    f2.charge_enable(probe_id)
    return ret

  f2c.close_serial()
  f2.charge_enable(probe_id)

  return { "success": True, "initial": { "tempInt": temp_initial["tempInt"], "tempAmb": temp_initial["tempAmb"] }, "final": { "tempInt": temp_final["tempInt"], "tempAmb": temp_final["tempAmb"] } }


if len(sys.argv) >= 2:
  probe_ids = str(sys.argv[1]).upper()
else:
  probe_ids = "ABCD"

results = {}

for probe_id in "ABCD":
  if probe_id not in probe_ids:
    continue

  results[probe_id] = recal(probe_id)

cqlog.log_json(results)
