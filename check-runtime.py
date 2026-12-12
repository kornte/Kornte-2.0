#!/usr/bin/env python3
"""Check core Python dependencies for the Kornte source tree."""
import argparse
import importlib.util
import sys
from pathlib import Path

parser = argparse.ArgumentParser()
parser.add_argument('--strict', action='store_true', help='exit nonzero for missing core dependencies')
args = parser.parse_args()
root = Path(__file__).resolve().parent
checks = ('kornte', 'babel', 'dateutil', 'gevent', 'lxml', 'PIL', 'psycopg2',
          'requests', 'werkzeug', 'sass', 'passlib', 'reportlab', 'num2words')
missing = [name for name in checks if importlib.util.find_spec(name) is None]
print('Python:', sys.version.split()[0])
print('Source:', root)
print('Missing core dependencies:', ', '.join(missing) if missing else 'none')
print('PostgreSQL, native packages, credentials and external integrations require separate checks.')
sys.exit(1 if args.strict and missing else 0)
