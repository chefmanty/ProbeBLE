import struct
import sys
import time
from . import cq60_probe_comm_common as pr
from . import cq60_prod_commands as pd
import serial
import json
import binascii
from typing import Tuple
from typing import Dict
from typing import Any
from . import cqlog

def set_ble_addr_on_probe(ser:serial.Serial, ble_addr:bytearray, nretries:int = 0) -> bool:
    result = False

    if len(ble_addr) != 6:
        cqlog.error('Invalid ble addr length')
        return result

    for retry in range(0, nretries+1):
        pkt = pr.send_pkt_to_probe(
            pr.PROBE_ADDR, pr.SET_DEV_BLE_ADDR_PKT, ble_addr, ser)
        ack_pkt = pr.wait_for_pkt_ack(pkt, ser)
        if len(ack_pkt):
            verify_pkt = pr.form_pkt(pr.PROBE_ADDR, pr.SET_DEV_BLE_ADDR_PKT, bytes())
            if ack_pkt == verify_pkt:
                result = True
                break
        # time.sleep(0.1)

    return result


def read_ble_addr_on_probe(ser:serial.Serial, nretries:int = 0) -> bytearray:
    for retry in range(0, nretries+1):
        pkt = pr.send_pkt_to_probe(
            pr.PROBE_ADDR, pr.READ_BLE_ADDR_PKT, bytes(), ser)
        ack_pkt = pr.wait_for_pkt_ack(pkt, ser)
        if len(ack_pkt):
            data = pr.extract_data_payload_from_pkt(ack_pkt)
            # cqlog.debug("Probe ble addr:", data.hex())
            return data
        # time.sleep(0.1)
    return None


def set_serial_on_probe(ser:serial.Serial, serial_num:str, nretries:int = 0) -> bool:
    result = False

    if len(serial_num) > pr.SERIAL_NUM_LEN_MAX:
        cqlog.log('Invalid serial length', len(serial_num))
        return result

    for retry in range(0, nretries+1):
        pkt = pr.send_pkt_to_probe(
            pr.PROBE_ADDR, pr.SET_DEV_SERIAL_PKT, bytes(serial_num, 'utf-8'), ser)
        ack_pkt = pr.wait_for_pkt_ack(pkt, ser)
        if len(ack_pkt):
            verify_pkt = pr.form_pkt(pr.PROBE_ADDR, pr.SET_DEV_SERIAL_PKT, bytes())
            if ack_pkt == verify_pkt:
                result = True
                break

    # time.sleep(0.1)
    return result

def set_name_on_probe(ser:serial.Serial, name:str, nretries:int = 0) -> bool:
    return pd.set_probe_name(ser, name, False, nretries=nretries)["success"]


def get_serial_on_probe(ser:serial.Serial, nretries:int = 0) -> str:
    ret = pd.get_serial_on_probe(ser, False, nretries=nretries)
    if ret["success"]:
        return ret["probe_sn"]
    else:
        return ""


def get_custom_name_probe(ser:serial.Serial, nretries:int = 0) -> str:
    for retry in range(0, nretries+1):
        pkt = pr.send_pkt_to_probe(
            pr.PROBE_ADDR, pr.READ_NAME_PKT, bytes(), ser)
        ack_pkt = pr.wait_for_pkt_ack(pkt, ser)
        if len(ack_pkt):
            data = pr.extract_data_payload_from_pkt(ack_pkt)
            name = data.replace(b'\x00', b'').decode("utf-8")
            # cqlog.debug("Probe custom name:", name)
            return data

    # time.sleep(0.1)
    return ""


def set_hw_info_on_probe(ser:serial.Serial, hw_info:Dict[str, int], nretries:int = 0) -> bool:
    result = False
    pkt_data = bytes([hw_info["hw_ver"], hw_info["color"],
                      hw_info["number"], hw_info["size"]])
    for retry in range(0, nretries+1):
        pkt = pr.send_pkt_to_probe(pr.PROBE_ADDR, pr.SET_DEV_HW_INFO_PKT, pkt_data, ser)
        ack_pkt = pr.wait_for_pkt_ack(pkt, ser)
        if len(ack_pkt):
            verify_pkt = pr.form_pkt(pr.PROBE_ADDR, pr.SET_DEV_HW_INFO_PKT, bytes())
            if ack_pkt == verify_pkt:
                result = True
                break

    # time.sleep(0.1)
    return result


def set_calibration_on_probe(ser:serial.Serial, calib_data:bytearray, nretries:int = 0) -> bool:
    result = False
    for retry in range(0, nretries+1):
        pkt = pr.send_pkt_to_probe(
            pr.PROBE_ADDR, pr.SET_DEV_CALIB_INFO_PKT, calib_data, ser)
        ack_pkt = pr.wait_for_pkt_ack(pkt, ser)
        if len(ack_pkt):
            verify_pkt = pr.form_pkt(pr.PROBE_ADDR, pr.SET_DEV_CALIB_INFO_PKT, bytes())
            if ack_pkt == verify_pkt:
                result = True
                break

    # time.sleep(0.1)
    return result


