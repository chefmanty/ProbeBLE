import binascii
import sys
import time
import serial
import json
import struct
from typing import Dict
from typing import Any
from . import cqlog
from . import cq60_probe_comm_common as probe
from . import cq60_prod_device_config as config
from .. import cq60_fixture1 as f1

def_nretries = 10

def check_probe_presence_and_info(ser:serial.Serial, print_json:bool=False, nretries:int=def_nretries) -> Dict[str, Any]:
    ret = { "success": False }

    for retry in range(0, nretries+1):
        probe_detected, probe_mode, ver = probe.check_probe_presence(ser)
        if probe_detected:
            break

    if probe_detected:
        ret = {
            "success": probe_detected,
            "probe_mode": probe_mode,
            "fw_ver": ver
        }

    if print_json:
        cqlog.log_json(ret, "probe_info")
    return ret


def get_probe_fw_info(ser:serial.Serial, print_json:bool=False, nretries:int=def_nretries) -> Dict[str, Any]:
    ret = { "success" : False }
    for retry in range(0, nretries+1):
        pkt = probe.send_pkt_to_probe(probe.PROBE_ADDR, probe.GET_FW_INFO_PKT, bytes(), ser)
        ack_pkt = probe.wait_for_pkt_ack(pkt, ser, 2)
        # time.sleep(0.1)
        if len(ack_pkt):
            data = probe.extract_data_payload_from_pkt(ack_pkt)
            ver1, ver2, valid1, valid2 = struct.unpack('<16s16s??', data)
            ver1 = ver1.replace(b'\x00', b'').decode("utf-8")
            ver2 = ver2.replace(b'\x00', b'').decode("utf-8")
            ret = {
                "success"   : True,
                "app1_valid": bool(valid1),
                "app2_valid": bool(valid2),
                "app1_ver"  : ver1,
                "app2_ver"  : ver2
            }
            break
    if len(ack_pkt)==0:
        cqlog.debug('Could not read fw info from probe')

    if print_json:
        cqlog.log_json(ret, "fw_info")

    return ret


def get_probe_boot_info(ser:serial.Serial, print_json:bool=False, nretries:int=def_nretries) -> Dict[str, Any]:
    ret = { "success" : False }
    for retry in range(0, nretries+1):
        pkt = probe.send_pkt_to_probe(probe.PROBE_ADDR, probe.GET_BOOT_INFO_PKT, bytes(), ser)
        ack_pkt = probe.wait_for_pkt_ack(pkt, ser, 5)
        # time.sleep(0.1)
        if len(ack_pkt):
            data = probe.extract_data_payload_from_pkt(ack_pkt)
            old_nvm_id, new_nvm_id, btl_ver = struct.unpack('<II20s', data)
            btl_ver = btl_ver.replace(b'\x00', b'').decode("utf-8")
            ret = {
                "success"            : True,
                "patition_id_old_nvm": old_nvm_id,
                "patition_id_new_nvm": new_nvm_id,
                "bootloader_ver": btl_ver,
            }
            break
    if len(ack_pkt)==0:
        cqlog.debug('Could not read boot info from probe')

    if print_json:
        cqlog.log_json(ret, "boot_info")

    return ret


def get_probe_hw_info(ser:serial.Serial, print_json:bool=False, nretries:int=def_nretries) -> Dict[str, Any]:
    ret = { "success" : False }
    hw_ver, color, number, size = probe.get_hw_info_from_probe(ser, nretries=nretries)
    if hw_ver > 0 :
        ret = {
            "success" : True,
            "hw_ver": hw_ver,
            "color": color,
            "number": number,
            "size": size
        }

    if print_json:
        cqlog.log_json(ret, "hw_info")
    return ret


