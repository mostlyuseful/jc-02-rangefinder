# JC02-1 Rangefinder Module Commands and Responses

Source manuals reviewed:
- `manuals/JC02-1 英文.pdf`
- `manuals/JC02-1 测距模组中文说明书  20251107 15 .pdf`

## 1. Serial Communication Settings

- **Interface:** UART (TTL level)
- **Baud rate:** `9600` bps default, also supports `115200` bps
- **Start bits:** `1`
- **Data bits:** `8`
- **Stop bits:** `1`
- **Parity:** None
- **Flow control:** None

## 2. Packet Format

All values are hexadecimal.

| Field | Size | Value / Description |
|---|---:|---|
| Header 1 | 1 byte | `AE` |
| Header 2 | 1 byte | `A7` |
| Data Length | 1 byte | Length from **Data Length** through **Checksum** (inclusive) |
| Address | 1 byte | Factory default `00` |
| Command | 1 byte | Command word |
| Data | N bytes | Depends on command |
| Checksum | 1 byte | Sum of **Data Length + Address + Command + Data bytes**, low 8 bits only |
| Tail 1 | 1 byte | `BC` |
| Tail 2 | 1 byte | `BE` |

## 3. Power-On Response

When the module powers on, it automatically returns:

```hex
69 6E 69 74 20 6F 6B 0D 0A
```

ASCII:

```text
init ok\r\n
```

## 4. Commands and Responses

### 4.1 Reset

**Send:**

```hex
AE A7 05 00 0B 00 10 BC BE
```

**Meaning:** Reset command sent during host initialization.

**Successful response:**

```hex
AE A7 04 00 8B 8F BC BE
```

---

### 4.2 Start Single Measurement

**Send:**

```hex
AE A7 04 00 05 09 BC BE
```

**Meaning:** Trigger one measurement. The module performs one measurement and returns one measurement packet.

**Successful response format:**

```hex
AE A7 17 00 85 [MMSG: 19 bytes] [CHK] BC BE
```

Where:
- `17` = data length
- `00` = address
- `85` = single-measurement response command
- `MMSG` = 19-byte measurement payload
- `CHK` = checksum

---

### 4.3 Start Continuous Measurement

**Send:**

```hex
AE A7 04 00 0E 12 BC BE
```

**Meaning:** Start continuous ranging.

**Immediate acknowledgment:**

```hex
AE A7 04 00 8E 92 BC BE
```

**Measurement response format (each successful measurement):**

```hex
AE A7 17 00 85 [MMSG: 19 bytes] [CHK] BC BE
```

**Response on measurement failure:**

```hex
AE A7 04 00 0E 12 BC BE
```

Note: The manuals state that on failure the module responds with the same byte sequence as the continuous-measurement start command.

---

### 4.4 Stop Continuous Measurement

**Send:**

```hex
AE A7 04 00 0F 13 BC BE
```

**Successful response:**

```hex
AE A7 04 00 8F 93 BC BE
```

## 5. Measurement Payload (`MMSG`) Layout

The measurement payload is **19 bytes** total.

| Field | Size |
|---|---:|
| Elevation | 2 bytes |
| Line-of-sight distance | 2 bytes |
| Sine height | 2 bytes |
| Horizontal distance | 2 bytes |
| Two-point height | 2 bytes |
| Azimuth | 2 bytes |
| Horizontal angle | 2 bytes |
| Span | 2 bytes |
| Velocity | 2 bytes |
| Distance unit | 1 byte |

### Encoding

- All 2-byte values are sent as **signed short**
- **Byte order:** high byte first, low byte last (big-endian)

### Units

- **Angles:** `0.1°`
- **Speed:** `0.1 km/h`
- **Distance unit byte:**
  - `01` = `0.1 m`
  - `02` = `0.1 yard`
  - `03` = `0.1 foot`

### Important note from the manuals

The manuals explicitly note that the device **supports only one linear distance measurement item**. In practice, the main reliable field to use is the **line-of-sight distance**.

## 6. Quick Reference Table

| Function | Send | Response |
|---|---|---|
| Power-on | — | `69 6E 69 74 20 6F 6B 0D 0A` |
| Reset | `AE A7 05 00 0B 00 10 BC BE` | `AE A7 04 00 8B 8F BC BE` |
| Single measurement | `AE A7 04 00 05 09 BC BE` | `AE A7 17 00 85 [19-byte payload] [CHK] BC BE` |
| Start continuous measurement | `AE A7 04 00 0E 12 BC BE` | `AE A7 04 00 8E 92 BC BE`, then measurement packets |
| Continuous measurement data | — | `AE A7 17 00 85 [19-byte payload] [CHK] BC BE` |
| Continuous measurement failure | — | `AE A7 04 00 0E 12 BC BE` |
| Stop continuous measurement | `AE A7 04 00 0F 13 BC BE` | `AE A7 04 00 8F 93 BC BE` |

## 7. Example Checksum Calculation

For the single-measurement command:

```hex
AE A7 04 00 05 09 BC BE
```

Checksum is calculated from:

```hex
04 + 00 + 05 = 09
```

So the checksum byte is:

```hex
09
```

## 8. Practical Integration Notes

- Default address is `00`.
- Be sure the supply voltage stays within the manual's stated range: **3.3V to 3.8V**.
- The module sends `init ok` at power-up before normal command/response traffic.
- For continuous mode, expect:
  1. start command
  2. immediate ACK
  3. repeated measurement packets
  4. stop command when finished
