#!/bin/sh
# check_rules.sh - prints the firewall rules file
cat rules.txt 2>/dev/null || echo "no rules.txt yet"