def get_probe_serv_data(ser:serial.Serial, temp:bool = False, print_json:bool = False, nretries:int=def_nretries) -> Dict[str, Any]:
    serv_data = { "success" : False }
    for retry in range(0, nretries+1):
        pkt = probe.send_pkt_to_probe(
            probe.PROBE_ADDR, probe.READ_SERV_DATA_PKT, bytes(), ser)

        ack_pkt = probe.wait_for_pkt_ack(pkt, ser, 2, False, True)
        # time.sleep(0.1)
        if len(ack_pkt):
            data = probe.extract_data_payload_from_pkt(ack_pkt)
            if len(data) == 18:
                bat, soc, tip1_t, ext1_t, tip1_a_0v9, tip1_a_1v8, ext1_a_0v9, ref_a_0v9, ref_a_1v8, batt_mv = struct.unpack(
                    '<BBhhHHHHHH', data)
                serv_data = {
                    "success"    : True,
                    "battery"    : bat/100,
                    "soc"        : soc,
                    "tempTip1"   : tip1_t/10,
                    "tempExt1"   : ext1_t/10,
                    "adcTip1_0v9": tip1_a_0v9,
                    "adcTip1_1v8": tip1_a_1v8,
                    "adcExt1_0v9": ext1_a_0v9,
                    "adcRef_0v9" : ref_a_0v9,
                    "adcRef_1v8" : ref_a_1v8,
                    "batt_mv"    : batt_mv,
                }
                break
            elif len(data) == 38:
                bat, soc, int_t, amb_t, tip1_t, tip2_t, tip3_t, ext1_t, tip1_a_0v9, tip1_a_1v8, tip2_a_0v9, tip2_a_1v8, tip3_a_0v9, tip3_a_1v8, ext1_a_0v9, ref_a_0v9, ref_a_1v8, ref2_a_0v9, ref2_a_1v8, batt_mv = struct.unpack(
                    '<BBhhhhhhHHHHHHHHHHHH', data)
                serv_data = {
                    "success"    : True,
                    "battery"    : bat/100,
                    "soc"        : soc,
                    "tempInt"    : int_t/10,
                    "tempAmb"    : amb_t/10,
                    "tempTip1"   : tip1_t/10,
                    "tempTip2"   : tip2_t/10,
                    "tempTip3"   : tip3_t/10,
                    "tempExt1"   : ext1_t/10,
                    "adcTip1_0v9": tip1_a_0v9,
                    "adcTip1_1v8": tip1_a_1v8,
                    "adcTip2_0v9": tip2_a_0v9,
                    "adcTip2_1v8": tip2_a_1v8,
                    "adcTip3_0v9": tip3_a_0v9,
                    "adcTip3_1v8": tip3_a_1v8,
                    "adcExt1_0v9": ext1_a_0v9,
                    "adcRef_0v9" : ref_a_0v9,
                    "adcRef_1v8" : ref_a_1v8,
                    "adcRef2_0v9": ref2_a_0v9,
                    "adcRef2_1v8": ref2_a_1v8,
                    "batt_mv"    : batt_mv,
                }
                break
            elif len(data) == 44:
                bat, soc, int_t, amb_t, tip1_t, tip2_t, tip3_t, tip4_t, ext1_t, tip1_a_0v9, tip1_a_1v8, tip2_a_0v9, tip2_a_1v8, tip3_a_0v9, tip3_a_1v8, tip4_a_0v9, tip4_a_1v8, ext1_a_0v9, ref_a_0v9, ref_a_1v8, ref2_a_0v9, ref2_a_1v8, batt_mv = struct.unpack(
                    '<BBhhhhhhhHHHHHHHHHHHHHH', data)
                serv_data = {
                    "success"    : True,
                    "battery"    : bat/100,
                    "soc"        : soc,
                    "tempInt"    : int_t/10,
                    "tempAmb"    : amb_t/10,
                    "tempTip1"   : tip1_t/10,
                    "tempTip2"   : tip2_t/10,
                    "tempTip3"   : tip3_t/10,
                    "tempTip4"   : tip4_t/10,
                    "tempExt1"   : ext1_t/10,
                    "adcTip1_0v9": tip1_a_0v9,
                    "adcTip1_1v8": tip1_a_1v8,
                    "adcTip2_0v9": tip2_a_0v9,
                    "adcTip2_1v8": tip2_a_1v8,
                    "adcTip3_0v9": tip3_a_0v9,
                    "adcTip3_1v8": tip3_a_1v8,
                    "adcTip4_0v9": tip4_a_0v9,
                    "adcTip4_1v8": tip4_a_1v8,
                    "adcExt1_0v9": ext1_a_0v9,
                    "adcRef_0v9" : ref_a_0v9,
                    "adcRef_1v8" : ref_a_1v8,
                    "adcRef2_0v9": ref2_a_0v9,
                    "adcRef2_1v8": ref2_a_1v8,
                    "batt_mv"    : batt_mv,
                }
                break
            elif len(data) == 12:
                bat, soc, tip1_t, ext1_t, tip1_a, amb1_a, ref_a = struct.unpack(
                    '<BBhhHHH', data)
                serv_data = {
                    "success" : True,
                    "battery" : bat/100,
                    "soc"     : soc,
                    "tempTip1": tip1_t/10,
                    "tempExt1": ext1_t/10,
                    "adcTip1" : tip1_a,
                    "adcAmb1" : amb1_a,
                    "adcRef"  : ref_a,
                }
                break
            elif len(data) == 14:
                bat, soc, tip1_t, ext1_t, tip1_a, ext1_a, ref_a, batt_mv = struct.unpack(
                    '<BBhhHHHH', data)
                serv_data = {
                    "success"   : True,
                    "battery"   : bat,
                    "soc"       : soc,
                    "tempTip1"  : tip1_t/10,
                    "tempExt1"  : ext1_t/10,
                    "adcTip1"   : tip1_a,
                    "adcExt1"   : ext1_a,
                    "adcRef"    : ref_a,
                    "batt_mv"   : batt_mv,
                }
                break
            if serv_data is None:
                cqlog.debug('Could not unpack serv data from probe')
        else:
            # Try old service type on error
            if temp:
                serv_type = bytes([0x01, 0x10])
            else:
                serv_type = bytes([0x02, 0x10])

            pkt = probe.send_pkt_to_probe(
                probe.PROBE_ADDR, probe.READ_SERV_DATA_PKT, serv_type, ser)
            ack_pkt = probe.wait_for_pkt_ack(pkt, ser, 2)
            # time.sleep(0.1)
            if len(ack_pkt) == 0:
                cqlog.debug('Could not get ack data from probe')
                continue

            data = probe.extract_data_payload_from_pkt(ack_pkt)

            serv_data = None
            if temp:
                ver, code, bat, soc, tip1_t, ext1_t, cnt = struct.unpack(
                    '<BBBBhhH', data)
                serv_data = {
                    "success" : True,
                    # "version" : ver,
                    # "code"    : code,
                    "battery" : bat/100,
                    "soc"     : soc,
                    "tempTip1": tip1_t/10,
                    "tempExt1": ext1_t/10,
                }
                break
            else:
                ver, code, bat, soc, tip1_a, ext1_a, ref_a, cnt = struct.unpack(
                    '<BBBBHHHH', data)
                serv_data = {
                    "success": True,
                    # "version": ver,
                    # "code"   : code,
                    "battery": bat/100,
                    "soc"    : soc,
                    "adcTip1": tip1_a,
                    "adcExt1": ext1_a,
                    "adcRef" : ref_a,
                }
                break

    if print_json:
        cqlog.log_json(serv_data, "serv_data")

    return serv_data


