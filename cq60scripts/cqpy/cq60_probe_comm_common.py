# To use:
# pip install crccheck

import os.path
# import subprocess
import sys
import serial
# import serial.tools.list_ports as port_list
# import serial.rs485 as rs485
import time
from datetime import datetime
import struct
import zlib
from typing import List
from typing import Tuple
from . import cqlog

from crccheck.crc import Crc16Modbus

PROBE_ADDR = 0x47

PKT_DATA_LEN_MAX = 512
SERIAL_NUM_LEN_MAX = 64
PKT_BROADCAST_ADDR = 0xFF

RX_TIMEOUT = 2

PKT_MIN_SIZE = 6

# Packet types
GENERIC_PKT_ACK = 0x00
FW_UPDATE_START_PKT = 0x01
FW_UPDATE_DATA_PKT = 0x02
FW_UPDATE_END_PKT = 0x03
HIBERNATE_PKT = 0x05
CONSOLE_PKT = 0x06
REBOOT_PKT = 0x07
GET_FW_VER_PKT = 0x08
GET_FW_INFO_PKT = 0x09
GET_UPTIME_PKT = 0x0A
GET_PROBE_BLE_TEST_PKT = 0x0B
SET_PROBE_BLE_TEST_PKT = 0x0C
GET_PROD_TEST_FLAGS_PKT = 0x0D
SET_PROD_TEST_FLAGS_PKT = 0x0E
GET_COMM_PROT_VER_PKT = 0x0F

READ_NAME_PKT = 0x10
WRITE_NAME_PKT = 0x11
READ_BLE_SEED_PKT = 0x12
WRITE_BLE_SEED_PKT = 0x13
READ_BLE_CONFIG_PKT = 0x14
WRITE_BLE_CONFIG_PKT = 0x15
READ_BLE_ADDR_PKT = 0x16
READ_BLE_LOCAL_NAME_PKT = 0x17
SET_DEV_BLE_ADDR_PKT = 0x18
SET_DEV_HW_INFO_PKT = 0x19
SET_DEV_CALIB_INFO_PKT = 0x1A
GET_DEV_CALIB_INFO_PKT = 0x1B
GET_DEV_HW_INFO_PKT = 0x1C
GET_DEV_SERIAL_PKT = 0x1D
SET_DEV_SERIAL_PKT = 0x1E
READ_SERV_DATA_PKT = 0x20
GET_BLE_PROT_VER_PKT = 0x21
GET_BOOT_INFO_PKT = 0x22

DEBUG_PKT = 0x30

# Range for boradcast packets 0x80 - ?
MEASURE_BATT_PKT = 0x60

# Command return/ack code
ACK_PKT_CMD_GOOD = 0x0
ACK_PKT_CMD_RESEND = 0x1
ACK_PKT_CMD_ABORT = 0x2
ACK_PKT_CMD_INVALID_WRITE_SZ = 0x3
ACK_PKT_CMD_INVALID_DATA = 0x4
ACK_PKT_CMD_WRONG_CRC = 0x5
ACK_PKT_CMD_OP_FAILED = 0x6
ACK_PKT_CMD_UNSUPPORTED_PKT = 0x7

# Enum for color in device config
# IMPORTANT!!!! must match enum DEV_COLOR_T in device_settings.h in probe firmware repo
COLOR_ONE = 0x0
COLOR_TWO = 0x1
COLOR_THREE = 0x2
COLOR_FOUR = 0x3
COLOR_FIVE = 0x4
COLOR_SIX = 0x5
COLOR_SEVEN = 0x6

# COLOR_FROZEN = 0x0  # BLue
# COLOR_LEMON = 0x1  # Yellow
# COLOR_PUMPKIN = 0x2  # Orange
# COLOR_PEACH = 0x3  # Pink
# COLOR_SAGE = 0x4  # Gray green
# COLOR_GENIPAPO = 0x5  # Brown
# COLOR_KALE = 0x6  # Green

# Enum for size in device config
SIZE_SHORT = 0x0
SIZE_LONG = 0x1

TEMP_ERROR_VAL              = 0x7FFF
TEMP_ERROR_SHORT_VAL        = 0x7FFE
TEMP_ERROR_OPEN_VAL         = 0x7FFD
TEMP_ERROR_LOW_OR_OPEN_VAL  = 0x7FFC
TEMP_ERROR_NOT_MEASURED_VAL = 0x7FFB


