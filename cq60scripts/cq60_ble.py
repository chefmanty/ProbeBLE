#!/usr/bin/python3
import sys
import os
import asyncio
from asyncio.tasks import sleep
from bleak import BleakScanner
from bleak.backends.device import BLEDevice
from bleak.backends.scanner import AdvertisementData
import struct
import threading
import time, datetime
from typing import Dict
from typing import Any
from typing import List
import re
import serial
import json
import subprocess
from .cqpy import cqlog

ble_addr_filter = []
ble_data = {}
unique_addrs = []

PKT_SERV_VER_100 = 0x1000
PKT_SERV_VER_200 = 0x2000
PKT_SERV_VER_300 = 0x3000
PKT_SERV_VER_400 = 0x4000
PKT_SERV_VER_500 = 0x5000

PKT_SERV_NAME     = 0
PKT_SERV_TEMP     = 1
PKT_SERV_ADC      = 2
PKT_SERV_UPTIME   = 3
PKT_SERV_MAC      = 3
PKT_SERV_HW_INFO  = 4

CONTENTS_TEMP = 0
CONTENTS_ADC  = 1
CONTENTS_BOTH = 2

# SERIAL_PORT_nRF52840 = "/dev/ttyACM0"

# def reset_dongle():
#   devcmd='udevadm info -n '+SERIAL_PORT_nRF52840+' | grep DEVPATH'
#   dev=subprocess.run(devcmd, shell=True, text=True, capture_output=True).stdout.split('/')[-4]
#   resetcmd="sudo -- sh -c 'echo {0:s} > /sys/bus/usb/drivers/usb/unbind; echo {0:s} > /sys/bus/usb/drivers/usb/bind'".format(dev)
#   cqlog.debug(resetcmd)
#   output=subprocess.run(resetcmd, shell=True, text=True, capture_output=True).stdout
#   time.sleep(0.25)

def str_time():
  now_str = datetime.datetime.now().strftime("%m/%d/%Y %H:%M:%S")
  return now_str

def bytes_to_mac(data:bytearray) -> str:
  if len(data) != 6:
    # cqlog.error("Invalid MAC bytearray")
    return ""

  return "{0:02X}:{1:02X}:{2:02X}:{3:02X}:{4:02X}:{5:02X}".format(data[0], data[1], data[2], data[3], data[4], data[5])

def decode_name_1(data:bytearray) -> Dict[str, Any]:
  name, cnt, crc = struct.unpack('<'+str(len(data)-4)+'sHH', data)
  ret = { 'name':name.decode("utf-8"), 'cnt':cnt, 'crc':crc }
  # cqlog.debug_json(ret)
  return ret

def decode_name_4(data:bytearray) -> Dict[str, Any]:
  name, crc = struct.unpack('<12sH', data)
  name = name.decode("utf-8")
  name = name.replace('\00', '')
  ret = { 'name':name, 'crc':crc }
  # cqlog.debug_json(ret)
  return ret

def decode_temp_1(data:bytearray) -> Dict[str, Any]:
  ver, code, bat, socT, intT, ambT, cnt, crc = struct.unpack('<BBBBHHHH', data)
  ret = { 'ver':ver, 'code':code, 'bat':bat, 'socT':socT, 'intT':intT, 'ambT':ambT, 'cnt':cnt, 'crc':crc }
  # cqlog.debug_json(ret)
  return ret

def decode_temp_2(data:bytearray) -> Dict[str, Any]:
  mac = bytes_to_mac(data[:6])
  bat, socT, intT, ambT, cnt, crc = struct.unpack('<BBHHHH', data[6:])
  ret = { 'mac':mac, 'batV':bat/100, 'socT':socT, 'intT':intT, 'ambT':ambT, 'cnt':cnt, 'crc':crc }
  # cqlog.debug_json(ret)
  return ret

