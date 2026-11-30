#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p build
wayland-scanner client-header native/ext-data-control-v1.xml build/data-control.h
wayland-scanner private-code native/ext-data-control-v1.xml build/data-control.c
cc -c build/data-control.c -o build/data-control.o $(pkg-config --cflags wayland-client)
g++ -std=c++17 -O2 -Wall -Wextra -Ibuild native/clipboard.cpp build/data-control.o $(pkg-config --cflags --libs wayland-client) -o build/pasto-clipboard
