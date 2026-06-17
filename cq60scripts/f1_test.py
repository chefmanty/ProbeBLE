#!/usr/bin/python3 -u
import sys
import os
import json
import time
from wsgiref import validate
import datetime
from typing import List
from typing import Dict
from typing import Tuple
from typing import Any
import serial
import glob
from smbus import SMBus
from . import cq60_fixture1 as f1
from .cqpy import cq60_prod_load_fw_images_via_uart
from .cqpy import cqgpio
from .cqpy import cqlog
from .cqpy import cqfit
from .cqpy import cq60_prod_commands as pd
from .cqpy import cq60_probe_comm_common as pc

# max_lock_acq_attempts = 40
# lock_acq_sleep = 0.25
# settings loaded from JSON file.

calib_voltages_measured = [0.09977,
  0.30091,
  0.50028,
  0.8002,
  0.89916,
  1.19965,
  1.40098,
  1.70036]

# Keys used in the calibration dictionary
temp_mode_keys = [
  'iRef_0.9V',
  'iRef_1.8V',
  'iMeat_0.9V',
  'iMeat_1.8V',
  'iAmb_0.9V',
  'iAmb_1.8V'
]

probe_pass_fail = [False,False,False,False,False,False,False,False]

# selects the probe and calibration voltage
# Parameters:
# - probe: (int) 0 - 7
# - voltage: (int) 0 - 7 : maps to : 0.09977, 0.30091, 0.50028, 0.8002, 0.89916, 1.19965, 1.40098, 1.70036
def collect_calib(slave_addr:int, serial_port:str, probe:int, voltage:int) -> List[int]:
  try:
    naverages = 20
    nskip = 10
    average = -nskip
    valid_data = False
    values = [0, 0, 0, 0, 0, 0]

    ser = serial.Serial(serial_port, baudrate=115200, inter_byte_timeout=f1.serial_timeout_interbyte, timeout=f1.serial_timeout)
    # throw away the first reading to let the ADC settle
    throw_away_cnt = 0
    cqlog.log("R_0v9  R_1v8  T_0v9  T_1v8  E_0v9  E_1v8")
    while not valid_data and average < naverages:
      sd = pd.get_probe_serv_data(ser, print_json=False)
      if average >= 0:
        # cqlog.log('{0:5d}  {1:5d}  {2:5d}  {3:5d}  {4:5d}'.format(sd['adcRef_0v9'], sd['adcRef_1v8'], sd['adcTip1_0v9'], sd['adcTip1_1v8'], sd['adcExt1_0v9']))
        values[0] = values[0] + sd['adcRef_0v9']
        values[1] = values[1] + sd['adcRef_1v8']
        values[2] = values[2] + sd['adcTip1_0v9']
        values[3] = values[3] + sd['adcTip1_1v8']
        values[4] = values[4] + sd['adcExt1_0v9']
        values[5] = values[5] + sd['adcExt1_0v9']/2  # fake because adcExt1_1v8 not measured and never used
      average = average+1
    ser.close()

    values[0] = int(values[0] / naverages + 0.5)
    values[1] = int(values[1] / naverages + 0.5)
    values[2] = int(values[2] / naverages + 0.5)
    values[3] = int(values[3] / naverages + 0.5)
    values[4] = int(values[4] / naverages + 0.5)
    values[5] = int(values[5] / naverages + 0.5)

    cqlog.log('{0:5d}  {1:5d}  {2:5d}  {3:5d}  {4:5d}  {5:5d}'.format(values[0], values[1], values[2], values[3], values[4], values[5]))
    return values
  except Exception as e:
    cqlog.log("Exception {0}".format(e))
    cqlog.log("Error collecting calibration values for probe {0} and voltage {1} on {2}".format(probe, voltage, serial_port))
    cqlog.log("ActionFailed:Probe::{0}::end".format(probe))
    cqlog.log("FailureMessage:Probe||{0}||Error collecting calibration data||end".format(probe))

  return []


