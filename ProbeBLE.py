#!/bin//python3
import sys
import time
from datetime import datetime
import simplepyble
import re
import os

from cq60scripts import cq60_ble
from cq60scripts.cqpy import cqlog
import queue
from typing import Dict
import struct
import threading

from PyQt5 import QtWidgets
from PyQt5.QtWidgets import QWidget, QHBoxLayout, QVBoxLayout, QGridLayout, QTableWidget, QTableWidgetItem, QAbstractItemView, QSizePolicy, QMenu, QAction, QHeaderView, QAbstractScrollArea
from DataManager import DataManager
from DataTableWidget import DataTableWidget
from DataDetailsTableWidget import DataDetailsTableWidget
from StripChartWidget import StripChartWidget
from DataTypes import DataTypes

# ble_addr_filter = ['ff:00:00:00:00:01','ff:00:00:00:00:02','ff:00:00:00:00:03','ff:00:00:00:00:04','ff:00:00:00:00:05','ff:00:00:00:00:06','ff:00:00:00:00:07','ff:00:00:00:00:08']
ble_addr_filter = []
ble_data = {}
unique_addrs = []
log_time = 2
scan_time = 0.4

ble_queue = queue.Queue()

def scan_data_callback(peripheral):
  global count
  global ble_addr_filter
  if "CQ60" not in peripheral.identifier():
    return
  if len(ble_addr_filter) > 0 and peripheral.address() not in ble_addr_filter:
    return
  manufacturer_data = peripheral.manufacturer_data()
  if not manufacturer_data:
    return

  timestamp = time.time()
  for mfc_id, mfc_data in manufacturer_data.items():
    if mfc_id != 0x05CD:
      continue
    mfc_data_len = len(mfc_data)
    unpacking_str = '<H' + str(mfc_data_len - 2) + 's'
    serv_id, data = struct.unpack(unpacking_str, mfc_data)
    pkt = cq60_ble.decode(serv_id, data)
    pkt_addr = peripheral.address()
    pkt_data = {'time': timestamp, 'rssi': peripheral.rssi()}
    for key in pkt:
      pkt_data[key] = pkt[key]
    ble_queue.put((pkt_addr, pkt_data))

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

CSV_HEADER = "Timestamp,             MAC,               rssi, BLESVC, Bat, SOC,    Amb,    Int,   Tip1,   Tip2,   Tip3,   Tip4,   Ext1, Name,             HW, #, C, S"

# One open CSV file per device that is currently logging (keyed by MAC address).
log_files = {}

def device_log_path(addr, data):
  mac = addr.replace(':', '-')  # colons are illegal in Windows filenames
  name = re.sub(r'[^A-Za-z0-9_-]', '_', data.get('name') or '').strip('_')
  path = datetime.now().strftime("logs/ProbeBLE_%Y%m%d_%H%M%S_%f_") + mac
  if name:
    path += "_" + name
  return path + ".csv"

def open_device_log(addr, data):
  try:
    f = open(device_log_path(addr, data), 'w')
    f.write(CSV_HEADER + "\n")
    f.flush()
    return f
  except Exception as e:
    cqlog.error("Could not open log for {0}: {1}".format(addr, e))
    return None

def close_device_log(addr):
  f = log_files.pop(addr, None)
  if f is not None:
    f.flush()
    f.close()

def printData(f, addr, data):
  line  = DataTypes.format(DataTypes.Types.TIMESTAMP_10THS, data['time'])+ ", " + \
          addr+", " + \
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
  print(line)
  f.write(line + "\n")
  f.flush()

stop = False
def process_loop():
  global dm
  global stop
  global ble_queue
  global ble_addr_filter
  global data

  while not stop:
    while not ble_queue.empty():
      d = ble_queue.get()
      new_addr, new_data = d
      if new_addr not in data:
        data[new_addr] = {}
      for key in new_data:
        if key.endswith('_t') and new_data[key]==3276.3:
          new_data[key] = None
        else:
          data[new_addr][key] = new_data[key]
      dm.appendData(new_addr, new_data, new_data['time'])

      if data[new_addr].get('_log', False):
        if new_addr not in log_files:
          f = open_device_log(new_addr, data[new_addr])
          if f is not None:
            log_files[new_addr] = f
        if new_addr in log_files:
          printData(log_files[new_addr], new_addr, data[new_addr])
      elif new_addr in log_files:   # logging just stopped for this device
        close_device_log(new_addr)
    #for addr in data:
    #  if data[addr].get('_hidden', False) or addr in ble_addr_filter:
    #    ble_addr_filter.append(addr)
    #  elif data[addr].get('_hidden', True) and addr in ble_addr_filter:
    #    ble_addr_filter.remove(addr)
    # scw[0].update()
    time.sleep(0.5)
  adapter.scan_stop()