def decode_temp_3(data:bytearray) -> Dict[str, Any]:
  mac = bytes_to_mac(data[:6])
  bat, socT, intT, ambT, cnt, crc = struct.unpack('<BBHHHH', data[6:])
  ret = { 'mac':mac, 'bat':bat, 'socT':socT, 'intT':intT, 'ambT':ambT, 'cnt':cnt, 'crc':crc }
  # cqlog.debug_json(ret)
  return ret

def decode_temp_4(data:bytearray) -> Dict[str, Any]:
  bat, soc_t, amb_t, int_t, tip1_t, tip2_t, tip3_t, ext1_t, crc = struct.unpack('<BBhhhhhhH', data)
  ret = { 'bat':bat, 'soc_t':soc_t, 'amb_t':amb_t/10, 'int_t':int_t/10, 'tip1_t':tip1_t/10, 'tip2_t':tip2_t/10, 'tip3_t':tip3_t/10, 'ext1_t':ext1_t/10, 'crc':crc }
  # cqlog.debug_json(ret)
  return ret

def decode_temp_5(data:bytearray) -> Dict[str, Any]:
  amb_t, int_t, tip1_t, tip2_t, tip3_t, tip4_t, ext1_t, crc = struct.unpack('<hhhhhhhH', data)
  ret = { 'amb_t':amb_t/10, 'int_t':int_t/10, 'tip1_t':tip1_t/10, 'tip2_t':tip2_t/10, 'tip3_t':tip3_t/10, 'tip4_t':tip4_t/10, 'ext1_t':ext1_t/10, 'crc':crc }
  # cqlog.debug_json(ret)
  return ret

def decode_adc_1(data:bytearray) -> Dict[str, Any]:
  ver, code, batt_cv, socT, tip_x_0v9, amb_x_0v9, ref_x_0v9, cnt, crc = struct.unpack('<BBBBHHHH', data)
  ret = { 'ver':ver, 'code':code, 'batV':batt_cv/100, 'tip_x_0v9':tip_x_0v9, 'amb_x_0v9':amb_x_0v9, 'ref_x_0v9':ref_x_0v9, 'cnt':cnt, 'crc':crc }
  # cqlog.debug_json(ret)
  return ret

def decode_adc_3(data:bytearray) -> Dict[str, Any]:
  ver, code, batt_mv, tip_x_0v9, amb_x_0v9, ref_x_0v9, cnt, crc = struct.unpack('<BBHHHHH', data)
  ret = { 'ver':ver, 'code':code, 'batV':batt_mv/1000, 'tip_x_0v9':tip_x_0v9, 'amb_x_0v9':amb_x_0v9, 'ref_x_0v9':ref_x_0v9, 'cnt':cnt, 'crc':crc }
  # cqlog.debug_json(ret)
  return ret

def decode_uptime_3(data:bytearray) -> Dict[str, Any]:
  address = bytes_to_mac(data[0:6])
  bat, soc_t, int_t, amb_t, uptime = struct.unpack('<BBhhI', data[6:])
  ret = { 'address':address, 'bat':bat, 'soc_t':soc_t, 'int_t':int_t/10, 'amb_t':amb_t/10, 'uptime':uptime/10 }
  # cqlog.debug_json(ret)
  return ret

def decode_mac_4(data:bytearray) -> Dict[str, Any]:
  address = bytes_to_mac(data[0:6])
  crc = struct.unpack('<H', data[6:])
  ret = { 'address':address, 'crc':crc }
  # cqlog.debug_json(ret)
  return ret

def decode_mac_5(data:bytearray) -> Dict[str, Any]:
  address = bytes_to_mac(data[0:6])
  bat, soc_t, hw_ver, code, fw_ver_major, fw_ver_minor, fw_ver_patch, crc = struct.unpack('<BBBBBBBH', data[6:])
  ret = { 'address':address, 'bat':bat, 'soc_t':soc_t, 'hw_ver':hw_ver, 'probe_number':code>>4, 'probe_color':(code>>1) & 7, 'probe_size':code & 1, 'fw_ver':str(fw_ver_major)+"."+str(fw_ver_minor)+"."+str(fw_ver_patch), 'crc':crc }
  # cqlog.debug_json(ret)
  return ret

