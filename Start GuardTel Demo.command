#!/bin/zsh
set -eu
cd -- "${0:A:h}"
if ! python3 -B scripts/start_research_demo.py; then
  print "The demo could not start. See the message above."
  read -r "reply?Press Return to close this window."
  exit 1
fi
print "The demo keeps running after this window closes."
