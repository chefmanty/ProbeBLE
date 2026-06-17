#!/usr/bin/python3
import sys
import os
import serial
from smbus import SMBus
import time
from typing import Dict
from typing import Any
import json
import cq60_fixture2 as f2
# import cqgpio
from .cqpy import cqlog
from .cqpy import cq60_prod_commands as pd
from .cqpy import cq60_probe_comm_common as pr
from .cqpy import cq60_probe_fw_update
from .cqpy import cq60_probe_boot_from_uart
from .cqpy import cq60_prod_device_config
from . import cq60_ble as ble

f2_ser = serial.Serial()
f2_probe_id = ''

def open_serial(probe_id:str = f2_probe_id, timeout:int = f2.serial_timeout) -> serial.Serial:
  global f2_ser
  global f2_probe_id
  f2_probe_id = probe_id
  serial_port = f2.serial_port_map[probe_id]
  try:
    f2_ser = serial.Serial(serial_port, baudrate=115200, inter_byte_timeout=f2.serial_timeout_interbyte, timeout=timeout)
  except Exception as e:
    cqlog.error(e)
    sys.exit()
  return f2_ser

def close_serial():
  global f2_ser
  if f2_ser.is_open:
    f2_ser.close()

def load_prod_fw(probe_id:str = f2_probe_id, image:str = '') -> bool:
  global f2_ser
  if image=='':
    image = '../binaries/cq60-prod-test.bin'
  close_serial()
  open_serial(probe_id, f2.serial_timeout_boot)
  prod_test_path = '../binaries/cq60-prod-test.bin'
  with open(image, mode='rb') as file:
    filecontents = file.read()
    for repeat in range(0,10):
      pr.reboot_probe(f2_ser, wait_ack=False)
      if not cq60_probe_boot_from_uart.load_probe_fw(f2_ser, filecontents, 6, True):
        cqlog.debug("Load production FW failed.")
        time.sleep(1)
      else:
        close_serial()
        open_serial(probe_id)
        return True
  close_serial()
  open_serial(probe_id)
  return False


def ble_data_collect(timeout: int = 10) -> Dict[str, Any]:
  ble_data = {}
  f2.ble_enable()
  data = ble.get_raw_bt_data(timeout)
  for pkt in data:
    if pkt["name"]!="CQ60" or pkt["mfc"]!="05CD":
      continue
    if not (pkt["addr"] in list(ble_data.keys())):
      item = { "rssi_max_37": -999, "rssi_max_38": -999, "rssi_max_39": -999, "rssi_avg_37": -999, "rssi_avg_38": -999, "rssi_avg_39": -999, "pkt_cnt_37": 0, "pkt_cnt_38": 0, "pkt_cnt_39": 0 }
    else:
      item = ble_data[pkt["addr"]]

    item["pkt_cnt_"+str(pkt["ch"])] += 1
    item["rssi_avg_"+str(pkt["ch"])] = (item["rssi_avg_"+str(pkt["ch"])]*(item["pkt_cnt_"+str(pkt["ch"])]-1)+pkt["rssi"])/item["pkt_cnt_"+str(pkt["ch"])]
    if pkt["rssi"] > item["rssi_max_"+str(pkt["ch"])]:
      item["rssi_max_"+str(pkt["ch"])] = pkt["rssi"]
    ble_data.update({pkt["addr"]: item})
  f2.charge_enable()
  return ble_data

def ble_data_filter(mac:str, data:Dict) -> Dict[str, Any]:
  ret = { "success": False }
  if mac in list(data.keys()):
    ret["success"] = True
    ret.update(data[mac])
  return ret

def ble_data(data:Dict) -> Dict[str, Any]:
  global f2_ser
  ret = { "success": False }
  mac_data = pd.get_bt_mac_on_probe(f2_ser, print_json=False)
  if mac_data["success"]:
    ret = ble_data_filter(mac_data['mac_addr'], data)
  return ret


def ping_probe_ser(nretries:int = pd.def_nretries) -> Dict[str, Any]:
  global f2_ser
  return pd.check_probe_presence_and_info(f2_ser, nretries=nretries, print_json=False)

def ping_probe(probe_id:str, nretries:int = pd.def_nretries) -> Dict[str, Any]:
  f2.charge_enable()
  open_serial(probe_id)
  f2.comm_enable(probe_id)

  ret = ping_probe_ser(nretries)

  f2.charge_enable(probe_id)
  close_serial()
  return ret