def set_bt_mac_on_probe(ser:serial.Serial, bt_mac:str, print_json:bool=False, nretries:int=def_nretries) -> Dict[str, Any]:
    ret = { "success" : False }

    for dummy in range(0, 1):
        if not probe.is_probe_in_production_mode(ser, nretries=nretries):
            cqlog.error('Probe not in factory mode')
            break

        mac_addr = binascii.unhexlify(bt_mac.replace(':', ''))
        # cqlog.debug('Mac addr:', mac_addr)
        if not config.set_ble_addr_on_probe(ser, mac_addr, nretries=nretries):
            cqlog.error('Could not set mac addr')
            break

        verify_mac = config.read_ble_addr_on_probe(ser, nretries=nretries)
        if verify_mac != mac_addr:
            cqlog.error('Could not verify set mac.  macs:', verify_mac, mac_addr)
            break

        ret = {
            "success": True,
            "mac_addr": bt_mac
        }

    if print_json:
        cqlog.log_json(ret, "set_mac")
    return ret


def get_bt_mac_on_probe(ser:serial.Serial, print_json:bool=False, nretries:int=def_nretries) -> Dict[str, Any]:
    ret = { "success" : False }
    mac_data = config.read_ble_addr_on_probe(ser, nretries=nretries)
    if not mac_data:
        return ret
    bt_mac = "%02X:%02X:%02X:%02X:%02X:%02X" % struct.unpack("6B", mac_data)

    ret = {
        "success" : True,
        "mac_addr": bt_mac
    }

    if print_json:
        cqlog.log_json(ret, "get_mac")
    return ret


