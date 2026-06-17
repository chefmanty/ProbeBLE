import sys
import os
import time
from numpy import array
from smbus import SMBus
from typing import List
from typing import Dict
from typing import Any
from .cqpy import cqlog
import threading
from .cqpy import cqgpio
import serial
import json
import datetime
from .cqpy import cq60_probe_boot_from_uart as probeBoot
from .cqpy import cq60_prod_commands as prodCommands
from .cqpy import cq60_prod_device_config as deviceConfig

serial_timeout = 0.03
serial_timeout_boot = 0.2
serial_timeout_long = 2
serial_timeout_interbyte = 0.001

# map the index of the voltage to the key used to retrieve the calibration set in the dictionary
calib_voltage_mapping = {
  0: '0.1V',
  1: '0.3V',
  2: '0.5V',
  3: '0.8V',
  4: '0.9V',
  5: '1.2V',
  6: '1.4V',
  7: '1.7V'
}

# Defines the default calibration voltages used by the Fixture.
# These values can be attenuated by tweaking the potentiometers on the Raspberry Pi Interface board
calib_voltages = [0.09977,
  0.30091,
  0.50028,
  0.8002,
  0.89916,
  1.19965,
  1.40098,
  1.70036]

gpios = {
  "ENABLEn_1"   : 16,
  "ENABLEn_2"   : 17,
  "ENABLEn_3"   : 18,
  "ENABLEn_4"   : 19,
  "ID0"         : 20,
  "ID1"         : 21,
  "ID2"         : 22,
}

# Dictionary to map fixture channel to enable PIN
enable_pin_map = {
  'A': gpios["ENABLEn_1"],
  'B': gpios["ENABLEn_2"],
  'C': gpios["ENABLEn_3"],
  'D': gpios["ENABLEn_4"]
}

# Dictionary used to map the fixture channel to the corresponding serial device on the RPi
serial_port_map = {
  'A': '/dev/ttyAMA1',
  'B': '/dev/ttyAMA2',
  'C': '/dev/ttyAMA3',
  'D': '/dev/ttyAMA4'
}

# Dictionary used to map the fixture channel to the corresponding I/O expander address.
io_expander_slave_addr_map = {
  'A': 0x40,
  'B': 0x42,
  'C': 0x44,
  'D': 0x46
}

slave_addr_adc_map = {
  'A': 0x90,
  'B': 0x92,
  'C': 0x96,
  'D': 0x94
}

led_slave_addr_map = {
  'A': 0x46,
  'B': 0x4E,
  'C': 0x4A,
  'D': 0x4C
}

led_register_map = {
  'LED_PASS_1': 0x02,
  'LED_FAIL_1': 0x03,
  'LED_PASS_2': 0x04,
  'LED_FAIL_2': 0x05,
  'LED_PASS_3': 0x06,
  'LED_FAIL_3': 0x07,
  'LED_PASS_4': 0x08,
  'LED_FAIL_4': 0x09,
  'LED_PASS_5': 0x0A,
  'LED_FAIL_5': 0x0B,
  'LED_PASS_6': 0x0C,
  'LED_FAIL_6': 0x0D,
  'LED_PASS_7': 0x0E,
  'LED_FAIL_7': 0x0F,
  'LED_PASS_8': 0x10,
  'LED_FAIL_8': 0x11,
  'LED_TESTING': 0x12
}

# Bitmask used to select the probe on the I/O expander
io_expander_probe_mask = [
  0xC0,
  0xC1,
  0xC2,
  0xC3,
  0xC4,
  0xC5,
  0xC6,
  0xC7
]

temp_reading_probe_mask = [
  0x40,
  0x41,
  0x42,
  0x43,
  0x44,
  0x45,
  0x46,
  0x47
]

# Bitmask used to set the voltage on the I/O expander
io_expander_voltage_mask = [
  0xC0,
  0xC8,
  0xD0,
  0xD8,
  0xE0,
  0xE8,
  0xF0,
  0xF8
]

# Configures the ADC on U9 that reads the analog input voltages
# For this, we are using the ADS1113
# https://www.ti.com/lit/ds/symlink/ads1115.pdf?ts=1623843272420
# https://github.com/vincentrou/ads1115_lib/blob/master/ADS1115/__init__.py
def configure_adc(i2c:SMBus, slaveAddr:int, channel:int=0x4000):
  # configure by: disable comparator, non-latching, alert/rdy active low
  # traditional comparator, single-shot mode, programmable gain set to +/-6.144v
  # config = 0x0003 | 0x0000 | 0x0000 | 0x0000 | 0x0100 | 0x00A0 | 0x0000 | 0x8000
  config = 0x81A3 | channel
  config_bytes = [(config >> 8) & 0xFF, config & 0xFF]
  i2c.write_i2c_block_data(slaveAddr, 0x01, config_bytes)