def fw_info_ser(nretries:int = pd.def_nretries) -> Dict[str, Any]:
  global f2_ser
  return pd.get_probe_fw_info(f2_ser, nretries=nretries, print_json=False);

def fw_info(probe_id:str, nretries:int = pd.def_nretries) -> Dict[str, Any]:
  f2.charge_enable()
  open_serial(probe_id)
  f2.comm_enable(probe_id)

  ret = fw_info_ser(nretries=nretries)

  f2.charge_enable(probe_id)
  close_serial()
  return ret


def boot_info_ser(nretries:int = pd.def_nretries) -> Dict[str, Any]:
  global f2_ser
  return pd.get_probe_boot_info(f2_ser, nretries=nretries, print_json=False)

def boot_info(probe_id:str, nretries:int = pd.def_nretries) -> Dict[str, Any]:
  f2.charge_enable()
  open_serial(probe_id)
  f2.comm_enable(probe_id)

  ret = boot_info_ser(nretries=nretries)

  f2.charge_enable(probe_id)
  close_serial()
  return ret


def serv_data_ser(temp:bool = True, nretries:int = pd.def_nretries) -> Dict[str, Any]:
  global f2_ser
  return pd.get_probe_serv_data(f2_ser, temp, nretries=nretries, print_json=False)

def serv_data(probe_id:str, temp:bool = True, nretries:int = pd.def_nretries) -> Dict[str, Any]:
  f2.charge_enable()
  open_serial(probe_id)
  f2.comm_enable(probe_id)

  ret = serv_data_ser(temp=temp, nretries=nretries)

  f2.charge_enable(probe_id)
  close_serial()
  return ret


def get_hw_ser(nretries:int = pd.def_nretries) -> Dict[str, Any]:
  global f2_ser
  return pd.get_probe_hw_info(f2_ser, nretries=nretries, print_json=False)

def get_hw(probe_id:str, nretries:int = pd.def_nretries) -> Dict[str, Any]:
  f2.charge_enable()
  open_serial(probe_id)
  f2.comm_enable(probe_id)

  ret = get_hw_ser(nretries=nretries)

  f2.charge_enable(probe_id)
  close_serial()
  return ret

def set_hw_ser(hw_info_path:str, image:str = '') -> Dict[str, Any]:
  global f2_ser
  global f2_probe_id
  success = False
  with open(hw_info_path) as json_file:
    hw_info = json.load(json_file)
  ping_ret = pd.check_probe_presence_and_info(f2_ser, print_json=False)
  if ping_ret["success"] and ping_ret["probe_mode"]=="Production Test":
    already_in_prod = True
    load_success = True
  else:
    already_in_prod = False
    close_serial() # load_prod_fw re-opens f2_ser
    load_success = load_prod_fw(f2_probe_id, image)
  success = cq60_prod_device_config.set_hw_info_on_probe(f2_ser, hw_info, nretries=10)
  if not already_in_prod:
    pd.reboot(f2_ser)
  return { "success": success }

def set_hw(probe_id:str, hw_info_path:str) -> Dict[str, Any]:
  f2.charge_enable()
  open_serial(probe_id)
  f2.comm_enable(probe_id)

  ret = set_hw_ser(hw_info_path)

  f2.charge_enable(probe_id)
  close_serial()
  return ret


def get_mac_ser(nretries:int = pd.def_nretries) -> Dict[str, Any]:
  global f2_ser
  return pd.get_bt_mac_on_probe(f2_ser, nretries=nretries, print_json=False)

def get_mac(probe_id:str, nretries:int = pd.def_nretries) -> Dict[str, Any]:
  f2.charge_enable()
  open_serial(probe_id)
  f2.comm_enable(probe_id)

  ret = get_mac_ser(nretries=nretries)

  f2.charge_enable(probe_id)
  close_serial()
  return ret

def set_mac_ser(mac:str, image:str = '') -> Dict[str, Any]:
  global f2_ser
  global f2_probe_id
  ping_ret = pd.check_probe_presence_and_info(f2_ser, print_json=False)
  if ping_ret["success"] and ping_ret["probe_mode"]=="Production Test":
    already_in_prod = True
    load_success = True
  else:
    already_in_prod = False
    close_serial() # load_prod_fw re-opens f2_ser
    load_success = load_prod_fw(f2_probe_id, image)
  ret = pd.set_bt_mac_on_probe(f2_ser, mac, print_json=False)
  if not already_in_prod:
    pd.reboot(f2_ser)
  return ret