def set_serial_number_on_probe(ser:serial.Serial, serial_num:str, print_json:bool=False, nretries:int=def_nretries) -> Dict[str, Any]:
    ret = { "success" : False }
    if not probe.is_probe_in_production_mode(ser, nretries=nretries):
        cqlog.error('Probe not in factory mode')
        return ret

    if len(serial_num) > probe.SERIAL_NUM_LEN_MAX:
        cqlog.error('Invalid serial length', len(serial_num))
        return ret

    for retry in range(0, nretries+1):
        pkt = probe.send_pkt_to_probe(
            probe.PROBE_ADDR, probe.SET_DEV_SERIAL_PKT, bytes(serial_num, 'utf-8'), ser)
        ack_pkt = probe.wait_for_pkt_ack(pkt, ser)
        if not len(ack_pkt):
            cqlog.debug('No response for setting serial')
            continue

        verify_pkt = probe.form_pkt(probe.PROBE_ADDR, probe.SET_DEV_SERIAL_PKT, bytes())
        if ack_pkt != verify_pkt:
            cqlog.debug('Invalid response for setting BLE config',
                ack_pkt.hex(), verify_pkt.hex())
            continue

        pkt = probe.send_pkt_to_probe(probe.PROBE_ADDR, probe.GET_DEV_SERIAL_PKT, bytes(), ser)
        ack_pkt = probe.wait_for_pkt_ack(pkt, ser)
        if not len(ack_pkt):
            cqlog.debug('No response for reading serial')
            continue

        data = probe.extract_data_payload_from_pkt(ack_pkt)
        read_serial_num = data.replace(b'\x00', b'').decode("utf-8")
        if read_serial_num != serial_num:
            cqlog.debug('serial mismatch:', read_serial_num, serial_num)
            continue

        ret = { "success" : True, "sn" : serial_num }
        break


    if print_json:
        cqlog.log_json(ret, "set_serial")

    return ret


def get_probe_name(ser:serial.Serial, print_json:bool=False, nretries:int=def_nretries) -> Dict[str, Any]:
    ret = { "success" : False }
    for retry in range(0, nretries+1):
        pkt = probe.send_pkt_to_probe(probe.PROBE_ADDR, probe.READ_NAME_PKT, bytes(), ser)
        ack_pkt = probe.wait_for_pkt_ack(pkt, ser, 2)
        if len(ack_pkt):
            data = probe.extract_data_payload_from_pkt(ack_pkt)
            probe_name = data.decode("ascii")
            if probe_name:
                ret = { "success":True, "probe_name": probe_name }
                break

    if print_json:
        cqlog.log_json(ret, "get_name")
    return ret


def set_probe_name(ser:serial.Serial, name:str, print_json:bool=False, nretries:int=def_nretries) -> Dict[str, Any]:
    ret = { "success" : False }

    for retry in range(0, nretries+1):
        pkt = probe.send_pkt_to_probe(
            probe.PROBE_ADDR, probe.WRITE_NAME_PKT, bytes(name, 'ascii'), ser)
        ack_pkt = probe.wait_for_pkt_ack(pkt, ser, 2)
        if len(ack_pkt):
            verify_pkt = probe.form_pkt(probe.PROBE_ADDR, probe.WRITE_NAME_PKT, bytes())
            if ack_pkt == verify_pkt:
                pkt = probe.send_pkt_to_probe(
                    probe.PROBE_ADDR, probe.READ_NAME_PKT, bytes(), ser)
                ack_pkt = probe.wait_for_pkt_ack(pkt, ser, 2)
                if len(ack_pkt):
                    data = probe.extract_data_payload_from_pkt(ack_pkt)
                    probe_name = data.decode("ascii")
                    if probe_name == name:
                        ret = { "success" : True, "probe_name" : probe_name }
                        break

    # time.sleep(0.1)
    if print_json:
        cqlog.log_json(ret, "set_name")
    return ret


