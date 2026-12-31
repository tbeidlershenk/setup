#!/bin/sh
# Runs verify_install.py as an ordinary sudo user in a clean, disposable container.
# Usage: tests/verify_in_container.sh <image> [module ...]     e.g. ubuntu:24.04 or debian:13
set -eu
image=$1
shift
repo=$(cd "$(dirname "$0")/.." && pwd)
docker run --rm -e GITHUB_TOKEN -v "$repo:/repo:ro" "$image" sh -euc '
  apt-get update -q >/dev/null
  apt-get install -qy sudo git python3 ca-certificates >/dev/null
  useradd -m -s /bin/bash tester
  echo "tester ALL=(ALL) NOPASSWD:ALL" >/etc/sudoers.d/tester
  cp -r /repo /home/tester/checkout
  chown -R tester /home/tester/checkout
  exec runuser -u tester -- env HOME=/home/tester SHELL=/bin/bash python3 /home/tester/checkout/tests/verify_install.py "$@"
' sh "$@"