def set_mac(probe_id:str, mac:str) -> Dict[str, Any]:
  f2.charge_enable()
  open_serial(probe_id)
  f2.comm_enable(probe_id)

  ret = set_mac_ser(mac)

  f2.charge_enable(probe_id)
  close_serial()
  return ret


def get_serial_ser(nretries:int = pd.def_nretries) -> Dict[str, Any]:
  global f2_ser
  return pd.get_serial_on_probe(f2_ser, nretries=nretries, print_json=False)

def get_serial(probe_id:str, nretries:int = pd.def_nretries) -> Dict[str, Any]:
  f2.charge_enable()
  open_serial(probe_id)
  f2.comm_enable(probe_id)

  ret = get_serial_ser(nretries=nretries)

  f2.charge_enable(probe_id)
  close_serial()
  return ret

def set_serial_ser(sn:str, image:str = '') -> Dict[str, Any]:
  global f2_ser
  global f2_probe_id
  ping_ret = pd.check_probe_presence_and_info(f2_ser, print_json=False)
  if ping_ret["success"] and ping_ret["probe_mode"]=="Production Test":
    already_in_prod = True
    load_success = True
  else:
    already_in_prod = False
    close_serial() # load_prod_fw re-opens f2_ser
    load_success = load_prod_fw(f2_probe_id, image)
  ret = pd.set_serial_number_on_probe(f2_ser, sn, print_json=False)
  if not already_in_prod:
    pd.reboot(f2_ser)
  return ret

def set_serial(probe_id:str, sn:str) -> Dict[str, Any]:
  f2.charge_enable()
  open_serial(probe_id)
  f2.comm_enable(probe_id)

  ret = set_serial_ser(sn)

  f2.charge_enable(probe_id)
  close_serial()
  return ret


def get_ble_config_ser(nretries:int = pd.def_nretries) -> Dict[str, Any]:
  global f2_ser
  return pd.get_ble_config_on_probe(f2_ser, nretries=nretries, print_json=False)

def get_ble_config(probe_id:str, nretries:int = pd.def_nretries) -> Dict[str, Any]:
  f2.charge_enable()
  open_serial(probe_id)
  f2.comm_enable(probe_id)

  ret = get_ble_config_ser(nretries=nretries)

  f2.charge_enable(probe_id)
  close_serial()
  return ret

def set_ble_config_ser(ble_config:int, nretries:int = pd.def_nretries) -> Dict[str, Any]:
  global f2_ser
  return pd.set_ble_config_on_probe(f2_ser, ble_config, nretries=nretries, print_json=False)

def set_ble_config(probe_id:str, ble_config:int, nretries:int = pd.def_nretries) -> Dict[str, Any]:
  f2.charge_enable()
  open_serial(probe_id)
  f2.comm_enable(probe_id)

  ret = set_ble_config_ser(ble_config, nretries=nretries)

  f2.charge_enable(probe_id)
  close_serial()
  return ret


def get_serv_ver_ser(nretries:int = pd.def_nretries) -> Dict[str, Any]:
  global f2_ser
  return pd.get_serv_data_version(f2_ser, nretries=nretries, print_json=False)

def get_serv_ver(probe_id:str, nretries:int = pd.def_nretries) -> Dict[str, Any]:
  f2.charge_enable()
  open_serial(probe_id)
  f2.comm_enable(probe_id)

  ret = get_serv_ver_ser(nretries=nretries)

  f2.charge_enable(probe_id)
  close_serial()
  return ret


# def get_ble_test_ser() -> Dict[str, Any]:
#   global f2_ser
#   return pd.get_ble_test_on_probe(f2_ser, print_json=False)
#
# def get_ble_test(probe_id:str) -> Dict[str, Any]:
#   f2.charge_enable()
#   open_serial(probe_id)
#   f2.comm_enable(probe_id)
#
#   ret = get_ble_test_ser()
#
#   f2.charge_enable(probe_id)
#   close_serial()
#   return ret
#
# def set_ble_test_ser(enable:bool, cha:int, intv:int) -> Dict[str, Any]:
#   global f2_ser
#   return pd.set_ble_test_on_probe(f2_ser, enable, cha, intv, print_json=False)
#
# def set_ble_test(probe_id:str, enable:bool, cha:int, intv:int) -> Dict[str, Any]:
#   f2.charge_enable()
#   open_serial(probe_id)
#   f2.comm_enable(probe_id)
#
#   ret = set_ble_test_ser(enable, cha, intv)
#
#   f2.charge_enable(probe_id)
#   close_serial()
#   return ret