def decode_hw_info_3(data:bytearray) -> Dict[str, Any]:
  hw_ver, probe_number, probe_color, probe_size, fw_ver_major, fw_ver_minor, fw_ver_patch, fw_git_add, fw_git_hash = struct.unpack('<BBBBBBBBI', data)
  fw_ver = str(fw_ver_major)+"."+str(fw_ver_minor)+"."+str(fw_ver_patch)
  if fw_git_add > 0:
    fw_ver += "."+str(fw_git_add)
  if fw_git_hash > 0:
    fw_ver += "+g{0:08X}".format(fw_git_hash)
  ret = { 'hw_ver':hw_ver, 'probe_number':probe_number, 'probe_color':probe_color, 'probe_size':probe_size, 'fw_ver':fw_ver }
  # cqlog.debug_json(ret)
  return ret

def decode_hw_info_4(data:bytearray) -> Dict[str, Any]:
  hw_ver, probe_number, probe_color, probe_size, fw_ver_major, fw_ver_minor, fw_ver_patch, fw_git_add, fw_git_hash, crc = struct.unpack('<BBBBBBBBIH', data)
  fw_ver = str(fw_ver_major)+"."+str(fw_ver_minor)+"."+str(fw_ver_patch)
  if fw_git_add > 0:
    fw_ver += "."+str(fw_git_add)
  if fw_git_hash > 0:
    fw_ver += "g{0:08X}".format(fw_git_hash)
  ret = { 'hw_ver':hw_ver, 'probe_number':probe_number, 'probe_color':probe_color, 'probe_size':probe_size, 'fw_ver':fw_ver, 'crc':crc }
  # cqlog.debug_json(ret)
  return ret

def decode(serv_id: int, data:bytearray) -> Dict[str, Any]:
  ret = { 'serv_id':"0x{0:04X}".format(serv_id) }
  serv_num = serv_id & 0x000F
  serv_ver = serv_id & 0xFFF0

  # cqlog.debug("serv_num: {0:d}".format(serv_num))
  # cqlog.debug("serv_ver: 0x{0:04X}".format(serv_ver))

  if serv_num == PKT_SERV_NAME:
    if serv_ver <= PKT_SERV_VER_300:
      ret.update(decode_name_1(data))
    if serv_ver <= PKT_SERV_VER_500:
      ret.update(decode_name_4(data))

  if serv_num == PKT_SERV_TEMP:
    if serv_ver == PKT_SERV_VER_100:
      ret.update(decode_temp_1(data))
    if serv_ver == PKT_SERV_VER_200:
      ret.update(decode_temp_2(data))
    if serv_ver == PKT_SERV_VER_300:
      ret.update(decode_temp_3(data))
    if serv_ver == PKT_SERV_VER_400:
      ret.update(decode_temp_4(data))
    if serv_ver == PKT_SERV_VER_500:
      ret.update(decode_temp_5(data))

  if serv_num == PKT_SERV_ADC:
    if serv_ver <= PKT_SERV_VER_200:
      ret.update(decode_adc_1(data))
    if serv_ver == PKT_SERV_VER_300:
      ret.update(decode_adc_3(data))

  if serv_num == PKT_SERV_UPTIME:
    if serv_ver == PKT_SERV_VER_300:
      ret.update(decode_uptime_3(data))

  if serv_num == PKT_SERV_MAC:
    if serv_ver == PKT_SERV_VER_400:
      ret.update(decode_mac_4(data))
    if serv_ver == PKT_SERV_VER_500:
      ret.update(decode_mac_5(data))

  if serv_num == PKT_SERV_HW_INFO:
    if serv_ver == PKT_SERV_VER_300:
      ret.update(decode_hw_info_3(data))
    if serv_ver <= PKT_SERV_VER_500:
      ret.update(decode_hw_info_4(data))

  # if len(ret) == 1:
  #   cqlog.error("Unrecognized serv_id: 0x{0:04X}".format(serv_id))

  return ret