def read_current(i2c:SMBus, slaveAddr:int) -> float:
  channel_reg = 0x4000
  configure_adc(i2c, slaveAddr, channel_reg)
  pga = 6144
  time.sleep(0.1)

  result = i2c.read_i2c_block_data(slaveAddr, 0x00, 2)
  val = (result[0] << 8) | (result[1])
  if val > 0x7FFF:
      return (val - 0xFFFF)*pga/32768.0
  else:
      return ( (result[0] << 8) | (result[1]) )*pga/32768.0

def read_vref(i2c:SMBus, slaveAddr:int) -> float:
  channel_reg = 0x5000
  configure_adc(i2c, slaveAddr, channel_reg)
  pga = 6144
  time.sleep(0.1)

  result = i2c.read_i2c_block_data(slaveAddr, 0x00, 2)
  val = (result[0] << 8) | (result[1])
  if val > 0x7FFF:
      return (val - 0xFFFF)*pga/32768.0
  else:
      return ( (result[0] << 8) | (result[1]) )*pga/32768.0

# configures P6 on U10 as an input, all other pins are output
def configure_io_expander(i2c:SMBus, slaveAddr:int):
  i2c.write_byte_data(slaveAddr, 0x03, 0x40)

# Checks if the probe is shorted out by reading Vbat on U10
# Parameters:
# - i2c: the I2C bus object
# - slaveAddr: the address of the slave on the bus
# Returns:
# - True if the probe is not shorted
# - False if the probe is shorted
'''
def check_probe_not_shorted(i2c:SMBus, slaveAddr:int) -> bool:
  raw_val = i2c.read_byte_data(slaveAddr, 0x00)
  # get the 6th bit
  # TODO: confirm that this bitwise operation is correct @Jon
  value = raw_val & 0x40
  if value != 1:
    return False
  else:
    return True
'''

# Toggle the enable pin to allow for the loading of the production test firmware
def toggle_enable_bg(enable_gpio:int) -> bool:
  time.sleep(0.5)
  cqgpio.set_enable(enable_gpio, True)
  time.sleep(0.5)
  # set enable to ON (it's active low)
  cqgpio.set_enable(enable_gpio, False)

def did_load_prod_test(serial_port:str):
  try:
    ser = serial.Serial(serial_port, baudrate=115200, inter_byte_timeout=serial_timeout_interbyte, timeout=serial_timeout)
    did_load_test = probeBoot.check_prod_test_app_load(ser)
    ser.close()
    return did_load_test
  except Exception as e:
    cqlog.log("Exception: {0}".format(e))
    cqlog.log("Error checking for production test")

  return False

# Loads the production test firmware using probe_boot_from_uart
def upload_prod_test_fw(serial_port:str, path:str, probe:int, enable_gpio:int, perform_verify:bool=True) -> bool:
  max_tries = 5
  num_attempts = 0
  did_load = False
  while num_attempts < max_tries:
    if not did_load:
      # Toggle the GPIO in the background to reset the chip
      loader_thread = threading.Thread(target=toggle_enable_bg, name="CQ60-ENBL-TGL", args=[enable_gpio])
      loader_thread.start()
      try:
        with open(path, mode='rb') as file:  # b is important -> binary
          fileContent = file.read()
          ser = serial.Serial(serial_port, baudrate=115200, inter_byte_timeout=serial_timeout_interbyte, timeout=serial_timeout_boot)
           # Load the production test FW
          did_load = probeBoot.load_probe_fw(ser, fileContent, 9)
          ser.close()
      except Exception as e:
        cqlog.log("Exception: {0}".format(e))
        cqlog.log("Exception occurred loading production test")

    if not did_load:
      num_attempts += 1
      cqlog.log("WARNING: Probe {0} - Loading PROD test failed retrying.. {1}".format(probe, num_attempts))
      continue

    # Break out if verify is set to false
    if not perform_verify:
      return True
    # Give the probe a chance to initialize
    time.sleep(0.5)
    # Confirm that the FW was loaded
    verify_test_loaded = did_load_prod_test(serial_port)
    if verify_test_loaded:
      # cqlog.log("Did verify PROD test on Probe {0}".format(probe))
      return True
    else:
      # did_load = False
      num_attempts += 1

  cqlog.error("Probe {0} - Failed to verify prod test.. {1}".format(probe, num_attempts))

  return False