def get_prod_flags_ser(nretries:int = pd.def_nretries) -> Dict[str, Any]:
  global f2_ser
  return pd.get_prod_test_flags_on_probe(f2_ser, nretries=nretries, print_json=False)

def get_prod_flags(probe_id:str, nretries:int = pd.def_nretries) -> Dict[str, Any]:
  f2.charge_enable()
  open_serial(probe_id)
  f2.comm_enable(probe_id)

  ret = get_prod_flags_ser(nretries=nretries)

  f2.charge_enable(probe_id)
  close_serial()
  return ret

def set_prod_flags_ser(test_id:int, passed:bool, nretries:int = pd.def_nretries) -> Dict[str, Any]:
  global f2_ser
  return pd.set_prod_test_flags_on_probe(f2_ser, test_id, passed, nretries=nretries, print_json=False)

def set_prod_flags(probe_id:str, test_id:int, passed:bool, nretries:int = pd.def_nretries) -> Dict[str, Any]:
  f2.charge_enable()
  open_serial(probe_id)
  f2.comm_enable(probe_id)

  ret = set_prod_flags_ser(test_id, passed, nretries=nretries)

  f2.charge_enable(probe_id)
  close_serial()
  return ret

def clear_prod_flags_ser(test_id:int, nretries:int = pd.def_nretries) -> Dict[str, Any]:
  global f2_ser
  return pd.clear_prod_test_flags_on_probe(f2_ser, test_id, nretries=nretries, print_json=False)

def clear_prod_flags(probe_id:str, test_id:int, nretries:int = pd.def_nretries) -> Dict[str, Any]:
  f2.charge_enable()
  open_serial(probe_id)
  f2.comm_enable(probe_id)

  ret = clear_prod_flags_ser(test_id, nretries=nretries)

  f2.charge_enable(probe_id)
  close_serial()
  return ret


def get_name_ser(nretries:int = pd.def_nretries) -> Dict[str, Any]:
  global f2_ser
  return pd.get_probe_name(f2_ser, print_json=False, nretries=nretries)

def get_name(probe_id:str, nretries:int = pd.def_nretries) -> Dict[str, Any]:
  f2.charge_enable()
  open_serial(probe_id)
  f2.comm_enable(probe_id)

  ret = get_name_ser(nretries=nretries)

  f2.charge_enable(probe_id)
  close_serial()
  return ret

def set_name_ser(name:str, nretries:int = pd.def_nretries) -> Dict[str, Any]:
  global f2_ser
  return pd.set_probe_name(f2_ser, name, nretries=nretries, print_json=False)

def set_name(probe_id:str, name:str, nretries:int = pd.def_nretries) -> Dict[str, Any]:
  f2.charge_enable()
  open_serial(probe_id)
  f2.comm_enable(probe_id)

  ret = set_name_ser(name, nretries=nretries)

  f2.charge_enable(probe_id)
  close_serial()
  return ret


def get_uptime_ser(nretries:int = pd.def_nretries) -> Dict[str, Any]:
  global f2_ser
  return pd.get_probe_uptime(f2_ser, nretries=nretries, print_json=False)

def get_uptime(probe_id:str, nretries:int = pd.def_nretries) -> Dict[str, Any]:
  f2.charge_enable()
  open_serial(probe_id)
  f2.comm_enable(probe_id)

  ret = get_uptime_ser(nretries=nretries)

  f2.charge_enable(probe_id)
  close_serial()
  return ret


def reboot_ser(nretries:int = pd.def_nretries) -> Dict[str, Any]:
  global f2_ser
  return pd.reboot(f2_ser, nretries=nretries, print_json=False)

def reboot(probe_id:str, nretries:int = pd.def_nretries) -> Dict[str, Any]:
  f2.charge_enable()
  open_serial(probe_id)
  f2.comm_enable(probe_id)

  ret = reboot_ser(nretries=nretries)

  f2.charge_enable(probe_id)
  close_serial()
  return ret


