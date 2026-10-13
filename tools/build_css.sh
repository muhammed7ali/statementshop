#!/bin/sh
# Rebuilds static/css/app.css from the templates. Only needed after you change Tailwind classes.
# First download the Tailwind standalone CLI (v3.4.x) for your OS from
#   https://github.com/tailwindlabs/tailwindcss/releases/tag/v3.4.17
# and save it as tools/tailwindcss (Linux/Mac) or tools/tailwindcss.exe (Windows).
cd "$(dirname "$0")/.."
./tools/tailwindcss -c tailwind.config.js -i static/src/input.css -o static/css/app.css --minify