# Gets the slope and intercept coefficients of the best fit line through the range of voltages for a given temperature mode.
# - Parameters:
# calib_dict: dictionary of calibration voltages mapped to readings.
# - Returns:
# a [6x2] dictionary of calibration coefficients
def calib_get_coefficients(calib_dict) -> Dict[str, List[int]]:
  coefficients_dict = {}
  #calib_scatter_y_1pt8v = f1.calib_voltages
  #calib_scatter_y_pt9v = [f1.calib_voltages[0], f1.calib_voltages[1], f1.calib_voltages[2], f1.calib_voltages[3]]
  calib_scatter_y_1pt8v = calib_voltages_measured
  calib_scatter_y_pt9v = [calib_voltages_measured[0], calib_voltages_measured[1], calib_voltages_measured[2], calib_voltages_measured[3]]

  # NOTE: this assumes that Python3.6+ is used.
  # Dictionary key order must be guaranteed for this approach to work as implemented.

  for i in range (0, len(temp_mode_keys)):
    calib_scatter_x = []
    calib_scatter_y = calib_scatter_y_1pt8v
    if "0.9" in temp_mode_keys[i] or i==len(temp_mode_keys)-1:
      calib_scatter_y = calib_scatter_y_pt9v
      for j in range(0, 4):
        calib_scatter_x.append(calib_dict[list(calib_dict.keys())[j]][i])
    else:
      for j in range(0, len(calib_dict.keys())):
        if i < len(calib_dict[list(calib_dict.keys())[j]]):
          calib_scatter_x.append(calib_dict[list(calib_dict.keys())[j]][i])
    if len(calib_scatter_x) == len(calib_scatter_y):
      slope, intercept = cqfit.best_fit(calib_scatter_x, calib_scatter_y)
      if slope == 0 or intercept == 0:
        cqlog.log("Error during calibration: divide by zero error. Invalid calibration")
        return {'error': 'Invalid Calibration'}
      # cqlog.debug('Slope: {0} Intercept: {1}'.format(slope, intercept))
      scaled_slope, scaled_intercept = scale_coefficients(slope, intercept, temp_mode_keys[i])
      is_slope_valid = validate_slope_coeff(scaled_slope)
      if not is_slope_valid and i<len(temp_mode_keys)-1:  # ignore error on ambient 1.8V range because never used
        cqlog.log("Error during calibration: The slope is out of range {0}".format(scaled_slope))
        return {'error': 'Invalid Calibration Slope'}
      is_offset_valid = validate_offset_coeff(scaled_intercept)
      if not is_offset_valid and i<len(temp_mode_keys)-1:  # ignore error on ambient 1.8V range because never used
        cqlog.log("Error during calibration: The offset is out of range {0}".format(scaled_intercept))
        return {'error': 'Invalid Calibration Offset'}
      # cqlog.debug('Scaled Slope: {0} Intercept: {1}'.format(scaled_slope, scaled_intercept))
      coefficients_dict[temp_mode_keys[i]] = [scaled_slope, scaled_intercept]
    else:
      cqlog.log("Error during calibration: scatter plot X and Y axes not the same size")
      return {'error': 'Generic Calibration Error'}

  return coefficients_dict

# Validate that the calculated slope is within an acceptable range
def validate_slope_coeff(slope:int) -> bool:
  global fixture_settings
  minSlope = 970000 # set some reasonable defaults
  maxSlope = 1070000 # set some reasonable defaults
  if fixture_settings["minSlope"]:
    minSlope = int(fixture_settings["minSlope"])
  if fixture_settings["maxSlope"]:
    maxSlope = int(fixture_settings["maxSlope"])

  if slope < minSlope or slope > maxSlope:
    return False

  return True

# Validated that the calculated offset is within accceptable range.
def validate_offset_coeff(offset:int) -> bool:
  global fixture_settings
  minOffset = -55000 # set some reasonable defaults
  maxOffset = 60000 # set some reasonable defaults
  #if fixture_settings["minOffset"]:
  #  minOffset = int(fixture_settings["minOffset"])
  #if fixture_settings["maxOffset"]:
  #  maxOffset = int(fixture_settings["maxOffset"])

  if offset < minOffset or offset > maxOffset:
    return False

  return True

