#!/usr/bin/python3
import sys
import os
import os.path
import struct
import json
import time, datetime
import serial
from smbus import SMBus
import RPi.GPIO as GPIO
import threading
from . import cq60_fixture1 as f1
from .cqpy import cqgpio
from .cqpy import cqlog

if __name__ == "__main__":
  if len(sys.argv) != 2:
    cqlog.error("Need to specify panel identifier (A, B, C, D")
    sys.exit()
  else:
    fixture_id = sys.argv[1]
    slave_addr_adc = int(f1.slave_addr_adc_map[fixture_id] / 2)
    serial_port = f1.serial_port_map[fixture_id]
    slave_addr_io_expander = int(f1.io_expander_slave_addr_map[fixture_id]/2)
    if fixture_id not in ['A', 'B', 'C', 'D']:
      cqlog.error("Please use a valid fixture id (A - D)")
      sys.exit()

    enable_gpio = f1.enable_pin_map[fixture_id]

    i2cbus = SMBus(1)
    f1.configure_io_expander(i2cbus, slave_addr_io_expander)
    cqgpio.set_enable(enable_gpio, True)

    # only use first probe
    for probe in range(0, 1):

      cqgpio.set_enable(enable_gpio, True)
      selector_data = f1.io_expander_probe_mask[probe]
      f1.toggle_enable_bg(enable_gpio)
      # select the next probe
      try:
        i2cbus.write_byte_data(slave_addr_io_expander, 0x01, selector_data)
      except Exception as e:
        cqlog.error(e)
        continue

      for voltage in range(0, 8):
        cqlog.debug("Getting reference for voltage ", f1.calib_voltages[voltage])
        try:
          # Select the voltage that corresponds to the index using the multiplexer
          selector_data = f1.io_expander_probe_mask[probe] | f1.io_expander_voltage_mask[voltage]
          i2cbus.write_byte_data(slave_addr_io_expander, 0x01, selector_data)

          # Read back the reference voltage
          pcb_vref_mv = f1.read_vref(i2cbus, slave_addr_adc)
          vref_volts = pcb_vref_mv / 1000
          cqlog.test_progress("CalADC", voltage, voltage*12.5, vref_volts)
          # cqlog.log("VoltageProgress<<{0}<<{1}<<{2}<<end".format(probe, voltage, vref_volts))
        except Exception as e:
          cqlog.error(e)
          break
      cqgpio.set_enable(enable_gpio, True)

    cqlog.test_complete("CalADC")
    # cqlog.log("ActionComplete")
    i2cbus.close()