def hybernate_ser(nretries:int = pd.def_nretries) -> Dict[str, Any]:
  global f2_ser
  return pd.hibernate_probe(f2_ser, nretries=nretries, print_json=False)

def hybernate(probe_id:str, nretries:int = pd.def_nretries) -> Dict[str, Any]:
  f2.charge_enable()
  open_serial(probe_id)
  f2.comm_enable(probe_id)

  ret = hybernate_ser(nretries=nretries)

  f2.charge_enable(probe_id)
  close_serial()
  return ret


def fw_update_ser(fw_type:str, file_path:str, nretries:int = pd.def_nretries) -> Dict[str, Any]:
  global f2_ser
  ret = { "success" : False, "fw_update":{}, "reboot":{} }
  for retry in range(0, 10):
    if cq60_probe_fw_update.update_probe_fw(file_path, f2_ser, fw_type):
      ret["fw_update"] = { "success":True, "type": fw_type, "path":file_path }
      ret["reboot"]["success"] = pr.reboot_probe(f2_ser)
      ret["success"] = ret["reboot"]["success"]
      break
    else:
      time.sleep(1)
  return ret

def fw_update(probe_id:str, fw_type:str, file_path:str) -> Dict[str, Any]:
  f2.charge_enable()
  open_serial(probe_id)
  f2.comm_enable(probe_id)

  ret = fw_update_ser(fw_type, file_path)

  f2.charge_enable(probe_id)
  close_serial()
  return ret


def get_config_ser(image:str = '', nretries:int = pd.def_nretries) -> Dict[str, Any]:
  global f2_ser
  global f2_probe_id
  ret = { "success": False }
  close_serial() # load_prod_fw re-opens f2_ser
  if load_prod_fw(probe_id, image=image):
    time.sleep(1)
    ret = cq60_prod_device_config.read_config_from_probe(f2_ser, nretries=nretries)
    pd.reboot(f2_ser)
  return ret

def get_config(probe_id:str, image:str = '', nretries:int = pd.def_nretries) -> Dict[str, Any]:
  f2.charge_enable()
  open_serial(probe_id)
  f2.comm_enable(probe_id)

  ret = get_config_ser(image=image, nretries=nretries)

  f2.charge_enable(probe_id)
  close_serial()
  return ret

def set_config_ser(config_path:str, image:str = '') -> Dict[str, Any]:
  global f2_ser
  global f2_probe_id
  ret = { "success": False }
  ping_ret = pd.check_probe_presence_and_info(f2_ser, print_json=False)
  if ping_ret["success"] and ping_ret["probe_mode"]=="Production Test":
    already_in_prod = True
    load_success = True
  else:
    already_in_prod = False
    close_serial() # load_prod_fw re-opens f2_ser
    load_success = load_prod_fw(f2_probe_id, image)
  with open(config_path) as json_file:
    config_data = json.load(json_file)
  if cq60_prod_device_config.load_config_data_onto_probe(f2_ser, config_data):
    ret = { "success": True }
  if not already_in_prod:
    pd.reboot(f2_ser)
  return ret

def set_config(probe_id:str, config_path:str, image:str = '') -> Dict[str, Any]:
  f2.charge_enable()
  open_serial(probe_id)
  f2.comm_enable(probe_id)

  ret = set_config_ser(config_path, image=image)

  f2.charge_enable(probe_id)
  close_serial()
  return ret


def prodmode_ser(image:str = '') -> Dict[str, Any]:
  global f2_ser
  global f2_probe_id
  ret = { "success": False }
  ping_ret = pd.check_probe_presence_and_info(f2_ser, print_json=False)
  if ping_ret["success"] and ping_ret["probe_mode"]=="Production Test":
    stat = { "success": True }
  else:
    close_serial() # load_prod_fw re-opens ser as global f2_ser
    if load_prod_fw(f2_probe_id, image):
      ret = { "success": True }
  return ret

def prodmode(probe_id:str) -> Dict[str, Any]:
  f2.charge_enable()
  open_serial(probe_id)
  f2.comm_enable(probe_id)

  ret = prodmode_ser()

  f2.charge_enable(probe_id)
  close_serial()
  return ret


