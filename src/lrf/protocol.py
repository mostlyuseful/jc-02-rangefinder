from __future__ import annotations

from dataclasses import dataclass
from enum import IntEnum
import struct

HEADER = bytes((0xAE, 0xA7))
TAIL = bytes((0xBC, 0xBE))
POWER_ON_TEXT = b"init ok\r\n"
DEFAULT_ADDRESS = 0x00
DEFAULT_BAUDRATE = 9600
SUPPORTED_BAUDRATES = (9600, 115200)


class Command(IntEnum):
    RESET = 0x0B
    RESET_ACK = 0x8B
    SINGLE_MEASUREMENT = 0x05
    SINGLE_MEASUREMENT_RESPONSE = 0x85
    START_CONTINUOUS = 0x0E
    START_CONTINUOUS_ACK = 0x8E
    STOP_CONTINUOUS = 0x0F
    STOP_CONTINUOUS_ACK = 0x8F


class DistanceUnit(IntEnum):
    METER_TENTHS = 0x01
    YARD_TENTHS = 0x02
    FOOT_TENTHS = 0x03

    @property
    def suffix(self) -> str:
        return {
            DistanceUnit.METER_TENTHS: "m",
            DistanceUnit.YARD_TENTHS: "yd",
            DistanceUnit.FOOT_TENTHS: "ft",
        }[self]

    @property
    def scale(self) -> float:
        return 0.1


class ProtocolError(Exception):
    pass


@dataclass(frozen=True, slots=True)
class Packet:
    address: int
    command: int
    data: bytes

    def to_bytes(self) -> bytes:
        data_length = 4 + len(self.data)
        checksum = calc_checksum(data_length, self.address, self.command, self.data)
        return HEADER + bytes((data_length, self.address, self.command)) + self.data + bytes((checksum,)) + TAIL


@dataclass(frozen=True, slots=True)
class Measurement:
    elevation_deg: float
    line_of_sight_distance: float
    sine_height: float
    horizontal_distance: float
    two_point_height: float
    azimuth_deg: float
    horizontal_angle_deg: float
    span: float
    velocity_kmh: float
    distance_unit: DistanceUnit

    @property
    def distance_suffix(self) -> str:
        return self.distance_unit.suffix

    def compact_summary(self) -> str:
        return (
            f"distance={self.line_of_sight_distance:.1f}{self.distance_suffix} "
            f"horizontal={self.horizontal_distance:.1f}{self.distance_suffix} "
            f"elevation={self.elevation_deg:.1f}° "
            f"velocity={self.velocity_kmh:.1f}km/h"
        )


def calc_checksum(data_length: int, address: int, command: int, data: bytes = b"") -> int:
    return (data_length + address + command + sum(data)) & 0xFF


def build_command(command: Command, data: bytes = b"", address: int = DEFAULT_ADDRESS) -> bytes:
    return Packet(address=address, command=int(command), data=data).to_bytes()


RESET_COMMAND = build_command(Command.RESET, b"\x00")
SINGLE_MEASUREMENT_COMMAND = build_command(Command.SINGLE_MEASUREMENT)
START_CONTINUOUS_COMMAND = build_command(Command.START_CONTINUOUS)
STOP_CONTINUOUS_COMMAND = build_command(Command.STOP_CONTINUOUS)


def parse_packet(packet: bytes) -> Packet:
    if len(packet) < 8:
        raise ProtocolError(f"packet too short: {packet.hex(' ')}")
    if packet[:2] != HEADER:
        raise ProtocolError(f"invalid header: {packet[:2].hex(' ')}")
    if packet[-2:] != TAIL:
        raise ProtocolError(f"invalid tail: {packet[-2:].hex(' ')}")

    data_length = packet[2]
    expected_len = data_length + 4
    if len(packet) != expected_len:
        raise ProtocolError(f"packet length mismatch: expected {expected_len}, got {len(packet)}")

    address = packet[3]
    command = packet[4]
    data = packet[5:-3]
    checksum = packet[-3]
    expected_checksum = calc_checksum(data_length, address, command, data)
    if checksum != expected_checksum:
        raise ProtocolError(
            f"checksum mismatch: got 0x{checksum:02X}, expected 0x{expected_checksum:02X}"
        )

    return Packet(address=address, command=command, data=data)


def parse_measurement(data: bytes) -> Measurement:
    if len(data) != 19:
        raise ProtocolError(f"measurement payload must be 19 bytes, got {len(data)}")

    values = struct.unpack(">hhhhhhhhhB", data)
    unit_raw = values[-1]
    try:
        unit = DistanceUnit(unit_raw)
    except ValueError as exc:
        raise ProtocolError(f"unknown distance unit byte: 0x{unit_raw:02X}") from exc

    distance_scale = unit.scale
    return Measurement(
        elevation_deg=values[0] / 10.0,
        line_of_sight_distance=values[1] * distance_scale,
        sine_height=values[2] * distance_scale,
        horizontal_distance=values[3] * distance_scale,
        two_point_height=values[4] * distance_scale,
        azimuth_deg=values[5] / 10.0,
        horizontal_angle_deg=values[6] / 10.0,
        span=values[7] * distance_scale,
        velocity_kmh=values[8] / 10.0,
        distance_unit=unit,
    )