# Scales the coefficients to the proper range
# - Parameters:
# slope: best fit line (y=mx+b) slope coefficient
# intercept: best fit line (y=mx+b) intercept coefficient
# temp_mode: the dictionary key corresponding to the temperature mode (iRef 0.9v, iRef 1.8v, iMeat 0.9v, iMeat 1.8v, iAmb 0.9v, iAmb 1.8v)
# - Returns:
# a tuple of scaled slope/intercept coefficients
def scale_coefficients(slope:int, intercept:int, temp_mode:str) -> Tuple[int, int]:
  scaled_slope = slope
  scaled_intercept = intercept
  if "0.9" in temp_mode:
    scaled_slope = int(round(slope / (0.9/65536) * 1000000, 0))
    scaled_intercept = int(round(intercept * 1000000, 0))
  else:
    # assume 1.8v mode
    scaled_slope = int(round(slope / (1.8/65536) * 1000000, 0))
    scaled_intercept = int(round(intercept * 1000000, 0))

  return scaled_slope, scaled_intercept

progressValue = [0, 0, 0, 0, 0, 0, 0, 0]
progressTotal = [34000, 34000, 34000, 34000, 34000, 34000, 34000, 34000]

def progress(fixture_id:str, probe:int, percent:int, message:str = " "):
  cqlog.log("")
  cqlog.test_progress("Panel {0}".format(fixture_id), probe, percent, message)

def progressDelta(fixture_id:str, probe:int, delta:int, message:str = " "):
  progressValue[probe] = progressValue[probe]+delta
  progress(fixture_id, probe, int(100*progressValue[probe]/progressTotal[probe]+0.5), message)

def progressInit(fixture_id:str, probe:int, total:int, message:str = " "):
  progressTotal[probe] = total
  progressValue[probe] = 0
  progressDelta(fixture_id, probe, 0, message)

def test_fail(fixture_id:str, probe:int, message:str = " "):
  cqlog.test_fail("Panel {0}".format(fixture_id), probe, message)

def test_pass(fixture_id:str, probe:int, message:str = " "):
  cqlog.test_pass("Panel {0}".format(fixture_id), probe, message)

def test_skip(fixture_id:str, probe:int, message:str = " "):
  cqlog.test_skip("Panel {0}".format(fixture_id), probe, message)

def test_complete(fixture_id:str, message:str = " "):
  cqlog.test_complete("Panel {0}".format(fixture_id), message)