def detection_callback(device: BLEDevice, advertisement_data: AdvertisementData):
  global ble_data_lock

  if device.name is None:
    return

  if not "CQ60" in device.name:
    # cqlog.debug("skip device.name:", device.name)
    return

  if len(ble_addr_filter) > 0 and device.address not in ble_addr_filter:
    # cqlog.debug("skip device.address:", device.address)
    return

  #print('Addr:', device.address, "RSSI:", device.rssi)
  if not advertisement_data.manufacturer_data:
    # cqlog.debug("skip no manufacturer data")
    return

  timestamp = str_time()

  # cqlog.log(device)
  # cqlog.log(advertisement_data)

  # cqlog.debug("device.address:", device.address)
  with ble_data_lock:
    if device.address not in unique_addrs:
      unique_addrs.append(device.address)
      ble_data[device.address] = { 'updated':False, 'timestamp':"" }

  for data_id in advertisement_data.manufacturer_data:
    if data_id != 0x05CD:
      # cqlog.debug("skip data_id:", data_id)
      continue

    mfc_data = advertisement_data.manufacturer_data[data_id]
    mfc_data_len = len(mfc_data)
    unpacking_str = '<H' + str(mfc_data_len - 2) + 's'
    serv_id, data = struct.unpack(unpacking_str, mfc_data)

    # cqlog.debug("serv_id:", hex(serv_id))
    # cqlog.debug("len(data):", len(data))
    # cqlog.debug_pkt("data:", data)

    pkt = decode(serv_id, data)
    # cqlog.debug("serv_id:", hex(serv_id), "pkt:", pkt)
    with ble_data_lock:
      ble_data[device.address]['addr'] = device.address
      if hasattr(advertisement_data, 'rssi'):
        ble_data[device.address]['rssi'] = advertisement_data.rssi
      else:
        ble_data[device.address]['rssi'] = device.rssi
      for val_name in pkt:
        ble_data[device.address][val_name] = pkt[val_name]
      ble_data[device.address]['updated'] = True
      # if (serv_id & 0x0F) in [ PKT_SERV_TEMP, PKT_SERV_ADC ]:
      ble_data[device.address]['timestamp'] = timestamp
      # cqlog.debug(ble_data[device.address])

temp_subs = {
  '3276.3': '      ',
  '3276.4': '   LOW',
  '3276.5': '  OPEN',
  '3276.6': ' SHORT',
  '3276.7': '  FAIL'
}

def myfmt(key:str, data:Dict, format:str, default:str, subs:Dict = {}):
  ret = default
  if key in data.keys():
    ret = format.format(data[key])
  if ret in subs.keys():
    ret = subs[ret]
  return ret

def logger_thread():
  global ble_data_lock
  global stop
  global ble_data
  global unique_addrs
  global contents
  global log_time

  ble_data_local = {}

  try:
    while not stop:
      time.sleep(log_time)
      with ble_data_lock:
        # make local copy
        unique_addrs_local = unique_addrs
        for addr in unique_addrs:
          ble_data_local[addr] = ble_data[addr].copy()
          ble_data[addr]['updated'] = False

      for addr in unique_addrs_local:
        data = ble_data_local[addr]
        if not data['updated']:
          continue
        line  = myfmt('timestamp',    data, "{0:19s}",  "                   ") + ", " + \
                myfmt('addr',         data, "{0:17s}",  "                 ")   + ", " + \
                myfmt('rssi',         data, "{0:4d}",   "    ")                + ", " + \
                myfmt('serv_id',      data, "{0:6s}",   "      ")              + ", " + \
                myfmt('bat',          data, "{0:3d}",   "   ")                 + ", " + \
                myfmt('soc_t',        data, "{0:3d}",   "   ")                 + ", " + \
                myfmt('amb_t',        data, "{0:6.1f}", "      ", temp_subs)   + ", " + \
                myfmt('int_t',        data, "{0:6.1f}", "      ", temp_subs)   + ", " + \
                myfmt('tip1_t',       data, "{0:6.1f}", "      ", temp_subs)   + ", " + \
                myfmt('tip2_t',       data, "{0:6.1f}", "      ", temp_subs)   + ", " + \
                myfmt('tip3_t',       data, "{0:6.1f}", "      ", temp_subs)   + ", " + \
                myfmt('tip4_t',       data, "{0:6.1f}", "      ", temp_subs)   + ", " + \
                myfmt('ext1_t',       data, "{0:6.1f}", "      ", temp_subs)   + ", " + \
                myfmt('name',         data, "{0:16s}",  "                ")    + ", " + \
                myfmt('hw_ver',       data, "{0:2d}",   "  ")                  + ", " + \
                myfmt('probe_number', data, "{0:1d}",   " ")                   + ", " + \
                myfmt('probe_color',  data, "{0:1d}",   " ")                   + ", " + \
                myfmt('probe_size',   data, "{0:1d}",   " ")

        cqlog.log(line)
          # cqlog.debug(data)
  except KeyboardInterrupt:
    sys.exit()