def calc_checksum(pkt:bytearray) -> int:
    # Fletchers16 checksum
    # sum1 = 0
    # sum2 = 0
    # for b in pkt:
    #     sum1 = (sum1 + b) % 255
    #     sum2 = (sum2 + sum1) % 255

    # return (sum2 << 8) | sum1
    crc = Crc16Modbus.calc(pkt)
    return crc


def add_pkt_checksum(pkt:bytearray) -> bytearray:
    checksum = calc_checksum(pkt)
    pkt += checksum.to_bytes(2, byteorder='little')
    return pkt


def verify_pkt_checksum(pkt:bytearray, pkt_len:int) -> bool:
    checksum_bytes = pkt[pkt_len-2:pkt_len]
    # cqlog.log("pkt Checksum:", checksum_bytes, pkt_len)
    rx_checksum = int.from_bytes(
        checksum_bytes, byteorder='little', signed=False)
    checksum = calc_checksum(pkt[:pkt_len-2])
    # cqlog.log("Rx Checksum:", rx_checksum, " Calc checksum:", checksum)
    if rx_checksum != checksum:
        cqlog.log("Pkt has bad checksum:", pkt_len, hex(rx_checksum), hex(checksum))
        cqlog.pkt("Bad pkt: ", pkt)

    return (rx_checksum == checksum)


def form_pkt(adr:int, func:int, data:bytearray) -> bytearray:
    pkt = adr.to_bytes(1, byteorder='little')\
        + func.to_bytes(1, byteorder='little')\
        + len(data).to_bytes(2, byteorder='little') + data

    checksum = calc_checksum(pkt)
    pkt += checksum.to_bytes(2, byteorder='little')
    # cqlog.debug_pkt("formed pkt: ", pkt)
    return pkt


def send_pkt_to_probe(adr:int, func:int, data:bytearray, ser:serial.Serial) -> bytearray:
    if len(data) > 512:
        cqlog.log("warning: pkt len is greater than expected:", len(data))

    pkt = form_pkt(adr, func, data)
    ser.reset_output_buffer()
    ser.reset_input_buffer()
    ser.write(pkt)
    # ser.flush()
    # ser.reset_input_buffer()
    # time.sleep(0.02)
    # ser.reset_input_buffer()
    # cqlog.debug("tx pkt t:", datetime.now().microsecond)
    # cqlog.debug_pkt("tx pkt: ", pkt)
    # time.sleep(0.1)
    return pkt


def read_packets_from_serial(ser:serial.Serial, bypass_checksum:bool=False) -> List[bytearray]:
    retrys = 0
    abort_cnt = 0
    rx_packets = []
    stop_rx = False
    rx_data = bytes()
    did_get_probe_addr_byte = False

    # if not data_to_parse:
    while not stop_rx:
        retrys += 1
        if retrys > 8:
            # cqlog.log('retry break')
            break

        # cqlog.log('loop')
        current_rx_data = ser.read(600)
        bytes_read = len(current_rx_data)

        # if bytes_read > 0:
        #     cqlog.debug_pkt("rx pkt got bytes: ", current_rx_data)
        #     cqlog.debug("rx pkt got bytes t:", datetime.now())

        #  Discard noise on the uart line for raspberry uart
        if bytes_read == 0:
            # cqlog.log("no bytes, continue")
            continue
        elif bytes_read == 1 and current_rx_data[0] == 0:
            if len(rx_data) == 0:
                # cqlog.debug("discard noise byte")
                # cqlog.debug_pkt("rx pkt .5: ", current_rx_data)
                # cqlog.debug_pkt("rx pkt .6: ", rx_data)
                continue

        # Find the start byte and ignore all other bytes
        if len(rx_data) == 0:
            start_byte_position = 0
            for rx_byte in current_rx_data:
                if rx_byte == 0x47:
                    did_get_probe_addr_byte = True
                    break
                start_byte_position += 1
            # Throw out all the bytes we just read if we don't detect the start byte
            if not did_get_probe_addr_byte:
                continue
            if did_get_probe_addr_byte:
                #cqlog.log("Start byte position:", start_byte_position)
                current_rx_data = current_rx_data[start_byte_position:]
                #cqlog.log("current_rx_data:", current_rx_data)

        rx_data += current_rx_data
        rx_data_len = len(rx_data)

        # 6 bytes min for a complete packet (header + footer)
        if not (rx_data_len >= PKT_MIN_SIZE):
            # cqlog.debug("keep reading")
            continue

        # cqlog.debug_pkt("rx rx_data 2: ", rx_data)

        bytes_parsed = 0
        while bytes_parsed < rx_data_len:
            if rx_data_len - bytes_parsed < 4:
                break

            pkt_header = rx_data[bytes_parsed:bytes_parsed+4]
            # cqlog.debug_pkt ("pkt_header: ", pkt_header)
            try:
                addr, ptype, data_len = struct.unpack('<BBH', pkt_header)
            except Exception as e:
                cqlog.pkt("WARN: unpacking failed", pkt_header)
                break

            if addr == 0 or data_len > PKT_DATA_LEN_MAX:
                # cqlog.debug("invalid addr or len, moving on", addr, data_len)
                bytes_parsed += 1
                continue

            pkt_len = data_len + PKT_MIN_SIZE
            if pkt_len > rx_data_len:
                # cqlog.debug('break')
                break

            pkt_received = rx_data[bytes_parsed: bytes_parsed + pkt_len]
            # cqlog.debug_pkt("Parsed pkt: ", pkt_received)

            if bypass_checksum:
                rx_packets.append(pkt_received)
            else:
                if verify_pkt_checksum(pkt_received, pkt_len):
                    # cqlog.debug_pkt("Processed pkt: ", pkt_received)
                    rx_packets.append(pkt_received)
                    stop_rx = True
                    retrys = 0
                    break
                else:
                    bytes_parsed += 1
                    continue

            bytes_parsed += pkt_len

        if bytes_parsed >= rx_data_len:
            # cqlog.debug('cleared')
            rx_data = bytes()

    # for pkt in rx_packets:
    #     cqlog.debug_pkt("pkts rx: ", pkt)
    return rx_packets