def get_calibration_from_probe(ser:serial.Serial, nretries:int = 0) -> Tuple:
    for retry in range(0, nretries+1):
        pkt = pr.send_pkt_to_probe(
            pr.PROBE_ADDR, pr.GET_DEV_CALIB_INFO_PKT, bytes(), ser)
        ack_pkt = pr.wait_for_pkt_ack(pkt, ser)
        if len(ack_pkt):
            data = pr.extract_data_payload_from_pkt(ack_pkt)
            calib_vals = struct.unpack('<2IIiIiIiIiIiIi', data)
            # cqlog.debug("calib pkt data", data.hex())
            cqlog.debug("Probe config values:", calib_vals)
            return calib_vals

    # time.sleep(0.1)
    return None


def get_ble_addr_pkt_data_from_json(config_json:Dict[str, Any]) -> bytearray:
    if not "ble_mac" in config_json:
        return None

    mac_addr_str = config_json["ble_mac"]
    mac_addr = binascii.unhexlify(mac_addr_str.replace(':', ''))
    # (mac_addr.hex())
    return mac_addr

def get_serial_pkt_data_from_json(config_json:Dict[str, Any]) -> str:
    if not "serial" in config_json:
        return None

    serial_str = str(config_json["serial"])
    return serial_str

def get_name_pkt_data_from_json(config_json:Dict[str, Any]) -> str:
    if not "name" in config_json:
        return None
    return str(config_json["name"])

def get_hw_info_from_json(config_json:Dict[str, Any]) -> Dict[str, int]:
    if not "number" in config_json or not "color" in config_json or not "size" in config_json:
        return {}

    if not "hw_version" in config_json:
        hw_ver = 0
    else:
        hw_ver = config_json["hw_version"]

    probe_num = config_json["number"]
    probe_color = config_json["color"]
    probe_size = config_json["size"]

    # if hw_ver is None or probe_num is None or probe_color is None or probe_size is None:
    #     cqlog.debug('missing hw info property in json file')
    #     cqlog.debug(hw_ver, probe_num, probe_color, probe_size)
    #     return None

    size = None
    if 'long' in probe_size:
        size = pr.SIZE_LONG
    else:
        size = pr.SIZE_SHORT

    color = pr.COLOR_ONE
    if probe_color == 2:
        color = pr.COLOR_TWO
    elif probe_color == 3:
        color = pr.COLOR_THREE
    elif probe_color == 4:
        color = pr.COLOR_FOUR
    elif probe_color == 5:
        color = pr.COLOR_FIVE
    elif probe_color == 6:
        color = pr.COLOR_SIX

    hw_info = {
        "hw_ver": hw_ver,
        "number": probe_num,
        "color": color,
        "size": size,
    }

    return hw_info


def get_calibration_pkt_data_from_json(calib_json:Dict[str, Any]) -> bytearray:
    if not "calibration" in calib_json:
        return {}

    calibration_blob = calib_json['calibration']

    calib_gen = calibration_blob["general"]
    calib_meat = calibration_blob["meat"]
    calib_amb = calibration_blob["amb"]
    calib_ref = calibration_blob["ref"]

    cqlog.debug(calib_gen, calib_meat, calib_amb, calib_ref)
    if not (calib_gen and calib_meat and calib_amb and calib_ref):
        cqlog.log('sub calibration properties missing')
        return None

    calib_pkt = calib_gen[0].to_bytes(4, byteorder='little')
    calib_pkt += calib_gen[1].to_bytes(4, byteorder='little')

    # If supporting floating values in future, use struct.pack('<f', value)
    # !!! Must be in the same order as the C struct in cq60.h !!!
    for i in range(len(calib_meat)):
        calib_pkt += calib_meat[i].to_bytes(4, byteorder='little', signed=True)

    for i in range(len(calib_amb)):
        calib_pkt += calib_amb[i].to_bytes(4, byteorder='little', signed=True)

    for i in range(len(calib_ref)):
        calib_pkt += calib_ref[i].to_bytes(4, byteorder='little', signed=True)

    # cqlog.debug("configuration packet:", calib_pkt.hex())
    return calib_pkt