if __name__ == "__main__":
  cqlog.create("~/cq60/logs/CQCalibLog_%s.txt"%datetime.datetime.utcnow().isoformat().replace(':', '_').replace('-', '_').split('.')[0])
  # cqlog.set_debug()

  prod_test_bin_file_path = '../binaries/cq60-prod-test.bin'
  bootloader_file_path = '../binaries/cq60-bootloader.bin'

  test_probes = "01234567"
  settings_path = 'fixture1_settings.json'
  if len(sys.argv) == 2:
    fixture_id = sys.argv[1][0]
    # assume being run from scripts folder if paths are not specified.  glob.glob() used cwd and is not relative to folder containing .py
    images = glob.glob('../binaries/cq60_v*.img')
    images.sort(reverse=True)
    release_img_path = images[0]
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
    print("f1_test.py fixture_id")
    print("f1_test.py fixture_id path/to/release_image.bin")
    print("f1_test.py fixture_id path/to/cq60-prod-test.bin path/to/cq60-bootloader.bin path/to/release_image.bin")
    print("f1_test.py fixture_id path/to/cq60-prod-test.bin path/to/cq60-bootloader.bin path/to/release_image.bin fixture1_settings.json")
    print("  fixture_id: A, B, C, D")
    sys.exit()

  if len(sys.argv[1]) > 1:
    test_probes = sys.argv[1][1:]
  else:
    test_probes = "01234567"
    # preforming full test so reset all LEDs
    f1.reset_leds(fixture_id)

  # Make sure that the paths provided are valid
  f1.verify_file_paths([prod_test_bin_file_path, bootloader_file_path, release_img_path, settings_path])
  fixture_settings = f1.load_settings(settings_path)

  quadProbe = (fixture_settings['hwVersion'] >= 20)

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

  cqlog.log("Iterating through probes & voltages on "+fixture_id)
  for probe in range(0, 8):
    if test_probes.find(str(probe)) == -1:
      progress(fixture_id, probe, 100, "Skipped")
      test_skip(fixture_id, probe, "Probe not in test list")
      continue

    for dummy in range(0, 1):    # dummy loop to allow break on error to skip
      start = datetime.datetime.utcnow()

      # turn on both LEDs to indicate which probe is being tested
      f1.set_led(fixture_id, "LED_PASS_"+str(probe+1), 1)
      f1.set_led(fixture_id, "LED_FAIL_"+str(probe+1), 1)

      cqgpio.set_enable(enable_gpio, True)
      calib_dict = {}
      selector_data = f1.io_expander_probe_mask[probe]
      # select the next probe
      try:
        i2cbus.write_byte_data(slave_addr_io_expander, 0x01, selector_data)
      except Exception as e:
        cqlog.log("Error: {0}".format(e))
        test_fail(fixture_id, probe, "I2C error communcating with I/O expander")
        break  # goto end of dummy loop

      if not quadProbe:
        progressInit(fixture_id, probe, 42000, "Loading Prod Test FW...")
      else:
        progressInit(fixture_id, probe, 33000, "Loading Prod Test FW...")

      cqlog.log("Panel {1} Testing probe {0}".format(probe, fixture_id))
      cqlog.log("Panel {1} - Loading production test firmware {0}".format(prod_test_bin_file_path, fixture_id))

      # Load prod test FW, but don't verify that it was loaded.
      is_test_loaded = f1.upload_prod_test_fw(serial_port, prod_test_bin_file_path, probe, enable_gpio)
      calibration_failed = False
      if not(is_test_loaded):
        test_fail(fixture_id, probe, "Failed loading prod test to probe")
        break  # goto end of dummy loop

      progressDelta(fixture_id, probe, 2000, "Loading Prod Test FW...Done")
      if not quadProbe:
        # cqlog.log("Loaded prod test successfully")
        for voltage in range(0, 8):
          progressDelta(fixture_id, probe, 1000, "Applying {0} ref...".format(f1.calib_voltage_mapping[voltage]))
          try:
            # Select the voltage that corresponds to the index using the multiplexer
            selector_data = f1.io_expander_probe_mask[probe] | f1.io_expander_voltage_mask[voltage]
            i2cbus.write_byte_data(slave_addr_io_expander, 0x01, selector_data)

            # Read back the reference current/voltage
            pcb_current = f1.read_current(i2cbus, slave_addr_adc)
            pcb_vref_mv = f1.read_vref(i2cbus, slave_addr_adc)
            vref_volts = pcb_vref_mv / 1000
            # TODO: need to figure out acceptable current range.
            cqlog.log('Probe current {0}mA'.format(pcb_current))
            cqlog.log('Probe vref {0}mV'.format(vref_volts))
            if pcb_current > 120.0:
              cqlog.log('WARNING: measured current {0} is higher than normal'.format(pcb_current))
            if vref_volts > 1.8:
              cqlog.log("WARNING: vref voltage {0} exceeds normal range.".format(vref_volts))

            calib_voltages_measured[voltage] = vref_volts

            expected_voltage = f1.calib_voltages[voltage]
            diff = abs(expected_voltage - vref_volts)
            # if the reference voltage is more than 50mv off from expected, raise an error.
            if diff > 0.05:
              calibration_failed = True
              cqlog.log("Panel {2} - The reference voltage {0} differs from the expected voltage {1}".format(vref_volts, expected_voltage, fixture_id))
              break  # goto end of voltage loop
          except Exception as e:
            cqlog.error(e)
            calibration_failed = True
            break  # goto end of of voltage loop

          calib_raw_values = collect_calib(slave_addr_io_expander, serial_port, probe, voltage)
          if len(calib_raw_values) == 0:
            cqlog.error("collecting calibration data; probe did not respond in time")
            calibration_failed = True
            break  # goto end of voltage loop
          # check for invalid values during calibration.
          for element in calib_raw_values:
            if element == 0:
              cqlog.error("Found invalid value during calibration.")
              cqlog.log("Fixture {0} Probe {1} Voltage {2}".format(fixture_id, probe, voltage))
              calibration_failed = True
              break   # exit element loop

          if calibration_failed:
            break  # goto end of voltage loop

          key = f1.calib_voltage_mapping[voltage]
          #cqlog.log("calib raw values {0}".format(calib_raw_values))
          calib_dict[key] = calib_raw_values

        # end of voltage loop

        if calibration_failed:
          # cqlog.debug("Calibration failed, moving on to next probe")
          test_fail(fixture_id, probe, "Calibration failed")
          break  # goto end of dummy loop

        # [6x2] dictionary of coefficient values
        progressDelta(fixture_id, probe, 1000, "Computing best fit...")
        try:
          coefficients = calib_get_coefficients(calib_dict)
          cqlog.log("coefficients:", coefficients)
          if 'error' in coefficients:
            test_fail(fixture_id, probe, coefficients['error'])
            break  # goto end of dummy loop
        except e as Exception:
          test_fail(fixture_id, probe, "Failed computing calibration constants")
          break  # goto end of dummy loop
      else:
        coefficients = {'iRef_0.9V': [1000000, 0], 'iRef_1.8V': [1000000, 0], 'iMeat_0.9V': [1000000, 0], 'iMeat_1.8V': [1000000, 0], 'iAmb_0.9V': [1000000, 0], 'iAmb_1.8V': [1000000, 0]}


      progressDelta(fixture_id, probe, 500, "Creating Config file...")
      probe_id = f1.get_temp_probe_id()
      # TODO: should this path be hardcoded or a param?
      config_path = '/home/pi/cq60/config_data/ProbeConfig_%s.json'%probe_id
      cqlog.log("Panel {0} writing config file to '{1}'".format(fixture_id, config_path))
      did_write_config = f1.write_config_file(coefficients, config_path, probe_id, probe, fixture_settings["hwVersion"])

      if not(did_write_config):
        test_fail(fixture_id, probe, "Failed writing calibration file to disk")
        break  # goto end of dummy loop

      progressDelta(fixture_id, probe, 500, "Saving Config to Probe...")
      is_config_loaded = f1.load_config(serial_port, config_path)
      if not(is_config_loaded):
        test_fail(fixture_id, probe, "Failed loading calibration data to probe")
        break

      progressDelta(fixture_id, probe, 1000, "Loading release FW...")
      # cqlog.log("loading release image and bootloader...")
      cqlog.log("Using release image at {0}".format(release_img_path))
      cq60_prod_load_fw_images_via_uart.load(serial_port, bootloader_file_path, release_img_path)
      progressDelta(fixture_id, probe, 13000, "Loading release FW...Complete")
      # cqlog.log("Bootloader & firmware upload complete")
      num_attempts = 0
      probe_pass_fail[probe] = True
      end = datetime.datetime.utcnow()
      time_diff = end - start
      cqlog.log("Calibration took {0} seconds".format(time_diff.total_seconds()))

      selector = f1.io_expander_probe_mask[probe]
      f1.toggle_enable_bg(enable_gpio)
      i2cbus.write_byte_data(slave_addr_io_expander, 0x01, selector)

      progressDelta(fixture_id, probe, 1000, "Verify FW...")
      is_verified = f1.verify_fw_loaded(serial_port, release_img_path)
      if not(is_verified):
        test_fail(fixture_id, probe, "Failed verifying firmware")
        probe_pass_fail[probe] = False
        break  # goto end of dummy loop

      progressDelta(fixture_id, probe, 3000, "Verify temperatures...")
      is_temp_valid = f1.verify_temp(serial_port, probe, i2cbus, slave_addr_io_expander, quadProbe)
      if not(is_temp_valid):
        test_fail(fixture_id, probe, "Failed verifying temperature")
        probe_pass_fail[probe] = False
        break

      progressDelta(fixture_id, probe, 3000, "Set Prod Flags...")
      did_set_flags = f1.set_prod_flags(serial_port, probe_pass_fail[probe], probe)
      time.sleep(0.2)
      if not(did_set_flags):
        test_fail(fixture_id, probe, "Failed Prod Flags")
        probe_pass_fail[probe] = False
        break  # goto end of dummy loop

      progressDelta(fixture_id, probe, 9000, "All tests passed!")

    # end dummy loop

    cqgpio.set_enable(enable_gpio, True)
    if probe_pass_fail[probe]:
      f1.set_led(fixture_id, "LED_FAIL_"+str(probe+1), 0)
      f1.set_led(fixture_id, "LED_PASS_"+str(probe+1), 1)
      test_pass(fixture_id, probe, "All tests passed!")
    else:
      f1.set_led(fixture_id, "LED_FAIL_"+str(probe+1), 1)
      f1.set_led(fixture_id, "LED_PASS_"+str(probe+1), 0)

  # end probe loop

  test_complete(fixture_id)
  i2cbus.close()
  cqlog.close()
  f1.set_led(fixture_id, "LED_TESTING", 0)
