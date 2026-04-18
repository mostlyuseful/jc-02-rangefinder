# JC-02 Rangefinder in Python

This is a Python implementation of the communication protocol for the JC-02 rangefinder (also known as the AT-82), based on the information available in its PDF manual.

Its claimed measurement range is up to 1000 meters at 5Hz for just 20€ including shipping! It's also amazingly compact (matchbox-sized), making it a great candidate for integration into various DIY projects.

## Usage

If you have `uv` installed, you can run the CLI tool like this, or you can also import the `RangefinderClient` class into your own Python code to interact with the device programmatically.

```bash
uv run lrf --help

# Get a single measurement
uv run lrf single /dev/ttyUSB0

# Start continuous measurement
uv run lrf continuous /dev/ttyUSB0
```

## Wiring

Follow the obvious wiring diagram in the PDF manual, here are just some notes on the pinout:
- Modules is **not** 5V tolerant. Connect to 3.3V only!
- Power on must be connected to 3.3V and will respond with the init ok message.
- FTDI adapters will **not** provide enough current to power the module, so you will need an external 3.3V to 3.8V (max!) power supply. Connect the grounds together.

## AI disclosure

The code in this repo was written in tandem with AI assistance: to help understand the communication protocol, translate the manuals ot English, and generate code.

## License

This project is licensed under the GNU Affero General Public License v3.0 only.
See `LICENSE`.

## PDF manual source

This project was super helpful in getting the Chinese PDF manual: https://github.com/OdevarJr/JC02-1Rangefinder.git (MIT License).
I haven't reused any of the code from that project, but I did use the PDF manual they obtained to understand the device's communication protocol.
