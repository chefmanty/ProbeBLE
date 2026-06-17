#!/usr/bin/python3
import sys
import os
import json
import time
from wsgiref import validate
import time, datetime
import serial
import glob
from smbus import SMBus
from . import cq60_fixture1 as f1
from .cqpy import cq60_prod_load_fw_images_via_uart
from .cqpy import cq60_prod_device_config as config
from .cqpy import cqgpio
from .cqpy import cqlog

from .cqpy import cq60_prod_commands as pd
from .cqpy import cq60_probe_comm_common as pc

default_coefficients = {'iRef_0.9V' : [1000000, 0], 'iRef_1.8V' : [1000000, 0], 'iMeat_0.9V' : [1000000, 0], 'iMeat_1.8V' : [1000000, 0], 'iAmb_0.9V' : [1000000, 0], 'iAmb_1.8V' : [1000000, 0]}
probe_pass_fail = [False,False,False,False,False,False,False,False]
dt = datetime.datetime.utcnow()
cqlog.create("~/probe2_test_%s.log"%dt.isoformat().replace(':', '_').replace('-', '_').split('.')[0])
# cqlog.set_debug()

# Specify default file locations, but expect that caller will provide the full paths
prod_test_bin_file_path = '../binaries/cq60-prod-test.bin'
bootloader_file_path = '../binaries/cq60-bootloader.bin'
images = glob.glob('../binaries/cq60_v*.img')
images.sort(reverse=True)
release_img_path = images[0]
test_probes = "01234567"
settings_path = 'fixture1_settings.json'

if len(sys.argv) == 2:
  fixture_id = sys.argv[1][0]
elif len(sys.argv) == 3:
  fixture_id = sys.argv[1][0]
  release_img_path = sys.argv[2]
elif len(sys.argv) == 5:
  fixture_id = sys.argv[1][0]
  prod_test_bin_file_path = sys.argv[2]
  bootloader_file_path = sys.argv[3]
  release_img_path = sys.argv[4]
elif len(sys.argv) == 6:
  fixture_id = sys.argv[1][0]
  prod_test_bin_file_path = sys.argv[2]
  bootloader_file_path = sys.argv[3]
  release_img_path = sys.argv[4]
  settings_path = sys.argv[5]
else:
  print("Usage:")
  print("f1_probe2_test.py fixture_id")
  print("f1_probe2_test.py fixture_id path/to/release_image.bin")
  print("f1_probe2_test.py fixture_id path/to/cq60-prod-test.bin path/to/cq60-bootloader.bin path/to/release_image.bin")
  print("f1_probe2_test.py fixture_id path/to/cq60-prod-test.bin path/to/cq60-bootloader.bin path/to/release_image.bin path/to/fixture1_settings.json")
  print("  fixture_id: A, B, C, D")
  sys.exit()

if len(sys.argv[1]) > 1:
  test_probes = sys.argv[1][1:]
else:
  # preforming full test so reset all LEDs
  f1.reset_leds(fixture_id)

# Make sure that the paths provided are valid
f1.verify_file_paths([prod_test_bin_file_path, bootloader_file_path, release_img_path, settings_path])
fixture_settings = f1.load_settings(settings_path)

f1.set_led(fixture_id, "LED_TESTING", 1)

slave_addr_adc = int(f1.slave_addr_adc_map[fixture_id] / 2)
serial_port = f1.serial_port_map[fixture_id]
slave_addr_io_expander = int(f1.io_expander_slave_addr_map[fixture_id] / 2)
enable_gpio = f1.enable_pin_map[fixture_id]

# cqlog.debug("configuring I2C bus:", hex(slave_addr_io_expander))
# cqlog.debug("Slave ADC:", hex(slave_addr_adc))

i2cbus = SMBus(1)
f1.configure_io_expander(i2cbus, slave_addr_io_expander)
cqgpio.set_enable(enable_gpio, True)