def set_ble_seed_on_probe(ser:serial.Serial, ble_seed:int, print_json:bool=False, nretries:int=def_nretries) -> Dict[str, Any]:
    result = {"success": False}
    ble_seed = ble_seed.to_bytes(2, byteorder='little')

    for retry in range(0, nretries+1):
        pkt = probe.send_pkt_to_probe(
            probe.PROBE_ADDR, probe.WRITE_BLE_SEED_PKT, ble_seed, ser)
        ack_pkt = probe.wait_for_pkt_ack(pkt, ser, 1)
        if len(ack_pkt):
            verify_pkt = probe.form_pkt(
                probe.PROBE_ADDR, probe.WRITE_BLE_SEED_PKT, bytes())
            if ack_pkt == verify_pkt:
                result = {"success": True}
                break

    if print_json:
        cqlog.log_json(result, "set_ble_seed")
    return result


def get_ble_seed_on_probe(ser:serial.Serial, print_json:bool=False, nretries:int=def_nretries) -> Dict[str, Any]:
    ret = { "success" : False }

    for retry in range(0, nretries+1):
        pkt = probe.send_pkt_to_probe(
            probe.PROBE_ADDR, probe.READ_BLE_SEED_PKT, bytes(), ser)
        ack_pkt = probe.wait_for_pkt_ack(pkt, ser, 1)
        if len(ack_pkt):
            data = probe.extract_data_payload_from_pkt(ack_pkt)
            ble_seed = struct.unpack('<H', data)
            ret = { "success":True, "ble_seed": ble_seed[0] }
            break

    if print_json:
        cqlog.log_json(ret, "get_ble_seed")

    return ret


def get_ble_config_on_probe(ser:serial.Serial, print_json:bool=True, nretries:int=def_nretries) -> Dict[str, Any]:
    ret = { "success" : False }

    for retry in range(0, nretries+1):
        pkt = probe.send_pkt_to_probe(
            probe.PROBE_ADDR, probe.READ_BLE_CONFIG_PKT, bytes(), ser)
        ack_pkt = probe.wait_for_pkt_ack(pkt, ser, 1)
        if len(ack_pkt):
            data = probe.extract_data_payload_from_pkt(ack_pkt)
            ble_config = struct.unpack('<H', data)
            ret = { "success" : True, "ble_config": ble_config[0] }
            break

    if print_json:
        cqlog.log_json(ret, "get_ble_config")
    return ret


def set_ble_config_on_probe(ser:serial.Serial, config:int, print_json:bool=False, nretries:int=def_nretries) -> Dict[str, Any]:
    ret = { "success" : False }

    for retry in range(0, nretries+1):
        ble_config = config.to_bytes(2, byteorder='little')
        pkt = probe.send_pkt_to_probe(
            probe.PROBE_ADDR, probe.WRITE_BLE_CONFIG_PKT, ble_config, ser)
        ack_pkt = probe.wait_for_pkt_ack(pkt, ser, 2)
        if not len(ack_pkt):
            cqlog.debug('No response for setting BLE config')
            continue

        verify_pkt = probe.form_pkt(probe.PROBE_ADDR, probe.WRITE_BLE_CONFIG_PKT, bytes())
        if ack_pkt != verify_pkt:
            cqlog.debug('Invalid response for setting BLE config',
                ack_pkt.hex(), verify_pkt.hex())
            continue

        pkt = probe.send_pkt_to_probe(
            probe.PROBE_ADDR, probe.READ_BLE_CONFIG_PKT, bytes(), ser)
        ack_pkt = probe.wait_for_pkt_ack(pkt, ser, 1)
        if not len(ack_pkt):
            cqlog.debug('No response for reading BLE config')
            continue

        data = probe.extract_data_payload_from_pkt(ack_pkt)
        read_ble_config = struct.unpack('<H', data)
        # cqlog.debug("ble config: ", read_ble_config[0])

        if read_ble_config[0] != config:
            cqlog.debug('Mismatch in BLE config set', config, read_ble_config)
            continue

        ret = { "success" : True, "ble_config":config}
        break

    if print_json:
        cqlog.log_json(ret, "set_ble_config")
    return ret


