#!/bin/sh
# Mac / Linux：./run_web.sh   （可先 export ANTHROPIC_API_KEY=sk-ant-…）
cd "$(dirname "$0")" && python3 web/server.py
