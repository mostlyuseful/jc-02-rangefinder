from __future__ import annotations

if __package__ in {None, ""}:  # support: uv run python src/lrf/cli.py ...
    import sys
    from pathlib import Path

    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from datetime import datetime
from typing import Annotated

import typer
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from lrf.device import RangefinderClient, RangefinderError, RangefinderTimeout
from lrf.protocol import DEFAULT_BAUDRATE, Measurement, SUPPORTED_BAUDRATES

app = typer.Typer(help="CLI for the JC02-1 laser rangefinder module.")
console = Console(stderr=False)
error_console = Console(stderr=True)

PortArg = Annotated[str, typer.Argument(help="Serial port, e.g. /dev/ttyUSB0")]
BaudOpt = Annotated[
    int,
    typer.Option("--baud", "-b", help="UART baud rate", show_default=True),
]
TimeoutOpt = Annotated[
    float,
    typer.Option("--timeout", "-t", help="Serial timeout in seconds", show_default=True),
]
ResetOpt = Annotated[
    bool,
    typer.Option(help="Send reset command before measuring."),
]


def _validate_baudrate(baud: int) -> int:
    if baud not in SUPPORTED_BAUDRATES:
        raise typer.BadParameter(
            f"unsupported baud rate {baud}; expected one of {', '.join(map(str, SUPPORTED_BAUDRATES))}"
        )
    return baud


def _measurement_table(measurement: Measurement) -> Table:
    unit = measurement.distance_suffix
    table = Table(title="Measurement", show_header=True, header_style="bold cyan")
    table.add_column("Field", style="bold")
    table.add_column("Value", justify="right")
    table.add_row("Line-of-sight distance", f"{measurement.line_of_sight_distance:.1f} {unit}")
    table.add_row("Horizontal distance", f"{measurement.horizontal_distance:.1f} {unit}")
    table.add_row("Sine height", f"{measurement.sine_height:.1f} {unit}")
    table.add_row("Two-point height", f"{measurement.two_point_height:.1f} {unit}")
    table.add_row("Span", f"{measurement.span:.1f} {unit}")
    table.add_row("Elevation", f"{measurement.elevation_deg:.1f}°")
    table.add_row("Azimuth", f"{measurement.azimuth_deg:.1f}°")
    table.add_row("Horizontal angle", f"{measurement.horizontal_angle_deg:.1f}°")
    table.add_row("Velocity", f"{measurement.velocity_kmh:.1f} km/h")
    table.add_row("Distance unit byte", f"0x{measurement.distance_unit:02X}")
    return table


def _open_client(port: str, baud: int, timeout: float) -> RangefinderClient:
    return RangefinderClient(port=port, baudrate=_validate_baudrate(baud), timeout=timeout)


@app.command()
def single(
    port: PortArg,
    baud: BaudOpt = DEFAULT_BAUDRATE,
    timeout: TimeoutOpt = 1.5,
    reset: ResetOpt = False,
) -> None:
    """Take a single measurement and print a pretty result table."""
    try:
        with _open_client(port, baud, timeout) as client:
            client.drain_power_on_text()
            if reset:
                console.print("[cyan]Sending reset...[/cyan]")
                client.reset()
            measurement = client.single_measurement()
        console.print(_measurement_table(measurement))
    except (RangefinderError, OSError) as exc:
        error_console.print(Panel.fit(str(exc), title="Error", border_style="red"))
        raise typer.Exit(code=1) from exc


@app.command()
def continuous(
    port: PortArg,
    baud: BaudOpt = DEFAULT_BAUDRATE,
    timeout: TimeoutOpt = 1.5,
    reset: ResetOpt = False,
) -> None:
    """Continuously print measurements until Ctrl-C, then stop the device cleanly."""
    try:
        with _open_client(port, baud, timeout) as client:
            client.drain_power_on_text()
            if reset:
                console.print("[cyan]Sending reset...[/cyan]")
                client.reset()

            console.print(Panel.fit(f"Connected to [bold]{port}[/bold] at {baud} baud", border_style="green"))
            console.print("[cyan]Starting continuous measurement. Press Ctrl-C to stop.[/cyan]")
            client.start_continuous()
            try:
                for measurement in client.iter_continuous_measurements():
                    stamp = datetime.now().strftime("%H:%M:%S")
                    console.print(
                        f"[bold green]{stamp}[/bold green] "
                        f"[white]{measurement.compact_summary()}[/white]"
                    )
            except KeyboardInterrupt:
                console.print("\n[yellow]Stopping continuous measurement...[/yellow]")
                client.stop_continuous()
                console.print("[green]Stopped.[/green]")
    except KeyboardInterrupt:
        console.print("\n[yellow]Interrupted.[/yellow]")
    except (RangefinderTimeout, RangefinderError, OSError) as exc:
        error_console.print(Panel.fit(str(exc), title="Error", border_style="red"))
        raise typer.Exit(code=1) from exc


def main() -> None:
    app()


if __name__ == "__main__":
    main()