def wait_for_pkt_ack(sent_pkt:bytearray, ser:serial.Serial, timeout:float=RX_TIMEOUT, bypass_checksum:bool=False, supress_err:bool=False) -> bytearray:
    # time.sleep(0.1)
    start_time = datetime.now()
    pkt_ack_received = False
    dumped_mirror_pkt = False
    while not pkt_ack_received:
        rx_pkts = read_packets_from_serial(ser, bypass_checksum)
        # cqlog.debug('wait_for_pkt_ack:', rx_pkts)
        if len(rx_pkts):
            for pkt in rx_pkts:
                if not dumped_mirror_pkt and pkt == sent_pkt:
                    dumped_mirror_pkt = True
                    # cqlog.debug_pkt("Dumped packet: ", pkt)
                    continue
                else:
                    pkt_header = pkt[0:4]
                    addr, pkt_type, data_len = struct.unpack(
                        '<BBH', pkt_header)
                    sent_pkt_type = sent_pkt[1]
                    # cqlog.debug("sent pkt type: ", pkt_type, sent_pkt_type)
                    if pkt_type == sent_pkt_type:
                        # cqlog.debug_pkt("Ack command success packet: ", pkt)
                        return pkt
                    elif pkt_type == (sent_pkt_type | 0x80):
                        if pkt[4] and pkt[4] == ACK_PKT_CMD_UNSUPPORTED_PKT:
                            if not supress_err:
                                cqlog.pkt(
                                    "ERROR: Probe fw does not support pkt type: ", pkt)
                        else:
                            if not supress_err:
                                cqlog.pkt(
                                    "ERROR: Ack command error packet: ", pkt)

                        return bytes()
                    else:
                        if not supress_err:
                            cqlog.pkt("Unknown packet: ", pkt)
                        return bytes()

        time_diff = datetime.now() - start_time
        # cqlog.debug("time diff", time_diff)
        if time_diff.total_seconds() > timeout:
            break

    return bytes()


def rec_unproc_pkt(pkt_sent:bytearray, ser:serial.Serial) -> bytearray:
    stop_rx = False
    rx_data = bytes()

    while not stop_rx:
        rx_data += ser.read(500)
        bytes_read = len(rx_data)

        if bytes_read and pkt_sent in rx_data:
            stop_rx = True
            # cqlog.debug("dumping mirror packet")
            rx_pkt = rx_data[len(pkt_sent):]
            # cqlog.debug_pkt("rx data pkt: ", rx_pkt)
            return rx_pkt

    return []


