#!/usr/bin/env python3

import argparse
import re
from collections import Counter


def analyze_log(file_path):
    ip_counts = Counter()
    page_counts = Counter()
    status_counts = Counter()

    total_requests = 0
    invalid_lines = 0

    log_pattern = re.compile(
        r'^(\S+) \S+ \S+ \[[^\]]+\] '
        r'"\S+ (\S+) HTTP/[\d.]+" (\d{3})'
    )

    try:
        with open(file_path, "r", encoding="utf-8",
                  errors="replace") as log_file:

            for line in log_file:
                match = log_pattern.match(line)

                if not match:
                    invalid_lines += 1
                    continue

                ip, page, status = match.groups()

                total_requests += 1
                ip_counts[ip] += 1
                page_counts[page.split("?")[0]] += 1
                status_counts[status] += 1

    except OSError as error:
        print(f"Error reading log file: {error}")
        return 1

    print("\n========== WEB SERVER LOG REPORT ==========")
    print(f"Total Requests   : {total_requests}")
    print(f"404 Errors       : {status_counts['404']}")
    print(f"Server Errors    : {sum(v for k, v in status_counts.items() if k.startswith('5'))}")
    print(f"Invalid Lines    : {invalid_lines}")

    print("\nHTTP Status Codes")
    for status, count in sorted(status_counts.items()):
        print(f"  {status}: {count}")

    print("\nTop 5 Requested Pages")
    for page, count in page_counts.most_common(5):
        print(f"  {page}: {count}")

    print("\nTop 5 Client IP Addresses")
    for ip, count in ip_counts.most_common(5):
        print(f"  {ip}: {count}")

    print("===========================================\n")
    return 0


def main():
    parser = argparse.ArgumentParser(
        description="Analyze Apache and Nginx access logs"
    )

    parser.add_argument(
        "logfile",
        help="Path to the web server access log"
    )

    args = parser.parse_args()
    return analyze_log(args.logfile)


if __name__ == "__main__":
    raise SystemExit(main())
