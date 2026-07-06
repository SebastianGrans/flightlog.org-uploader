#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["requests"]
# ///

import argparse
from enum import IntEnum
import logging
import os
from pathlib import Path
import readline  # noqa: F401 — enables arrow keys and history for input()
import sys
from urllib.parse import parse_qs, urlparse
import requests

BASE_URL = "https://flightlog.org/fl.html"

log = logging.getLogger(__name__)


class FlightType(IntEnum):
    TEST_FLIGHT = 0
    PG = 1


class PageId(IntEnum):
    LOGIN = 37
    UPLOAD_FLIGHT = 30


def login(session: requests.Session, username: str, password: str) -> str:
    session.get(BASE_URL, params={"l": 1, "a": PageId.LOGIN})

    resp = session.post(
        BASE_URL,
        params={"l": 1, "a": PageId.LOGIN},
        data={
            "form": "login",
            "login_name": username,
            "pw": password,
            "url": "",
        },
    )
    resp.raise_for_status()
    log.debug(f"Login response (url={resp.url}):\n{resp.text}")

    # The redirector URL contains the user_id in the query string if login was successful.
    user_id = parse_qs(urlparse(resp.url).query).get("user_id", [None])[0]
    if user_id is None:
        raise SystemExit("Login failed — check credentials.")
    return user_id


def upload_flight(
    session: requests.Session,
    igc_path: Path,
    flight_type: FlightType,
    user_id: str,
    wing: str,
) -> requests.Response:
    with igc_path.open("rb") as f:
        resp = session.post(
            BASE_URL,
            params={
                "user_id": user_id,
                "a": PageId.UPLOAD_FLIGHT,
                "no_start": "y",
            },
            data={
                "form": "trip_form",
                "class_id": flight_type,
                "brandmodel": wing,
                "cnt": "1",
                "save": "Save",
            },
            files={
                "tracklog": (igc_path.name, f, "application/octet-stream"),
            },
        )
    resp.raise_for_status()
    log.debug(f"Upload response:\n{resp.text}")
    return resp


class HelpFormatter(argparse.ArgumentDefaultsHelpFormatter):
    def _expand_help(self, action):
        if isinstance(action.default, IntEnum):
            original = action.default
            action.default = action.default.name
            result = super()._expand_help(action)
            action.default = original
            return result
        return super()._expand_help(action)


def argparser():
    parser = argparse.ArgumentParser(
        description="Upload an IGC flight log to flightlog.org",
        formatter_class=HelpFormatter,
    )
    parser.add_argument(
        "igc_files",
        nargs="+",
        type=Path,
        metavar="igc_file",
        help="Path(s) to .igc file(s)",
    )
    parser.add_argument(
        "--type",
        type=FlightType.__getitem__,
        default=FlightType.PG,
        choices=FlightType,
        metavar="{" + ", ".join(t.name for t in FlightType) + "}",
        help="Flight type",
    )
    parser.add_argument(
        "--username",
        type=str,
        default=os.environ.get("FLIGHTLOG_USERNAME"),
        help=(
            "Will try to read the username from the FLIGHTLOG_USERNAME env var.\n"
            "If no username is provided, or not found in the env var, the script will prompt "
            "for the username interactively."
        ),
    )
    parser.add_argument(
        "--password",
        type=str,
        default=os.environ.get("FLIGHTLOG_PASSWORD"),
        help=(
            "Will try to read the password from the FLIGHTLOG_PASSWORD env var.\n"
            "If no password is provided, or not found in the env var, the script will prompt "
            "for the password interactively."
        ),
    )
    parser.add_argument(
        "--wing",
        type=str,
        required=True,
        help="Brand and model of the wing (e.g., 'Ozone Buzz Z6')",
    )
    parser.add_argument(
        "-v",
        "--verbose",
        action="store_true",
    )

    return parser


def main() -> None:
    parser = argparser()
    args = parser.parse_args()

    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(message)s",
    )

    igc_files = []
    for path in args.igc_files:
        if path.is_dir():
            files_in_dir = list(path.glob("*.igc"))
            log.info(f"Found {len(files_in_dir)} .igc files in directory: {path}")
            for igc_file in files_in_dir:
                log.info(f"  {igc_file.name}")

            answer = input(
                f"Do you want to upload all {len(files_in_dir)} files? [y/N]: "
            )
            if answer.lower() != "y":
                log.info("Skipping directory.")
                continue
            igc_files.extend(sorted(files_in_dir))
        elif path.is_file():
            igc_files.append(path)
        else:
            sys.exit(f"Error: not a file or directory: {path}")

    if not igc_files:
        sys.exit("Error: no .igc files found.")

    username = args.username or input("Username: ")
    password = args.password or input("Password: ")

    session = requests.Session()
    session.headers["User-Agent"] = (
        "Mozilla/5.0 (X11; Linux x86_64; rv:128.0) Gecko/20100101 Firefox/128.0"
    )

    log.info("Logging in...")
    user_id = login(session, username, password)
    log.info(f"Logged in as user_id={user_id}.")

    for i, igc_file in enumerate(igc_files, start=1):
        log.info(
            f"[{i}/{len(igc_files)}] Uploading {igc_file} (type: {args.type.name}, wing: {args.wing})... "
        )
        resp = upload_flight(session, igc_file, args.type, user_id, args.wing)
        if "error" in resp.text.lower():
            log.warning(f"Upload may have failed for {igc_file}.")
        else:
            log.info(f"Uploaded successfully: {resp.url}")


if __name__ == "__main__":
    main()