if __name__ == '__main__':
  cqlog.set_debug(False)

  if len(sys.argv)>1:
    for v in sys.argv[1:]:
      if re.fullmatch("[0-9a-f][0-9a-f]:[0-9a-f][0-9a-f]:[0-9a-f][0-9a-f]:[0-9a-f][0-9a-f]:[0-9a-f][0-9a-f]:[0-9a-f][0-9a-f]", v.lower()):
        ble_addr_filter.append(v.lower())
      else:
        cqlog.error("Invalid arguments")
        exit()
  if len(ble_addr_filter):
    print(ble_addr_filter)
  os.makedirs("logs", exist_ok=True)

  app = QtWidgets.QApplication(sys.argv)
  w = QWidget()
  w.setWindowTitle('ProbeBLE v1.0.0')

  dm = DataManager(['rssi', 'bat', 'soc_t', 'amb_t', 'int_t', 'tip1_t', 'tip2_t', 'tip3_t', 'tip4_t', 'ext1_t'])

  cols = { 'mac':   { 'name': "MAC",          'rdonly':True,  'type':DataTypes.Types.STRING},
           'desc':  { 'name': "Description",  'rdonly':False, 'type':DataTypes.Types.STRING},
           'name':  { 'name': "Name",         'rdonly':True,  'type':DataTypes.Types.STRING},
           'rssi':  { 'name': "RSSI",         'rdonly':True,  'type':DataTypes.Types.INTEGER},
           'int_t': { 'name': "Food (°C)",    'rdonly':True,  'type':DataTypes.Types.TEMP},
           'amb_t': { 'name': "Amb (°C)",     'rdonly':True,  'type':DataTypes.Types.TEMP},
           'time':  { 'name': "Update Time",  'rdonly':True,  'type':DataTypes.Types.TIMEDELTA}
  }
  data = {}
  selected = {}
  dtw = DataTableWidget(cols, data, selected)

  details = {
    'time':         { 'name':"Update Time",        'type':DataTypes.Types.TIMEDELTA, 'graphable': False, 'editable': False},
    'desc':         { 'name':"Description",        'type':DataTypes.Types.STRING,    'graphable': False, 'editable': True},
    'name':         { 'name':"Name",               'type':DataTypes.Types.STRING,    'graphable': False, 'editable': False},
    'rssi':         { 'name':"RSSI",               'type':DataTypes.Types.INTEGER,   'graphable': True,  'editable': False},
    'bat':          { 'name':"Battery %",          'type':DataTypes.Types.INTEGER,   'graphable': True,  'editable': False},
    'soc_t':        { 'name':"SOC Temp (°C)",      'type':DataTypes.Types.INTEGER,   'graphable': True,  'editable': False},
    'int_t':        { 'name':"Food Temp (°C)",     'type':DataTypes.Types.TEMP,      'graphable': True,  'editable': False},
    'amb_t':        { 'name':"Ambient Temp (°C)",  'type':DataTypes.Types.TEMP,      'graphable': True,  'editable': False},
    'tip1_t':       { 'name':"Tip1 Temp (°C)",     'type':DataTypes.Types.TEMP,      'graphable': True,  'editable': False},
    'tip2_t':       { 'name':"Tip2 Temp (°C)",     'type':DataTypes.Types.TEMP,      'graphable': True,  'editable': False},
    'tip3_t':       { 'name':"Tip3 Temp (°C)",     'type':DataTypes.Types.TEMP,      'graphable': True,  'editable': False},
    'tip4_t':       { 'name':"Surface Temp (°C)",  'type':DataTypes.Types.TEMP,      'graphable': True,  'editable': False},
    'ext1_t':       { 'name':"External Temp (°C)", 'type':DataTypes.Types.TEMP,      'graphable': True,  'editable': False},
    'hw_ver':       { 'name':"HW Ver",             'type':DataTypes.Types.INTEGER,   'graphable': False, 'editable': False},
    'probe_number': { 'name':"Probe #",            'type':DataTypes.Types.INTEGER,   'graphable': False, 'editable': False},
    'probe_color':  { 'name':"Probe Color",        'type':DataTypes.Types.INTEGER,   'graphable': False, 'editable': False},
    'probe_size':   { 'name':"Probe Size",         'type':DataTypes.Types.INTEGER,   'graphable': False, 'editable': False},
  }
  ddtw = DataDetailsTableWidget(details, data, selected)

  scw = [ StripChartWidget(dm, 0, data, selected, details), StripChartWidget(dm, 1, data, selected, details) ]

  lh = QHBoxLayout()
  lv1 = QVBoxLayout()
  lv2 = QVBoxLayout()

#   lv1.addWidget(dtw, 1)
#   lv1.addWidget(ddtw, 2)
  dtw.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Maximum)
  ddtw.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Preferred)
  lv1.addWidget(dtw)
  lv1.addWidget(ddtw)
  lv2.addWidget(scw[0], 1)
  lv2.addWidget(scw[1], 1)
  scw[0].hide()
  scw[1].hide()
  lh.addLayout(lv1)
  lh.addLayout(lv2)

  w.setLayout(lh)
  w.showMaximized()
  # w.show()

  adapters = simplepyble.Adapter.get_adapters()
  if len(adapters) == 0:
    cqlog.error("No adapters found")
    exit()
  adapter = adapters[0]
  adapter.set_callback_on_scan_found(scan_data_callback)
  adapter.set_callback_on_scan_updated(scan_data_callback)

  process_thread = threading.Thread(target=process_loop, name="ProbeBLE_ProcessLoop", args=[])
  process_thread.start()

  adapter.scan_start()
  scw[0]._timerUpdate.start(1000)
  scw[1]._timerUpdate.start(1000)
  app.exec()  # runs until window is closed

  stop = True
  while process_thread.is_alive():
    time.sleep(0.1)
  for addr in list(log_files.keys()):
    close_device_log(addr)
  sys.exit()
