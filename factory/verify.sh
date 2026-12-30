#!/usr/bin/env bash
set -euo pipefail

export SDKROOT="/Library/Developer/CommandLineTools/SDKs/MacOSX26.5.sdk"

cd "${FACTORY_WORKSPACE:-$(dirname "$0")/../workspace}"
make clean > /dev/null 2>&1 || true
make test
