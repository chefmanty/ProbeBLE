# Reference: https://www.dialog-semiconductor.com/sites/default/files/2021-01/AN-B-072-DA14531_Booting_options_v1.5.pdf
import json
import os.path
import sys
import struct
import time
import serial
from typing import List
from typing import Tuple
from datetime import datetime
from . import cq60_probe_comm_common as pr
from .. import cq60_fixture1 as f1
from . import cqlog

from progress.bar import IncrementalBar



def modified_read_packets_from_serial(ser:serial.Serial) -> List[str]:
    retrys = 0
    rx_packets = []
    stop_rx = False
    rx_data = bytes()

    while not stop_rx:
        rx_data += ser.read(1)
        bytes_read = len(rx_data)
        # if bytes_read > 0:
        #     cqlog.debug_pkt("rx pkt: ", rx_data)
        #     cqlog.debug("rx pkt t: ")

        # 6 bytes min for a complete packet (header + footer)
        if bytes_read >= pr.PKT_MIN_SIZE:
            stop_rx = True
            bytes_parsed = 0
            while bytes_parsed < bytes_read:
                pkt_header = rx_data[bytes_parsed:bytes_parsed+4]
                # cqlog.debug_pkt ("pkt_header: ", pkt_header)
                addr, pkt_type, data_len = struct.unpack('<BBH', pkt_header)
                pkt_len = data_len + pr.PKT_MIN_SIZE
                pkt_received = rx_data[bytes_parsed: bytes_parsed + pkt_len]
                # cqlog.debug_pkt("Parsed pkt: ", pkt_received)

                if pr.verify_pkt_checksum(pkt_received, pkt_len):
                    rx_packets.append(pkt_received)
                else:
                    cqlog.pkt("Pkt has bad checksum: ", pkt_received)

                bytes_parsed += pkt_len

        retrys += 1
        if retrys > 4:
            break

    return rx_packets


def reboot_probe_modified(ser:serial.Serial):
    pkt = pr.send_pkt_to_probe(pr.PROBE_ADDR, pr.REBOOT_PKT, bytes(), ser)
    return


def wait_for_start(ser:serial.Serial, timeout) -> bool:
    # Each retry is .5 secs
    retrys = timeout * 2
    got_start = False
    rx_data = bytes()

    # cqlog.debug('wait for Start', datetime.now())

    # if not data_to_parse:
    while retrys > 0:
        rx_data = ser.read(1)

        # wait for start
        if len(rx_data):
            # cqlog.debug('load rx data:', rx_data, datetime.now())
            if rx_data[0] == 0x02:
                got_start = True
                break

        retrys -= 1

    # cqlog.debug('Start end', datetime.now())
    # cqlog.debug("got start: ", got_start)
    return got_start


def wait_for_ack(ser:serial.Serial) -> bool:
    retrys = 50
    got_ack = False
    rx_data = bytes()

    # if not data_to_parse:
    while retrys > 0:
        rx_data = ser.read(1)

        # wait for ack
        if len(rx_data):
            # cqlog.debug("got byte", hex(rx_data[0]))
            if rx_data[0] == 0x06:
                got_ack = True
                break
            elif rx_data[0] == 0x15:
                cqlog.log("got nak, something went wrong")
                break

        retrys -= 1

    # cqlog.debug("got ack: ", got_ack)
    return got_ack


def wait_for_crc(ser:serial.Serial) -> Tuple[bool,int]:
    retrys = 50
    got_crc = False
    crc = 0
    rx_data = bytes()

    while retrys > 0:
        rx_data = ser.read(1)

        # wait for start
        if len(rx_data):
            got_crc = True
            crc = rx_data[0]
            break

        retrys -= 1

    # cqlog.debug("got crc: ", got_crc, crc)
    return got_crc, crc


def wait_for_prompt(ser:serial.Serial):
    ser.flush()
    ser.reset_input_buffer()
    retrys = 50
    rx_data = bytes()

    # if not data_to_parse:
    while retrys > 0:
        rx_data = ser.read(1)

        # wait for start
        if len(rx_data):
            cqlog.log("prompt:", rx_data)

        retrys -= 1


def send_start_of_header(ser:serial.Serial, file_size:int):
    # Start of header byte (0x01) + 2 bytes (LEN_LSB, LEN_MSB)
    fw_len = file_size.to_bytes(2, byteorder='little')
    header = bytes([0x1]) + fw_len
    ser.reset_output_buffer()
    ser.reset_input_buffer()
    ser.write(header)
    # cqlog.debug("sent header:", header.hex(), datetime.now())
    return


def send_firmware(ser:serial.Serial, firmware:bytearray):
    running_on_rpi = pr.is_script_running_on_rpi()
    if not running_on_rpi:
        bar = IncrementalBar('Loading', max=len(
            firmware), suffix='%(percent)d%%')
        for byte in firmware:
            ser.write(bytes([byte]))
            if not running_on_rpi:
                bar.next()
        bar.finish()
    else:
        ser.write(firmware)

    ser.flush()
    return


def transfer_complete(ser:serial.Serial):
    # Finish the transfer process with an ACK
    ser.write(bytes([0x06]))
    # ser.flush()


def load_probe_fw(ser:serial.Serial, updated_file:bytearray, timeout:float, silent:bool=False) -> bool:
    if not wait_for_start(ser, timeout):
        if not silent:
            cqlog.error('Did not get start from device, exiting')
        return False

    send_start_of_header(ser, len(updated_file))
    if not wait_for_ack(ser):
        if not silent:
            cqlog.error('Did not get ack from device, exiting')
        return False

    send_firmware(ser, updated_file)
    got_crc, crc = wait_for_crc(ser)
    if not got_crc:
        if not silent:
            cqlog.error('Did not get crc from device after transfer, exiting')
        return False

    transfer_complete(ser)
    cqlog.debug("Upload complete,", len(updated_file),
          "bytes sent with crc:", hex(crc), "time completed:", datetime.now())

    return True


def check_prod_test_app_load(ser:serial.Serial) -> bool:
    ser.reset_output_buffer()
    ser.reset_input_buffer()
    if pr.is_probe_in_production_mode(ser):
        return True
    return False