# def parse_raw_bt_data(data:str) -> Dict[str,any]:
#   ret = {}
#   try:
#     regex_match = re.match(r".*(\{.+\})", data, flags=re.M | re.S)
#     if regex_match and regex_match.group(1):
#       ret = json.loads(regex_match.group(1))
#   except Exception as e:
#     cqlog.debug(e)  # happens occasionally because of mal-formated lines from dongle, so just ignore
#     cqlog.debug(data)
#
#   return ret

# def get_raw_bt_data(timeout:int = 10, serial_port:str = SERIAL_PORT_nRF52840) -> List[Dict[str, any]]:
#   data = []
#
#   reset_dongle() # dongle sometimes stops responding.  Try reinitializing before opening
#
#   try:
#     ser = serial.Serial(serial_port, baudrate=921600, timeout=0.01)
#   except Exception as e:
#     cqlog.log_error(e)
#     sys.exit()
#
#   start_time = datetime.datetime.now()
#   while (datetime.datetime.now() - start_time).total_seconds() <= timeout:
#     bt_raw_data = ser.read(1000)
#     if len(bt_raw_data) < 2:
#       continue
#
#     bt_lines = bt_raw_data.decode("ascii").splitlines()
#     for bt_line in bt_lines:
#         if len(bt_line) <= 3:
#           continue
#         bt_data = parse_raw_bt_data(bt_line)
#         # cqlog.debug(bt_line)
#         # cqlog.log_json(decode())
#         if bt_data and ('name' in bt_data) and (bt_data['name']=='CQ60'):
#           data.append(bt_data)
#
#   ser.close()
#   return data

log_time = 2
scan_time = 0.4

if __name__ == "__main__":
  contents = CONTENTS_TEMP

  for arg in sys.argv[1:]:
    if ':' in arg:
      ble_addr_filter.append(arg)
    else:
      log_time = float(arg)
      scan_time = max(0.4, min(10.0, log_time/5))

  if len(ble_addr_filter) > 0:
    cqlog.log("running with BLE address filter: ", ble_addr_filter)

  cqlog.set_debug()
  ble_data_lock = threading.Lock()

  scanner = BleakScanner(detection_callback = detection_callback)
  async def scan_for_ble_devices():
    await scanner.start()
    await asyncio.sleep(scan_time)
    await scanner.stop()

  stop = False
  log_thread = threading.Thread(target=logger_thread, name="CQ60-LOGGING", args=[])
  log_thread.start()

  cqlog.log("Timestamp,           MAC,               rssi, BLESVC, Bat, SOC,    Amb,    Int,   Tip1,   Tip2,   Tip3,   Tip4,   Ext1, Name,             HW, #, C, S")

  try:
    while log_thread.is_alive():
      loop = asyncio.get_event_loop()
      loop.run_until_complete(scan_for_ble_devices())
  except KeyboardInterrupt:
    stop = True
    while log_thread.is_alive():
      time.sleep(0.1)
    sys.exit()