for probe in range(0, 8):
  if test_probes.find(str(probe)) == -1:
    cqlog.log("ActionSkipped:Probe::{0}::end".format(probe))
    continue
  start = datetime.datetime.utcnow()

  # turn on both LEDs to indicate which probe is being tested
  f1.set_led(fixture_id, "LED_PASS_"+str(probe+1), 1)
  f1.set_led(fixture_id, "LED_FAIL_"+str(probe+1), 1)

  cqgpio.set_enable(enable_gpio, True)
  selector_data = f1.io_expander_probe_mask[probe]
  # select the next probe
  try:
    i2cbus.write_byte_data(slave_addr_io_expander, 0x01, selector_data)
  except Exception as e:
    cqlog.log("Error: {0}".format(e))
    cqlog.log("I2C error communcating with I/O expander")
    f1.set_led(fixture_id, "LED_PASS_"+str(probe+1), 0)
    continue

  probe_id = f1.get_temp_probe_id()
  # TODO: should this path be hardcoded or a param?
  config_path = '/home/pi/cq60/config_data/ProbeConfig_%s.json'%probe_id
  cqlog.log("Panel {0} writing config file to '{1}'".format(fixture_id, config_path))
  did_write_config = f1.write_config_file(default_coefficients, config_path, probe_id[4:], probe, fixture_settings["hwVersion"])

  cqgpio.set_enable(enable_gpio, True)
  time.sleep(0.5)

  for dummy in range(0, 1):    # dummy loop to allow break on error to skip
    # Upload the PROD test firmware and verify that it was loaded.
    if not f1.upload_prod_test_fw(serial_port, prod_test_bin_file_path, probe, enable_gpio):
      cqlog.log("Panel {0} - Failed to load production test firmware onto probe.".format(fixture_id))
      cqlog.log("Panel {1} - ActionFailed:Probe::{0}::end".format(probe, fixture_id))
      cqlog.log("FailureMessage:Probe||{0}||Failed loading prod test to probe||end".format(probe))
      time.sleep(0.5)
      break

    pcb_current = f1.read_current(i2cbus, slave_addr_adc)
    cqlog.log('Probe current {0}mA'.format(pcb_current))

    if not f1.load_config(serial_port, config_path):
      cqlog.log("Panel {1} - ActionFailed:Probe::{0}::end".format(probe, fixture_id))
      cqlog.log("FailureMessage:Probe||{0}||Failed loading calibration data to probe||end".format(probe))
      break

    i2cbus.write_byte_data(slave_addr_io_expander, 0x01, f1.temp_reading_probe_mask[probe])
    ser = serial.Serial(serial_port, baudrate=115200, inter_byte_timeout=f1.serial_timeout_interbyte, timeout=f1.serial_timeout)
    cqlog.log(" Tip1   Tip2   Tip3   Tip4   Ext1  T_0v9  T_1v8 T2_0v9 T2_1v8 T3_0v9 T3_1v8 T4_0v9 T4_1v8  E_0v9  R_0v9  R_1v8 R2_0v9 R2_1v8")
    #           XXX.X  XXX.X  XXX.X  XXX.X  XXX.X XXX.X  XXX.X XXXXX  XXXXX  XXXXX  XXXXX  XXXXX  XXXXX   XXXXX  XXXXX  XXXXX XXXXX  XXXXX
    f="{0:5.1f}  {1:5.1f}  {2:5.1f}  {3:5.1f}  {4:5.1f}  {5:5d}  {6:5d}  {7:5d}  {8:5d}  {9:5d}  {10:5d}  {11:5d}  {12:5d}  {13:5d}  {14:5d}  {15:5d}  {16:5d}  {17:5d}"
    for x in range(0, 5):
      sd = pd.get_probe_serv_data(ser, print_json=False)
      cqlog.log(f.format(sd['tempTip1'],sd['tempTip2'],sd['tempTip3'], sd['tempExt1'], sd['adcTip1_0v9'], sd['adcTip1_1v8'], sd['adcTip2_0v9'], sd['adcTip2_1v8'], sd['adcTip3_0v9'], sd['adcTip3_1v8'], sd['adcTip4_0v9'], sd['adcTip4_1v8'], sd['adcExt1_0v9'], sd['adcRef_0v9'], sd['adcRef_1v8'], sd['adcRef2_0v9'], sd['adcRef2_1v8']))
    ser.close()

    ser = serial.Serial(serial_port, baudrate=115200, inter_byte_timeout=f1.serial_timeout_interbyte, timeout=f1.serial_timeout)

    if not pd.set_serial_number_on_probe(ser, "PR1P-XX0{0:02d}{1:02d}{2:02d}-{3:02d}{4:02d}{5:02d}".format(dt.year%100, dt.month, dt.day, dt.hour, dt.minute, probe))["success"]:
      cqlog.log("FailureMessage:Probe||{0}||Failed setting probe serial||end".format(probe))
      cqlog.log("Panel {1} - ActionFailed:Probe::{0}::end".format(probe, fixture_id))
      break

    if not pd.set_bt_mac_on_probe(ser, "FF:{0:02d}:{1:02d}:{2:02d}:{3:02d}:{4:02d}".format(dt.month, dt.day, dt.hour, dt.minute, probe))["success"]:
      cqlog.log("FailureMessage:Probe||{0}||Failed setting mac address||end".format(probe))
      cqlog.log("Panel {1} - ActionFailed:Probe::{0}::end".format(probe, fixture_id))
      break

    if not pd.set_ble_config_on_probe(ser, 19)["success"]:
      cqlog.log("FailureMessage:Probe||{0}||Failed setting ble config||end".format(probe))
      cqlog.log("Panel {1} - ActionFailed:Probe::{0}::end".format(probe, fixture_id))
      break

    ser.close()

    status = cq60_prod_load_fw_images_via_uart.load(serial_port, bootloader_file_path, release_img_path)
    if not (status["btl_flashed"] and status["app1_flashed"]):
      cqlog.log("Panel {1} - ActionFailed:Probe::{0}::end".format(probe, fixture_id))
      cqlog.log("FailureMessage:Probe||{0}||Failed loading release firmware||end".format(probe))
      break

    selector = f1.io_expander_probe_mask[probe]
    f1.toggle_enable_bg(enable_gpio)
    i2cbus.write_byte_data(slave_addr_io_expander, 0x01, selector)

    if not f1.verify_fw_loaded(serial_port, release_img_path):
      cqlog.log("FailureMessage:Probe||{0}||Failed verifying firmware||end".format(probe))
      cqlog.log("Panel {1} - ActionFailed:Probe::{0}::end".format(probe, fixture_id))
      break

    if not (f1.set_prod_flags(serial_port, True, probe)):
      cqlog.log("FailureMessage:Probe||{0}||Failed setting prod flags||end".format(probe))
      cqlog.log("Panel {1} - ActionFailed:Probe::{0}::end".format(probe, fixture_id))
      break

    ser.close()

    # done with tests
    probe_pass_fail[probe] = True

  if probe_pass_fail[probe]:
    f1.set_led(fixture_id, "LED_FAIL_"+str(probe+1), 0)
  else:
    f1.set_led(fixture_id, "LED_PASS_"+str(probe+1), 0)

cqlog.log("PanelComplete")

cqlog.log("Results:")
for probe in range(0, 8):
  if test_probes.find(str(probe)) == -1:
    cqlog.log("  {0}{1}: Skip".format(fixture_id, probe+1))
  elif probe_pass_fail[probe]:
    cqlog.log("  {0}{1}: Pass".format(fixture_id, probe+1))
  else:
    cqlog.log("  {0}{1}: Fail".format(fixture_id, probe+1))

i2cbus.close()
cqlog.close()
f1.set_led(fixture_id, "LED_TESTING", 0)