def debug_ser(cmd:int, nretries:int = pd.def_nretries) -> Dict[str, Any]:
  global f2_ser
  return pd.debug(f2_ser, cmd, nretries=nretries, print_json=False)

def debug(probe_id:str, cmd:int, nretries:int = pd.def_nretries) -> Dict[str, Any]:
  f2.charge_enable()
  open_serial(probe_id)
  f2.comm_enable(probe_id)

  ret = debug_ser(cmd, nretries=nretries)

  f2.charge_enable(probe_id)
  close_serial()
  return ret



def usage():
  print("Usage:")
  print("  f2_commands.py <probe:A|B|C|D|0|1|2|3> ping probe")
  print("  f2_commands.py <probe:A|B|C|D|0|1|2|3> fw_info")
  print("  f2_commands.py <probe:A|B|C|D|0|1|2|3> boot_info")
  print("  f2_commands.py <probe:A|B|C|D|0|1|2|3> temp_data")
  print("  f2_commands.py <probe:A|B|C|D|0|1|2|3> adc_data")
  print("  f2_commands.py <probe:A|B|C|D|0|1|2|3> get_hw")
  print("  f2_commands.py <probe:A|B|C|D|0|1|2|3> set_hw \"path/to/hw.json\"")
  print("  f2_commands.py <probe:A|B|C|D|0|1|2|3> get_mac")
  print("  f2_commands.py <probe:A|B|C|D|0|1|2|3> set_mac XX:XX:XX:XX:XX:XX\"")
  print("  f2_commands.py <probe:A|B|C|D|0|1|2|3> get_serial")
  print("  f2_commands.py <probe:A|B|C|D|0|1|2|3> set_serial \"SERIAL-NUMBER\"")
  print("  f2_commands.py <probe:A|B|C|D|0|1|2|3> get_ble_config")
  print("  f2_commands.py <probe:A|B|C|D|0|1|2|3> set_ble_config <pkt_mask:0|1|2|3|4|5|7|8|16|19|21|23|27|29|31>")
  print("  f2_commands.py <probe:A|B|C|D|0|1|2|3> get_serv_ver")
#  print("  f2_commands.py <probe:A|B|C|D|0|1|2|3> get_ble_test")
#  print("  f2_commands.py <probe:A|B|C|D|0|1|2|3> set_ble_test <enable:0|1> <channel:0|1|2|3> <interval:#ms>")
  print("  f2_commands.py <probe:A|B|C|D|0|1|2|3> get_prod_flags")
  print("  f2_commands.py <probe:A|B|C|D|0|1|2|3> set_prod_flags <testid:#> <passed:True|False")
  print("  f2_commands.py <probe:A|B|C|D|0|1|2|3> clear_prod_flags <testid:#>")
  print("  f2_commands.py <probe:A|B|C|D|0|1|2|3> get_name")
  print("  f2_commands.py <probe:A|B|C|D|0|1|2|3> set_name \"new name\"")
  print("  f2_commands.py <probe:A|B|C|D|0|1|2|3> get_uptime")
  print("  f2_commands.py <probe:A|B|C|D|0|1|2|3> reboot")
  print("  f2_commands.py <probe:A|B|C|D|0|1|2|3> hibernate")
  print("  f2_commands.py <probe:A|B|C|D|0|1|2|3> fw_update <type:app|btl> \"path/to/fw/file.img\"")
  print("  f2_commands.py <probe:A|B|C|D|0|1|2|3> get_config")
  print("  f2_commands.py <probe:A|B|C|D|0|1|2|3> set_config \"path/to/config.json\"")
  print("  f2_commands.py <probe:A|B|C|D|0|1|2|3> prodmode")
  print("  f2_commands.py <probe:A|B|C|D|0|1|2|3> ble_data")

