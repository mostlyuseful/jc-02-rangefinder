from __future__ import annotations

from dataclasses import dataclass
import time
from typing import Iterator

import serial
from serial import Serial

from .protocol import (
    Command,
    DEFAULT_BAUDRATE,
    POWER_ON_TEXT,
    ProtocolError,
    Measurement,
    Packet,
    RESET_COMMAND,
    SINGLE_MEASUREMENT_COMMAND,
    START_CONTINUOUS_COMMAND,
    STOP_CONTINUOUS_COMMAND,
    parse_measurement,
    parse_packet,
)


class RangefinderError(Exception):
    pass


class RangefinderTimeout(RangefinderError):
    pass


@dataclass(frozen=True, slots=True)
class RawFrame:
    raw: bytes
    timestamp: float


class RangefinderClient:
    def __init__(
        self,
        port: str,
        *,
        baudrate: int = DEFAULT_BAUDRATE,
        timeout: float = 1.5,
        write_timeout: float = 1.5,
    ) -> None:
        self.port = port
        self.baudrate = baudrate
        self.timeout = timeout
        self.write_timeout = write_timeout
        self._serial: Serial | None = None

    def __enter__(self) -> "RangefinderClient":
        self.open()
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        self.close()

    @property
    def serial(self) -> Serial:
        if self._serial is None:
            raise RangefinderError("serial port is not open")
        return self._serial

    def open(self) -> None:
        if self._serial is not None:
            return
        self._serial = serial.Serial(
            port=self.port,
            baudrate=self.baudrate,
            bytesize=serial.EIGHTBITS,
            parity=serial.PARITY_NONE,
            stopbits=serial.STOPBITS_ONE,
            timeout=self.timeout,
            write_timeout=self.write_timeout,
        )
        self._serial.reset_input_buffer()
        self._serial.reset_output_buffer()

    def close(self) -> None:
        if self._serial is not None:
            self._serial.close()
            self._serial = None

    def drain_power_on_text(self) -> bytes:
        pending = self.serial.in_waiting
        if pending <= 0:
            return b""
        data = self.serial.read(pending)
        return data if data == POWER_ON_TEXT else data

    def reset(self) -> None:
        self._write(RESET_COMMAND)
        packet = self._read_packet()
        if packet.command != Command.RESET_ACK:
            raise RangefinderError(f"unexpected reset response command: 0x{packet.command:02X}")

    def single_measurement(self) -> Measurement:
        self._write(SINGLE_MEASUREMENT_COMMAND)
        packet = self._read_packet()
        if packet.command != Command.SINGLE_MEASUREMENT_RESPONSE:
            raise RangefinderError(
                f"unexpected single measurement response command: 0x{packet.command:02X}"
            )
        return parse_measurement(packet.data)

    def start_continuous(self) -> None:
        self._write(START_CONTINUOUS_COMMAND)
        packet = self._read_packet()
        if packet.command != Command.START_CONTINUOUS_ACK:
            raise RangefinderError(
                f"unexpected start continuous ACK: 0x{packet.command:02X}"
            )

    def stop_continuous(self) -> None:
        self._write(STOP_CONTINUOUS_COMMAND)
        packet = self._read_packet()
        if packet.command != Command.STOP_CONTINUOUS_ACK:
            raise RangefinderError(
                f"unexpected stop continuous ACK: 0x{packet.command:02X}"
            )

    def iter_continuous_measurements(self) -> Iterator[Measurement]:
        while True:
            packet = self._read_packet()
            if packet.command == Command.START_CONTINUOUS:
                continue
            if packet.command != Command.SINGLE_MEASUREMENT_RESPONSE:
                raise RangefinderError(
                    f"unexpected continuous measurement response command: 0x{packet.command:02X}"
                )
            yield parse_measurement(packet.data)

    def read_raw_frame(self) -> RawFrame:
        return RawFrame(raw=self._read_packet_bytes(), timestamp=time.time())

    def _write(self, data: bytes) -> None:
        written = self.serial.write(data)
        if written != len(data):
            raise RangefinderError(f"short write: wrote {written} of {len(data)} bytes")
        self.serial.flush()

    def _read_packet(self) -> Packet:
        raw = self._read_packet_bytes()
        try:
            return parse_packet(raw)
        except ProtocolError as exc:
            raise RangefinderError(str(exc)) from exc

    def _read_packet_bytes(self) -> bytes:
        header = self._read_until_header()
        length_raw = self.serial.read(1)
        if len(length_raw) != 1:
            raise RangefinderTimeout("timed out waiting for packet length byte")
        data_length = length_raw[0]
        remaining = data_length + 1
        payload = self.serial.read(remaining)
        if len(payload) != remaining:
            raise RangefinderTimeout(
                f"timed out waiting for packet payload: got {len(payload)} of {remaining} bytes"
            )
        return header + length_raw + payload

    def _read_until_header(self) -> bytes:
        deadline = time.monotonic() + self.timeout
        window = bytearray()
        while time.monotonic() < deadline:
            chunk = self.serial.read(1)
            if not chunk:
                continue
            window += chunk
            if window.endswith(POWER_ON_TEXT):
                window.clear()
                continue
            if len(window) > 2:
                del window[:-2]
            if bytes(window) == b"\xAE\xA7":
                return b"\xAE\xA7"
        raise RangefinderTimeout("timed out waiting for packet header")
