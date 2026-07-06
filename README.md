# FlightLog uploder

Small tool for uploading `.igc` track files to flightlog.org

## Prerequsites

Running the script with `uv` will automatically install the depency (`requests`)
https://docs.astral.sh/uv/getting-started/installation/

## Usage

Running this command will prompt you for username and password, and then upload the trackfile to
FlightLog.

```bash
uv run flupload.py tracklog1.igc --wing "Ozone Buzz Z6"
```

You can upload multiple `.igc` files at once
```bash
uv run flupload.py tracklog1.igc tracklog2.igc --wing "Ozone Buzz Z6"
```