def set_ble_test_on_probe(ser:serial.Serial, auto_test_on:int, adv_channel:int, adv_interval:int, print_json:bool=False, nretries:int=def_nretries) -> Dict[str, Any]:
    result = {"success": False}

    test_settings = auto_test_on.to_bytes(1, byteorder='little')
    test_settings += adv_channel.to_bytes(1, byteorder='little')
    test_settings += adv_interval.to_bytes(4, byteorder='little')
    # cqlog.debug(test_settings.hex())

    for retry in range(0, nretries+1):
        pkt = probe.send_pkt_to_probe(
            probe.PROBE_ADDR, probe.SET_PROBE_BLE_TEST_PKT, test_settings, ser)
        ack_pkt = probe.wait_for_pkt_ack(pkt, ser, 10)
        if len(ack_pkt):
            verify_pkt = probe.form_pkt(
                probe.PROBE_ADDR, probe.SET_PROBE_BLE_TEST_PKT, bytes())
            if ack_pkt == verify_pkt:
                result = {"success": True}
                break

    if print_json:
        cqlog.log_json(result, "set_ble_test")
    return result


def get_ble_test_on_probe(ser:serial.Serial, print_json:bool=False, nretries:int=def_nretries) -> Dict[str, Any]:
    ret = { "success" : False }
    for retry in range(0, nretries+1):
        pkt = probe.send_pkt_to_probe(
            probe.PROBE_ADDR, probe.GET_PROBE_BLE_TEST_PKT, bytes(), ser)
        ack_pkt = probe.wait_for_pkt_ack(pkt, ser, 10)
        if len(ack_pkt):
            data = probe.extract_data_payload_from_pkt(ack_pkt)
            test, channel, intv = struct.unpack('<BBI', data)
            ret = { "success": True, "on_off":test, "channel":channel, "interval":intv}
            break

    if print_json:
        cqlog.log_json(ret, "get_ble_test")

    return ret


def set_prod_test_flags_on_probe(ser:serial.Serial, test_id:int, test_passed:bool, print_json:bool=False, nretries:int=def_nretries) -> Dict[str, Any]:
    result = {"success": False}

    flags = 1 << test_id
    flag_data = bytes()
    if test_passed:
        flag_data += flags.to_bytes(4, byteorder='little')
        flag_data += int(0).to_bytes(4, byteorder='little')
        flag_data += int(0).to_bytes(4, byteorder='little')
        flag_data += int(0).to_bytes(4, byteorder='little')
    else:
        flag_data += int(0).to_bytes(4, byteorder='little')
        flag_data += int(0).to_bytes(4, byteorder='little')
        flag_data += flags.to_bytes(4, byteorder='little')
        flag_data += int(0).to_bytes(4, byteorder='little')

    for retry in range(0, nretries+1):
        pkt = probe.send_pkt_to_probe(
            probe.PROBE_ADDR, probe.SET_PROD_TEST_FLAGS_PKT, flag_data, ser)
        ack_pkt = probe.wait_for_pkt_ack(pkt, ser, 2)
        if len(ack_pkt):
            verify_pkt = probe.form_pkt(
                probe.PROBE_ADDR, probe.SET_PROD_TEST_FLAGS_PKT, bytes())
            if ack_pkt == verify_pkt:
                result = {"success": True}
                break

    if print_json:
        cqlog.log_json(result, "set_prod_test_flags")
    return result