if __name__ == "__main__":

  # cqlog.set_debug()

  if len(sys.argv) >= 3:
    probe_ids = str(sys.argv[1]).upper()
    cmd_type = sys.argv[2]
  else:
    cqlog.error("Invalid arguments")
    usage()
    sys.exit()

  if 'ble_data' in cmd_type:
    if len(sys.argv)==4:
      timeout = int(sys.argv[3])
    else:
      timeout = 10
    data_ble = ble_data_collect(timeout)

  if probe_ids == '0123' or probe_ids == 'ABCD':
    f2.reset_leds()
    f2.charge_enable()
    time.sleep(0.1)

  multiprobe = len(probe_ids) > 1
  multiret = { "success":True }

  for probe_id_x in probe_ids:
    if probe_id_x in '0123':
      probe_id = 'ABCD'[int(probe_id_x)]
    else:
      probe_id = probe_id_x

    if probe_id not in "ABCD":
      continue

    # turn on both LEDs to indicate which probe is being tested
    f2.reset_leds()

    f2.charge_enable()

    open_serial(probe_id)

    f2.comm_enable(probe_id)
  #   time.sleep(1.0)

    f2.set_led("PROBE_LED_Rn_"+str(f2.probe_num_map[probe_id]), 1)
    f2.set_led("PROBE_LED_Gn_"+str(f2.probe_num_map[probe_id]), 1)
    f2.set_led("PROBE_LED_Bn_"+str(f2.probe_num_map[probe_id]), 1)

    if cmd_type:
      try:
        if 'ping_probe' in cmd_type:
          if len(sys.argv) > 3:
            retries = int(sys.argv[3])
          else:
            retries = pd.def_nretries
          ret = ping_probe_ser(nretries=retries)

        elif 'fw_info' in cmd_type:
          if len(sys.argv) > 3:
            retries = int(sys.argv[3])
          else:
            retries = pd.def_nretries
          ret = fw_info_ser(nretries=retries)

        elif 'boot_info' in cmd_type:
          if len(sys.argv) > 3:
            retries = int(sys.argv[3])
          else:
            retries = pd.def_nretries
          ret = boot_info_ser(nretries=retries)

        elif 'serv_data' in cmd_type or \
            'temp_data' in cmd_type:
          if len(sys.argv) > 3:
            retries = int(sys.argv[3])
          else:
            retries = pd.def_nretries
          ret = serv_data_ser(nretries=retries)

        elif 'adc_data' in cmd_type:
          if len(sys.argv) > 3:
            retries = int(sys.argv[3])
          else:
            retries = pd.def_nretries
          ret = serv_data_ser(temp=False, nretries=retries)

        elif 'get_hw' in cmd_type:
          if len(sys.argv) > 3:
            retries = int(sys.argv[3])
          else:
            retries = pd.def_nretries
          ret = get_hw_ser(nretries=retries)

        elif 'set_hw' in cmd_type:
          hw_info_path = sys.argv[3]
          if len(sys.argv) > 4:
            image = sys.argv[4]
          else:
            image = ''
          ret = set_hw_ser(hw_info_path, image=image)

        elif 'get_mac' in cmd_type:
          if len(sys.argv) > 3:
            retries = int(sys.argv[3])
          else:
            retries = pd.def_nretries
          ret = get_mac_ser(nretries=retries)

        elif 'set_mac' in cmd_type:
          mac = sys.argv[3]
          if len(sys.argv) > 4:
            image = sys.argv[4]
          else:
            image = ''
          ret = set_mac_ser(mac, image=image)

        elif 'get_serial' in cmd_type:
          if len(sys.argv) > 3:
            retries = int(sys.argv[3])
          else:
            retries = pd.def_nretries
          ret = get_serial_ser(nretries=retries)

        elif 'set_serial' in cmd_type:
          sn = sys.argv[3]
          if len(sys.argv) > 4:
            image = sys.argv[4]
          else:
            image = ''
          ret = set_serial_ser(sn, image=image)

        elif 'get_ble_config' in cmd_type:
          if len(sys.argv) > 3:
            retries = int(sys.argv[3])
          else:
            retries = pd.def_nretries
          ret = get_ble_config_ser(nretries=retries)

        elif 'set_ble_config' in cmd_type:
          ble_config = int(sys.argv[3])
          if len(sys.argv) > 4:
            retries = int(sys.argv[4])
          else:
            retries = pd.def_nretries
          ret = set_ble_config_ser(ble_config, nretries=retries)

        elif 'get_serv_ver' in cmd_type:
          if len(sys.argv) > 3:
            retries = int(sys.argv[3])
          else:
            retries = pd.def_nretries
          ret = get_serv_ver_ser(nretries=retries)

  #       elif 'get_ble_test' in cmd_type:
  #         if len(sys.argv) > 3:
  #           retries = int(sys.argv[3])
  #         else:
  #           retries = pd.def_nretries
  #         ret = get_ble_test_ser(nretries=retries)
  #
  #       elif 'set_ble_test' in cmd_type:
  #         enable = int(sys.argv[3])
  #         cha = int(sys.argv[4])
  #         intv = int(sys.argv[5])
  #         if len(sys.argv) > 6:
  #           retries = int(sys.argv[6])
  #         else:
  #           retries = pd.def_nretries
  #         ret = get_ble_test_ser(enable, cha, intv, nretries=retries)

        elif 'get_prod_flags' in cmd_type:
          if len(sys.argv) > 3:
            retries = int(sys.argv[3])
          else:
            retries = pd.def_nretries
          ret = get_prod_flags_ser(nretries=retries)

        elif 'set_prod_flags' in cmd_type:
          test_id = int(sys.argv[3])
          passed = sys.argv[4] == 'True'
          if len(sys.argv) > 5:
            retries = int(sys.argv[5])
          else:
            retries = pd.def_nretries
          ret = set_prod_flags_ser(test_id, passed, nretries=retries)

        elif 'clear_prod_flags' in cmd_type:
          test_id = int(sys.argv[3])
          if len(sys.argv) > 4:
            retries = int(sys.argv[4])
          else:
            retries = pd.def_nretries
          ret = clear_prod_flags_ser(test_id, nretries=retries)

        elif 'get_name' in cmd_type:
          if len(sys.argv) > 3:
            retries = int(sys.argv[3])
          else:
            retries = pd.def_nretries
          ret = get_name_ser(nretries=retries)

        elif 'set_name' in cmd_type:
          name = sys.argv[3]
          if len(sys.argv) > 4:
            retries = int(sys.argv[4])
          else:
            retries = pd.def_nretries
          ret = set_name_ser(name, nretries=retries)

        elif 'get_uptime' in cmd_type:
          if len(sys.argv) > 3:
            retries = int(sys.argv[3])
          else:
            retries = pd.def_nretries
          ret = get_uptime_ser(nretries=retries)

        elif 'reboot' in cmd_type:
          if len(sys.argv) > 3:
            retries = int(sys.argv[3])
          else:
            retries = pd.def_nretries
          ret = reboot_ser(nretries=retries)

        elif 'hibernate' in cmd_type or \
            'sleep' in cmd_type:
          if len(sys.argv) > 3:
            retries = int(sys.argv[3])
          else:
            retries = pd.def_nretries
          ret = hybernate_ser(nretries=retries)

        elif 'fw_update' in cmd_type:
          fw_type = sys.argv[3]
          file_path = sys.argv[4]
          ret = fw_update_ser(fw_type, file_path)

        elif 'get_config' in cmd_type:
          if len(sys.argv) > 3:
            image = sys.argv[3]
          else:
            image = ''
          if len(sys.argv) > 4:
            retries = int(sys.argv[4])
          else:
            retries = pd.def_nretries
          ret = get_config_ser(image=image, nretries=retries)

        elif 'set_config' in cmd_type:
          config_path = sys.argv[3]
          if len(sys.argv)>4:
            image = sys.argv[4]
          else:
            image = ''
          ret = set_config_ser(config_path, image=image)

        elif 'prodmode' in cmd_type:
          if len(sys.argv) > 3:
            image = sys.argv[3]
          else:
            image = ''
          ret = prodmode_ser(image=image)

        elif 'ble_data' in cmd_type:
          ret = ble_data(data_ble)

        elif 'debug' in cmd_type:
          cmd = sys.argv[3]
          ret = debug_ser(cmd)

        else:
          usage()

      except Exception as e:
        cqlog.error("command failed", e)

    f2.set_led("PROBE_LED_Rn_"+str(f2.probe_num_map[probe_id]), 0)
    f2.set_led("PROBE_LED_Gn_"+str(f2.probe_num_map[probe_id]), 0)
    f2.set_led("PROBE_LED_Bn_"+str(f2.probe_num_map[probe_id]), 0)
    f2.charge_enable(probe_id)

    close_serial()

    if multiprobe:
      multiret.update({probe_id_x: ret})
      if not ret['success']:
        multiret['success'] = False
    else:
      cqlog.log_json(ret)

  if multiprobe and 'ble_data' in cmd_type:
    multiret['success'] = True   # test is success, may have individual failures

  if multiprobe:
    cqlog.log_json(multiret)

  sys.exit()
