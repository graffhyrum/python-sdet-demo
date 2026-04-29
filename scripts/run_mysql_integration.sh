#!/usr/bin/env bash
set -euo pipefail

export RUN_MYSQL_INTEGRATION=1
python -m unittest tests.integration.test_mysql_integration -v