def reset_leds(panel_id:str):
  slave_addr = int(led_slave_addr_map[panel_id] / 2)
  reset_leds_i2c(SMBus(1), slave_addr)

def reset_leds_i2c(i2c:SMBus, slave_addr:int):
  set_led_i2c_byte(i2c, slave_addr, 0x00, 0x00)
  set_led_i2c_byte(i2c, slave_addr, 0x01, 0x3f)
  for led_id in led_register_map:
    set_led_i2c_byte(i2c, slave_addr, led_register_map[led_id], 0x00)

def set_led(panel_id:str, led_id:str, state:int):
  slave_addr = int(led_slave_addr_map[panel_id] / 2)
  led_addr = led_register_map[led_id]
  set_led_i2c(SMBus(1), slave_addr, led_addr, state)

def set_led_i2c_byte(i2c:SMBus, slave_addr:int, addr:int, value:int):
  max_retry = 100
  success = False
  for retry in range(0, max_retry):
    try:
      i2c.write_byte_data(slave_addr, addr, value)
      success = True
      break
    except Exception as e:
      continue
  # if retry > 0:
  #   cqlog.debug("Retries:", retry)
  if not(success):
    cqlog.error("Unable to set LED register.  Make sure board is properly connected.")

def set_led_i2c(i2c:SMBus, slave_addr:int, led_addr:int, state:int):
  val = 0x00
  if state == 1:
    val = 0x7F
  # cqlog.debug("writing {0}, {1}, {2}".format(hex(slave_addr), hex(led_addr), state))

  set_led_i2c_byte(i2c, slave_addr, 0x00, 0x00)
  set_led_i2c_byte(i2c, slave_addr, 0x01, 0x3f)
  set_led_i2c_byte(i2c, slave_addr, led_addr, val)

def load_config(serial_port:str, json_path:str) -> bool:
  config_verified = False
  max_tries = 3
  num_attempts = 0
  while num_attempts < max_tries and config_verified == False:
    try:
      ser = serial.Serial(serial_port, baudrate=115200, inter_byte_timeout=serial_timeout_interbyte, timeout=serial_timeout)
      with open(json_path) as json_file:
        config_data = json.load(json_file)
        amb_offset_config = config_data['calibration']['amb'][1]
        did_load_config = deviceConfig.load_config_data_onto_probe(ser, config_data)

        if not did_load_config:
          num_attempts += 1
          cqlog.debug("Failed to upload configuration to Probe Flash.. retrying {0}".format(num_attempts))
          ser.close()
          time.sleep(0.2)
          continue

        time.sleep(0.2)
        loaded_config = deviceConfig.get_calibration_from_probe(ser)
        if len(loaded_config) == 14:
          # Spot check that the ambient offset calibration value is properly set.
          amb_offset_actual = loaded_config[7]
          if amb_offset_config != amb_offset_actual:
            config_verified = False
            cqlog.log("Failed verify config. Amb value {0}, expected {1}".format(amb_offset_actual, amb_offset_config))
          else:
            config_verified = True
        else:
          config_verified = False
          cqlog.log("Error loading config file. Loaded config not same length as expected")
      ser.close()
    except Exception as e:
      cqlog.log("Exception {0}".format(e))
      cqlog.log("Error loading config file {0} on {1}".format(json_path, serial_port))
      config_verified = False

    num_attempts += 1

  return config_verified

