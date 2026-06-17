
# For more info on firmware image format:
# https://www.dialog-semiconductor.com/sites/default/files/um-b-012_da14580_581_583_creation_of_a_secondary_boot_loader_v3.2.pdf
# http://lpccs-docs.dialog-semiconductor.com/Tutorial-BLE-SUOTA-DA145x/flashing_and_upgrading.html

# //image header structure
# typedef struct da_fw_image_header {
#     uint8_t signature[2];
#     uint8_t validflag;
#     uint8_t imageid;
#     uint32_t code_size;
#     uint32_t CRC;
#     uint8_t version[16];
#     uint32_t timestamp;
#     uint8_t encryption;
#     uint8_t reserved[31];
# } da_fw_image_header;

import os.path
import sys
import os
import struct
from crccheck.crc import Crc32
import time
from .cqpy import cq60_probe_version as ver


def get_time_stamp():
    seconds = int(time.time())
    time_stamp = seconds.to_bytes(4, byteorder='little')
    # cqlog.debug("Seconds since epoch =", seconds)
    return time_stamp


def get_version_str():
    ver_str = bytes(ver.get_app_version_string(), 'UTF-8')
    while len(ver_str) < 16:
        ver_str += bytes('\0', 'UTF-8')

    return ver_str


def append_image_header(file):
    signature = bytes([0x70, 0x51])
    fw_len = len(file).to_bytes(4, byteorder='little')
    crc = Crc32.calc(file).to_bytes(4, byteorder='little')
    ver = get_version_str()
    ts = get_time_stamp()
    # cqlog.debug('header info', signature.hex(), fw_len.hex(), crc.hex(), ver.hex(), ts.hex())
    # valid flag and image id
    header = signature + bytes([0xAA]) + bytes([0xFF])
    header += fw_len + crc + ver + ts + bytes([0])  # encryption is not enabled

    while len(header) < 64:
        header += bytes([0xff])

    # cqlog.debug('header', header.hex())
    new_file = header + file
    return new_file


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("Need firmware file location")
        sys.exit()
    else:
        file_path = sys.argv[1]

        if not ".bin" in file_path:
            print("File type must be bin")
            sys.exit()

        if not os.path.exists(file_path):
            print("File does not exist:", file_path)
            sys.exit()

        print("Probe fw bin path: ", file_path)


    with open(file_path, mode='rb') as file:  # b is important -> binary
        fileContent = file.read()
        updated_file = append_image_header(fileContent)

        file_name = 'cq60_' + ver.get_app_version_string() + '.img'
        img_file = open(file_name, "wb")
        img_file.write(updated_file)
        img_file.close()
        print("Output file: ", file_name)