def read_config_from_probe(ser:serial.Serial, nretries:int = 0) -> Dict[str, Any]:
    probe_found, probe_mode, fw_version = pr.check_probe_presence(ser, nretries=nretries)
    if not probe_found:
        cqlog.error('probe not detected')
        return {}

    probe_settings = { "success": False }

    serial_number = get_serial_on_probe(ser, nretries=nretries)
    probe_settings["serial"] = ""
    if serial_number:
        probe_settings["serial"] = serial_number
    cqlog.debug('serial number:', serial_number)

    probe_name = get_custom_name_probe(ser, nretries=nretries)
    probe_settings["name"] = probe_name.decode('ascii')
    cqlog.debug('probe name:', probe_name)

    hw_ver, color, num, size = pr.get_hw_info_from_probe(ser, nretries=nretries)

    color_number = 1
    if color == pr.COLOR_TWO:
        color_number = 2
    elif color == pr.COLOR_THREE:
        color_number = 3
    elif color == pr.COLOR_FOUR:
        color_number = 4
    elif color == pr.COLOR_FIVE:
        color_number = 5
    elif color == pr.COLOR_SIX:
        color_number = 6

    size_str = "short"
    if size == pr.SIZE_LONG:
        size_str = "long"

    probe_settings["hw_version"] = hw_ver
    probe_settings["number"] = num
    probe_settings["color"] = color_number
    probe_settings["size"] = size_str

    info = 'ver[' + str(hw_ver) + '] '
    info += 'color[' + str(color_number) + '] '
    info += 'number[' + str(num) + '] '
    info += 'size[' + size_str + '] '
    # cqlog.debug('hw info:', info)

    ble_addr_read = read_ble_addr_on_probe(ser, nretries=nretries)
    if ble_addr_read is None:
        cqlog.error('bluetooth MAC not found')
        return probe_settings

    mac_str = ":".join(["{:02x}".format(x) for x in ble_addr_read]).upper()
    probe_settings["ble_mac"] = mac_str
    # cqlog.debug('bluetooth MAC:', mac_str)

    calibration_read = get_calibration_from_probe(ser, nretries=nretries)
    # cqlog.debug('calibration data:', calibration_read)
    if calibration_read is None:
        cqlog.error('calibration data not retrieved')
        return probe_settings

    calibration = {}
    # !!! Must be in the same order as the C struct in cq60.h !!!
    calibration["general"] = [calibration_read[0], calibration_read[1]]
    calibration["meat"] = [calibration_read[2], calibration_read[3],
                           calibration_read[4], calibration_read[5]]
    calibration["amb"] = [calibration_read[6], calibration_read[7],
                          calibration_read[8], calibration_read[9]]
    calibration["ref"] = [calibration_read[10], calibration_read[11],
                          calibration_read[12], calibration_read[13]]
    probe_settings["calibration"] = calibration

    # cqlog.debug('general:', calibration_read[0], calibration_read[1])
    # cqlog.debug('meat:', calibration_read[2], calibration_read[3],
    #       calibration_read[4], calibration_read[5])
    # cqlog.debug('amb:', calibration_read[6], calibration_read[7],
    #       calibration_read[8], calibration_read[9])
    # cqlog.debug('ref:', calibration_read[10], calibration_read[11],
    #       calibration_read[12], calibration_read[13])

    probe_settings["success"] = True
    # cqlog.debug(probe_settings)
    cqlog.debug(json.dumps(probe_settings, sort_keys=False, indent=4))
    return probe_settings


def load_config_data_onto_probe(ser:serial.Serial, config:Dict[str, Any], nretries:int = 0) -> bool:
    max_tries = 3
    num_attempts = 0
    is_prod_test_loaded = False

    is_prod_test_loaded = pr.is_probe_in_production_mode(ser, nretries=3)

    if not is_prod_test_loaded:
        cqlog.error("Probe is not in production test mode, config cannot be saved")
        return False

    # Set new config data on probe
    serial_num = get_serial_pkt_data_from_json(config)
    if not serial_num is None:
        cqlog.log('Setting serial number')
        if not set_serial_on_probe(ser, serial_num, nretries=nretries):
            cqlog.error('setting serial number on probe')

    # name = get_name_pkt_data_from_json(config)
    # if not name is None:
    #     cqlog.log('Setting name')
    #     if not set_name_on_probe(ser, name, nretries=nretries):
    #         cqlog.error('setting name on probe')

    hw_info = get_hw_info_from_json(config)
    if hw_info:
        cqlog.log('Setting hardware info')
        if not set_hw_info_on_probe(ser, hw_info, nretries=nretries):
            cqlog.error('setting hardware info (ver, color, number, size) on probe')

    mac = get_ble_addr_pkt_data_from_json(config)
    if mac:
        cqlog.log('Setting BLE MAC')
        if not set_ble_addr_on_probe(ser, mac, nretries=nretries):
            cqlog.error('setting Bluetooth MAC on probe')

    calib_pkt_data = get_calibration_pkt_data_from_json(config)
    if calib_pkt_data:
        cqlog.log('Setting calibration data')
        if not set_calibration_on_probe(ser, calib_pkt_data, nretries=nretries):
            cqlog.error('setting calibration on probe')
            return False

    # Check values after writing
    # cqlog.log('New probe config:')
    # read_config_from_probe(ser)
    return True