def verify_temp(serial_port:str, probe:str, i2cbus:SMBus, slave_addr_io_expander:int, quad:bool=False) -> bool:
  num_attempts = 0
  max_tries = 4
  # set P7 on U10 to '0' so that V_EN signal is low
  i2cbus.write_byte_data(slave_addr_io_expander, 0x01, temp_reading_probe_mask[probe])
  while num_attempts < max_tries:
    try:
      ser = serial.Serial(serial_port, baudrate=115200, inter_byte_timeout=serial_timeout_interbyte, timeout=serial_timeout_boot)
      cqlog.log("Rebooting...")
      did_reboot = prodCommands.reboot(ser)["success"]
      if did_reboot == False:
        cqlog.log("Probe {0} - Failed to reboot".format(probe))
        num_attempts += 1
        time.sleep(0.5)
        continue
      temp_data = prodCommands.get_probe_serv_data(ser, True)
      if temp_data['success']:
        soc_temp = temp_data['soc']
        tip1_temp = temp_data['tempTip1']
        ext1_temp = temp_data['tempExt1']
        delta_tip1 = round(abs(soc_temp - tip1_temp), 1)
        delta_ext1 = round(abs(0 - ext1_temp), 1)
        if not quad:
          cqlog.log("Probe {0} - Tip1: {1}, Ext1: {2}, SOC: {3}, delta Tip1: {4}, delta Ext1: {5}".format(probe, tip1_temp, ext1_temp, soc_temp, delta_tip1, delta_ext1))
          return (delta_tip1 <= 4.0 and delta_ext1 <= 8.0)
        else:
          tip2_temp = temp_data['tempTip2']
          delta_tip2 = round(abs(soc_temp - tip2_temp), 1)
          tip3_temp = temp_data['tempTip3']
          delta_tip3 = round(abs(soc_temp - tip3_temp), 1)
          tip4_temp = temp_data['tempTip4']
          delta_tip4 = round(abs(soc_temp - tip4_temp), 1)
          cqlog.log("Probe {0} - Tip1: {1}, Tip2: {2}, Tip3: {3}, Tip4: {4}, Ext1: {5}, SOC: {6}, delta Tip1: {7}, Tip2: {8}, Tip3: {9}, Tip4: {10}, Ext1: {11}".format(probe, tip1_temp, tip2_temp, tip3_temp, tip4_temp, ext1_temp, soc_temp, delta_tip1, delta_tip2, delta_tip3, delta_tip4, delta_ext1))
          return (delta_tip1 <= 4.0 and delta_tip2 <= 4.0 and delta_tip3 <= 4.0 and delta_tip4 <= 4.0 and delta_ext1 <= 8.0)
    except Exception as e:
      cqlog.log("Exception: {0}".format(e))
      cqlog.log("Probe {0} - Error verifying temperature".format(probe))
      num_attempts += 1
  return False

def set_prod_flags(serial_port:str, val:bool, probe:str, reboot:bool = True) -> bool:
  #python3 ./probe_fw/scripts/prod_commands.py /dev/ttyAMA2 set_prod_flags 1 True
  res = True
  num_attempts = 0
  max_tries = 4
  did_set_flags = False
  while num_attempts < max_tries and did_set_flags == False:
    try:
      ser = serial.Serial(serial_port, baudrate=115200, inter_byte_timeout=serial_timeout_interbyte, timeout=serial_timeout_boot*5)
      if reboot:
        cqlog.log("Rebooting...")
        did_reboot = prodCommands.reboot(ser)["success"]
        if did_reboot == False:
          cqlog.log("Probe {0} - Failed to reboot".format(probe))
          num_attempts += 1
          time.sleep(0.5)
          continue

      # cqlog.log("Clearing production flag..")
      if not prodCommands.clear_prod_test_flags_on_probe(ser, -1)["success"]:
        cqlog.error("clearing production flag -1")
      time.sleep(0.1)
      # Confirm flags were set
      time.sleep(0.1)
      resp = prodCommands.get_prod_test_flags_on_probe(ser)
      time.sleep(0.1)
      if resp["success"]==False or resp['production_tests_failed'] != 0 or resp['production_tests_passed'] != 0:
        cqlog.log('Probe {0} - Failed clearing flags'.format(probe))
        cqlog.log_json(resp,"get_prod_test_flags_on_probe")
      else:
        # cqlog.log('Setting production flag to {0}'.format(val))
        set_flags_response = prodCommands.set_prod_test_flags_on_probe(ser, 1, val)
        time.sleep(0.1)
        if set_flags_response["success"]:
          resp2 = prodCommands.get_prod_test_flags_on_probe(ser)
          if resp2["success"] == False or resp2['production_tests_passed'] != 2:
            cqlog.log("Probe {0} - Failed to set production flags".format(probe))
          else:
            did_set_flags = True
        else:
          cqlog.log('Probe {0} - Failed setting Prod flags'.format(probe))
      ser.close()
      num_attempts+=1

      res = did_set_flags
    except Exception as e:
      cqlog.log("Exception: {0}".format(e))
      cqlog.log("Probe {0} - Error setting production flags".format(probe))
      res = False
      num_attempts += 1

  return res