def clear_prod_test_flags_on_probe(ser:serial.Serial, test_id:int, print_json:bool=False, nretries:int=def_nretries) -> Dict[str, Any]:
    result = {"success": False}

    if test_id >= 0:
      flags = 1 << test_id
      flag_data = bytes()
      flag_data += int(0).to_bytes(4, byteorder='little')
      flag_data += flags.to_bytes(4, byteorder='little')
      flag_data += int(0).to_bytes(4, byteorder='little')
      flag_data += flags.to_bytes(4, byteorder='little')
    else:
      flags = 0xFFFFFFFF
      flag_data = bytes()
      flag_data += int(0).to_bytes(4, byteorder='little')
      flag_data += flags.to_bytes(4, byteorder='little')
      flag_data += int(0).to_bytes(4, byteorder='little')
      flag_data += flags.to_bytes(4, byteorder='little')

    for retry in range(0, nretries+1):
        pkt = probe.send_pkt_to_probe(
            probe.PROBE_ADDR, probe.SET_PROD_TEST_FLAGS_PKT, flag_data, ser)
        ack_pkt = probe.wait_for_pkt_ack(pkt, ser, 2)
        if len(ack_pkt):
            verify_pkt = probe.form_pkt(
                probe.PROBE_ADDR, probe.SET_PROD_TEST_FLAGS_PKT, bytes())
            if ack_pkt == verify_pkt:
                result = {"success": True}
                break

    if print_json:
        cqlog.log_json(result, "clear_prod_test_flags")
    return result


def get_prod_test_flags_on_probe(ser:serial.Serial, print_json:bool=False, nretries:int=def_nretries) -> Dict[str, any]:
    ret = { "success":False}

    for retry in range(0, nretries):
        pkt = probe.send_pkt_to_probe(
            probe.PROBE_ADDR, probe.GET_PROD_TEST_FLAGS_PKT, bytes(), ser)
        ack_pkt = probe.wait_for_pkt_ack(pkt, ser, 1)
        if len(ack_pkt):
            data = probe.extract_data_payload_from_pkt(ack_pkt)
            tests_passed, tests_failed = struct.unpack('<II', data)
            # cqlog.debug("Prod flags:", hex(tests_passed), hex(tests_failed))
            ret = {
                "success"                : True,
                "production_tests_passed": tests_passed,
                "production_tests_failed": tests_failed,
            }
            break

    if print_json:
        cqlog.log_json(ret, "get_prod_test_flags")

    return ret


def get_serial_on_probe(ser:serial.Serial, print_json:bool=False, nretries:int=def_nretries) -> Dict[str, Any]:
    ret = { "success" : False }

    for retry in range(0, nretries+1):
        pkt = probe.send_pkt_to_probe(
            probe.PROBE_ADDR, probe.GET_DEV_SERIAL_PKT, bytes(), ser)
        ack_pkt = probe.wait_for_pkt_ack(pkt, ser)
        if len(ack_pkt):
            data = probe.extract_data_payload_from_pkt(ack_pkt)
            # serial_num = data.replace(b'\x00', b'').decode("utf-8")
            ret = {
                "success" : True,
                "probe_sn": data.decode("utf-8"),
            }
            break

    if print_json:
        cqlog.log_json(ret, "get_serial")

    return ret


def get_serv_data_version(ser:serial.Serial, print_json:bool=False, nretries:int=def_nretries) -> Dict[str, Any]:
    ret = { "success" : False }

    for retry in range(0, nretries+1):
        serial_serv_ver_pkt = probe.send_pkt_to_probe(
            probe.PROBE_ADDR, probe.GET_COMM_PROT_VER_PKT, bytes(), ser)

        serial_ack_pkt = probe.wait_for_pkt_ack(serial_serv_ver_pkt, ser)

        ble_serv_ver_pkt = probe.send_pkt_to_probe(
            probe.PROBE_ADDR, probe.GET_BLE_PROT_VER_PKT, bytes(), ser)

        ble_ack_pkt = probe.wait_for_pkt_ack(ble_serv_ver_pkt, ser)

        if len(serial_ack_pkt) and len(ble_ack_pkt):
            ser_ver_data = probe.extract_data_payload_from_pkt(serial_ack_pkt)
            ble_ver_data = probe.extract_data_payload_from_pkt(ble_ack_pkt)
            # cqlog.debug("ver data:", ser_ver_data.hex(), ble_ver_data.hex())
            ser_ver = ser_ver_data.decode("ascii")
            ble_ver = ble_ver_data.decode("ascii")
            ret = { "success":True, "serial_prot_ver":ser_ver, "ble_prot_ver":ble_ver }
            break

    if print_json:
        cqlog.log_json(ret, "get_ser_data_ver")
    # time.sleep(0.1)
    return ret