def destructure_pkt(packet:bytearray) -> Tuple[int, int, int, bytearray, int]:
    data_len = len(packet) - 6  # addr + type + length + checksum
    unpacking_str = '<BBH' + str(data_len) + 'sH'
    addr, pkt_type, data_len, data, chk = struct.unpack(unpacking_str, packet)
    pkt_len = data_len + PKT_MIN_SIZE
    return addr, pkt_type, pkt_len, data, chk


def extract_data_payload_from_pkt(packet:bytearray) -> bytearray:
    addr, pkt_type, pkt_len, data, chk = destructure_pkt(packet)
    return data


def reboot_probe(ser:serial.Serial, addr:int=0x47, wait_ack:bool=True, nretries:int=0) -> bool:
    for retry in range(0, nretries+1):
        pkt = send_pkt_to_probe(addr, REBOOT_PKT, bytes(), ser)
        if wait_ack:
            try:
                ack_pkt = wait_for_pkt_ack(pkt, ser, 1)

                if len(ack_pkt):
                    verify_pkt = form_pkt(addr, REBOOT_PKT, bytes([0x0]))
                    # cqlog.debug('reboot_probe:', ack_pkt.hex(), verify_pkt.hex())
                    # cqlog.debug("ack pkt:", ack_pkt.hex())
                    if ack_pkt == verify_pkt:
                        # cqlog.debug("reboot with ack")
                        return True
            except Exception as e:
                cqlog.log("reboot exception", e)

    # cqlog.debug("sending reboot no ack")
    return False


def get_hw_info_from_probe(ser:serial.Serial, addr:int=0x47, nretries:int=0) -> Tuple[int, int, int, int]:
    for retry in range(0, nretries+1):
        pkt = send_pkt_to_probe(addr, GET_DEV_HW_INFO_PKT, bytes(), ser)
        ack_pkt = wait_for_pkt_ack(pkt, ser)
        # time.sleep(0.1)
        if len(ack_pkt):
            data = extract_data_payload_from_pkt(ack_pkt)
            hw_ver, color, number, size = struct.unpack('<4B', data)
            return hw_ver, color, number, size

    return 0, 0, 0, 0


def get_probe_fw_version(ser:serial.Serial, addr:int=0x47, nretries:int=0) -> str:
    result = ''
    for retry in range(0, nretries+1):
        pkt = send_pkt_to_probe(addr, GET_FW_VER_PKT, bytes(), ser)
        ack_pkt = wait_for_pkt_ack(pkt, ser, 1)
        if len(ack_pkt):
            version = extract_data_payload_from_pkt(ack_pkt)
            version = version.replace(b'\x00', b'').decode("utf-8")
            result = version
            break

    return result


def check_probe_presence(ser:serial.Serial, addr:int=0x47, nretries:int=0) -> Tuple[bool, str, str]:
    probe_found = False
    probe_mode = 'Unknown'
    fw_version = ''

    for retry in range(0, nretries+1):
        pkt = send_pkt_to_probe(addr, GET_FW_VER_PKT, bytes(), ser)
        ack_pkt = wait_for_pkt_ack(pkt, ser, 1)
        if len(ack_pkt):
            version = extract_data_payload_from_pkt(ack_pkt)
            version = version.replace(b'\x00', b'').decode("utf-8")
            if 'BTL' in version:
                probe_found = True
                probe_mode = 'Bootloader'
                fw_version = version
            elif "PROD" in version:
                probe_found = True
                probe_mode = 'Production Test'
            elif "v" in version:
                probe_found = True
                probe_mode = 'Main Application'
                fw_version = version
            break

    #cqlog.debug("Probe Detected: {0}".format(probe_found))
    #cqlog.debug("Probe Mode: {0}".format(probe_mode))
    return probe_found, probe_mode, fw_version


def is_probe_in_production_mode(ser:serial.Serial, addr:int=0x47, nretries:int=0) -> bool:
    version = get_probe_fw_version(ser, addr, nretries=nretries)
    if 'PROD' in version:
        return True

    return False


def is_script_running_on_rpi() -> bool:
    # cqlog.debug(sys.platform)
    system_str = sys.platform
    if 'win' in system_str:
        return False

    sysname, nodename, release, ver, machine = os.uname()
    # cqlog.debug(sysname, nodename, release, ver, machine)
    if 'Linux' in sysname and 'armv7l' in machine:
        return True

    return False
