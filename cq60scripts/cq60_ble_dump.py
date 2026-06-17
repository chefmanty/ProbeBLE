#!/usr/bin/python3
import sys
import os
from asyncio.tasks import sleep
from bleak import BleakScanner
import struct
import threading
import time, datetime
from typing import Dict
from typing import Any
from .cqpy import cqlog
from . import cq60_ble

def detection_callback(device, advertisement_data):
  global ble_data_lock
  if not "CQ60" in device.name:
    # cqlog.debug("skip device.name:", device.name)
    return

  if not advertisement_data.manufacturer_data:
    cqlog.debug("skip no manufacturer data")
    return

  for data_id in advertisement_data.manufacturer_data:
    if data_id != 0x05CD:
      cqlog.debug("skip data_id:", data_id)
      continue

    mfc_data = advertisement_data.manufacturer_data[data_id]
    mfc_data_len = len(mfc_data)
    unpacking_str = '<H' + str(mfc_data_len - 2) + 's'
    serv_id, data = struct.unpack(unpacking_str, mfc_data)

    # cqlog.debug("serv_id:", hex(serv_id))
    # cqlog.debug("len(data):", len(data))
    # cqlog.debug_pkt("data:", data)

    pkt = cq60_ble.decode(serv_id, data)

    cqlog.log_json(pkt, "0x{0:04X}".format(serv_id))

if __name__ == "__main__":
  cqlog.set_debug()

  scanner = BleakScanner(detection_callback = detection_callback)
  async def scan_for_ble_devices():
    await scanner.start()
    await asyncio.sleep(0.4)
    await scanner.stop()

  try:
    while True:
      loop = asyncio.get_event_loop()
      loop.run_until_complete(scan_for_ble_devices())
  except KeyboardInterrupt:
    sys.exit()