def get_probe_uptime(ser:serial.Serial, print_json:bool=False, nretries:int=def_nretries) -> Dict[str, Any]:
    ret = {"success":False}

    for retry in range(0, nretries+1):
        pkt = probe.send_pkt_to_probe(probe.PROBE_ADDR, probe.GET_UPTIME_PKT, bytes(), ser)
        ack_pkt = probe.wait_for_pkt_ack(pkt, ser, 1)
        if len(ack_pkt):
            data = probe.extract_data_payload_from_pkt(ack_pkt)
            uptime = int(struct.unpack('<I', data)[0])
            # cqlog.debug("Probe uptime", uptime, ack_pkt.hex())
            result = uptime
            ret = { "success":True, "uptime":uptime/10 }
            break

    if print_json:
        cqlog.log_json(ret, "get_uptime")
    return ret


def hibernate_probe(ser:serial.Serial, print_json:bool=False, nretries:int=def_nretries) -> Dict[str, Any]:
    ret = { "success":False}

    for retry in range(0, nretries+1):
        pkt = probe.send_pkt_to_probe(probe.PROBE_ADDR, probe.HIBERNATE_PKT, bytes(), ser)
        ack_pkt = probe.wait_for_pkt_ack(pkt, ser, 4)
        if len(ack_pkt) == 0:
            continue
        # cqlog.debug('hibernate_probe ack pkt:', ack_pkt.hex())

        time.sleep(0.1)
        verify_pkt = probe.form_pkt(probe.PROBE_ADDR, probe.HIBERNATE_PKT, bytes([0x0]))
        # cqlog.debug('hibernate_probe verify pkt:', verify_pkt.hex())
        if ack_pkt == verify_pkt:
            ret = { "success":True }
            break

    if print_json:
        cqlog.log_json(ret, "hibernate")
    return


def reboot(ser:serial.Serial, print_json:bool=False, nretries:int=def_nretries) -> Dict[str, Any]:
    ret = { "success": False }
    rebooted = probe.reboot_probe(ser, nretries=nretries)
    ser.reset_output_buffer()
    ser.reset_input_buffer()
    if rebooted:
        time.sleep(2)  # Wait 2 secs (max time for probe to return)
        probe_detected, probe_mode, ver = probe.check_probe_presence(ser, nretries=nretries)

        ret = { "success": probe_detected }

    if print_json:
        cqlog.log_json(ret, "reboot")
    return ret


def debug(ser:serial.Serial, cmd:int, print_json:bool=False, nretries:int=def_nretries) -> Dict[str, Any]:
    result = {"success": False}

    debug_data = bytes()
    debug_data += int(cmd).to_bytes(1, byteorder='little')

    for retry in range(0, nretries+1):
        pkt = probe.send_pkt_to_probe(probe.PROBE_ADDR, probe.DEBUG_PKT, debug_data, ser)
        ack_pkt = probe.wait_for_pkt_ack(pkt, ser, 1)
        if len(ack_pkt):
            data = probe.extract_data_payload_from_pkt(ack_pkt)
            cmd = int(data[0])
            result["cmd"] = cmd
            result['spacer'] = [ int(data[1]), int(data[2]), int(data[3]) ]

            if cmd==0:
                result["success"] = True
                break
            elif cmd==1:
                result["data"] = struct.unpack_from('<60I', data, offset=4)
                result["data_hex"] = [hex(v) for v in result["data"]]
                result["success"] = True
                break

    if print_json:
        cqlog.log_json(result, "clear_prod_test_flags")
    return result
