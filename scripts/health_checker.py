#!/usr/bin/env python3

import argparse
import ssl
import time
from datetime import datetime
from http.client import HTTPException
from urllib.error import HTTPError, URLError
from urllib.request import urlopen


def check_health(url, timeout, ca_cert=None):
    start_time = time.monotonic()
    timestamp = datetime.now().astimezone().isoformat(
        timespec="seconds"
    )

    try:
        context = ssl.create_default_context(cafile=ca_cert)

        with urlopen(url, timeout=timeout, context=context) as response:
            status_code = response.getcode()
            response_time = time.monotonic() - start_time

            if 200 <= status_code < 300:
                status = "UP"
                exit_code = 0
            else:
                status = "DOWN"
                exit_code = 1

            print(f"Timestamp     : {timestamp}")
            print(f"URL           : {url}")
            print(f"Status        : {status}")
            print(f"HTTP Code     : {status_code}")
            print(f"Response Time : {response_time:.3f}s")

            return exit_code

    except HTTPError as error:
        print(f"Status        : DOWN")
        print(f"HTTP Code     : {error.code}")
        print(f"Reason        : {error.reason}")
        error.close()

    except (URLError, OSError, HTTPException, ValueError) as error:
        print("Status        : DOWN")
        print(f"Reason        : {error}")

    return 1


def main():
    parser = argparse.ArgumentParser(
        description="Check application availability using HTTP status codes"
    )

    parser.add_argument(
        "url",
        help="Application URL to monitor"
    )

    parser.add_argument(
        "--timeout",
        type=int,
        default=5,
        help="Connection timeout in seconds"
    )

    parser.add_argument(
        "--ca-cert",
        help="Path to a trusted CA certificate"
    )

    args = parser.parse_args()

    if not args.url.lower().startswith(("http://", "https://")):
        parser.error("URL must start with http:// or https://")

    if args.timeout <= 0:
        parser.error("Timeout must be greater than zero")

    return check_health(args.url, args.timeout, args.ca_cert)


if __name__ == "__main__":
    raise SystemExit(main())