def load_settings(filepath:str) -> Dict[str, Any]:
  try:
    with open(filepath) as json_file:
      settings = json.load(json_file)
      json_object = json.dumps(settings, indent=4)
      # cqlog.debug("Using settings: ")
      # cqlog.debug(str(json_object))
      return settings
  except Exception as e:
    cqlog.log("Exception: {0}".format(e))
    cqlog.log("Error opening JSON settings file {0}".format(filepath))
    return {}

# Writes the config json file
# - Paramters:
# - coeffs_dict: [6x2] dictionary of scaled coefficient values.
# - file_path: the fully qualified path of the config file
# - probeId: unique numeric identifier for the probe
def write_config_file(coeffs_dict:Dict[str, List[int]], file_path:str, probeId:str, probeNum:int, hardware_version:int) -> bool:
  try:
    config_file = open(file_path, 'w')
    probe_serial = "CQ60%s"%probeId
    # "ble_mac": "00:00:00:00:00:00",
    ###### This is temporary ######################
    #mac_addr = "C0:45:36:45:f2:00"
    # generate a new mac address
    #tmp_addr, new_probe_id = macMgr.get_unique_mac()
    #probe_serial = "CQ60SN%d"%(new_probe_id)
    #if len(tmp_addr) == 17:
    #  mac_addr = tmp_addr
    # update the mac address database
    #  macMgr.create_probe(new_probe_id, mac_addr)

    ################################################

    # for samko: don't write fields: 'color, number, size, serial, ble_mac'

    meat_config = "%d,%d,%d,%d"%(coeffs_dict['iMeat_0.9V'][0], coeffs_dict['iMeat_0.9V'][1], coeffs_dict['iMeat_1.8V'][0], coeffs_dict['iMeat_1.8V'][1])
    amb_config = "%d,%d,%d,%d"%(coeffs_dict['iAmb_0.9V'][0], coeffs_dict['iAmb_0.9V'][1], coeffs_dict['iAmb_1.8V'][0], coeffs_dict['iAmb_1.8V'][1])
    ref_config = "%d,%d,%d,%d"%(coeffs_dict['iRef_0.9V'][0], coeffs_dict['iRef_0.9V'][1], coeffs_dict['iRef_1.8V'][0], coeffs_dict['iRef_1.8V'][1])
    file_contents = """
    {
      "hw_version": %i,
      "number": 1,
      "color": 1,
      "size": "short",
      "name": "%s",
      "calibration": {
          "general":[3380000,10000000],
          "meat": [%s],
          "amb":  [%s],
          "ref":  [%s]
      }
    }
    """%(hardware_version, probe_serial, meat_config, amb_config, ref_config)
    cqlog.log(file_contents)
    config_file.write(file_contents)
    config_file.close()
  except Exception as e:
    cqlog.log("Exception: {0}".format(e))
    cqlog.log("Error writing config file for probe {0}".format(probeId))
    return False

  return True

def verify_fw_loaded(serial_port:str, release_img_path:str) -> bool:
  is_verified = False
  fw_version = None
  # cqlog.log("Checking firmware version...")
  try:
    ser = serial.Serial(serial_port, baudrate=115200, inter_byte_timeout=serial_timeout_interbyte, timeout=serial_timeout)
    prodCommands.reboot(ser)
    fw_version = prodCommands.check_probe_presence_and_info(ser)
    if fw_version["success"]:
      ser.close()
      # cqlog.log("Detected firmware version '{0}' on probe {1}".format(fw_version, probe))
      expected_ver = release_img_path.split('/')[-1]
      expected_ver = expected_ver[len('cq60_'):]
      expected_ver = expected_ver[:-len('.img')]
      if len(expected_ver) > 16:
        expected_ver = expected_ver[:16]
      if fw_version['fw_ver'] == expected_ver:
        is_verified = True
      else:
        cqlog.log("Detected FW '{0}' is not equal to expected FW '{1}'".format(fw_version, expected_ver))
  except Exception as e:
    cqlog.log("Exception: {0}".format(e))

  return is_verified

def verify_file_paths(paths:List[str]):
  for path in paths:
    # cqlog.log("Checking path: "+path)
    if not os.path.exists(path):
      cqlog.log("File does not exist: "+path)
      sys.exit()

# Generates a unique temporary probe Id
# - Returns:
# a string with a new probe Id
def get_temp_probe_id() -> str:
  d = datetime.datetime.now().utcnow()
  full_id = "{0:02d}{1:02d}{2:02d}{3:02d}{4:02d}{5:02d}".format(d.year%100,d.month, d.day, d.hour, d.minute, d.second)
  return full_id
