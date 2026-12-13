#!/usr/bin/env python3
# SPDX-License-Identifier: MIT OR Apache-2.0
"""Fail closed if any host test escapes its simulated native/process boundary."""
import ctypes
import os
from pathlib import Path
import subprocess
import sys
import unittest
from unittest import mock

sys.path.insert(0,str(Path(__file__).resolve().parent))
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
import run_experiment
# Tests describe the macOS path unless they switch WINDOWS on themselves with
# a fake Win32 layer (test_experiment_windows.py), or LINUX with a fake /proc
# and X11 layer (test_experiment_linux.py), on every host.
# No test writes the harness's own-input ledger under build/; the tests of the
# ledger give it a temporary file of their own.
with mock.patch.object(run_experiment,"OWN_INPUT_LEDGER",None), \
     mock.patch.object(run_experiment,"WINDOWS",False), \
     mock.patch.object(run_experiment,"LINUX",False), \
     mock.patch.object(ctypes,"WinDLL",side_effect=AssertionError("unmocked Win32 library in test"),create=True), \
     mock.patch.object(ctypes,"CDLL",side_effect=AssertionError("unmocked native library in test")), \
     mock.patch.object(subprocess,"run",side_effect=AssertionError("unmocked subprocess/osascript in test")), \
     mock.patch.object(subprocess,"check_output",side_effect=AssertionError("unmocked subprocess/ioreg in test")), \
     mock.patch.object(subprocess,"Popen",side_effect=AssertionError("unmocked launch in test")), \
     mock.patch.object(os,"kill",side_effect=AssertionError("unmocked signal in test")):
    suite=unittest.defaultTestLoader.discover(str(Path(__file__).resolve().parent),pattern="test_experiment*.py")
    result=unittest.TextTestRunner(verbosity=1).run(suite)
raise SystemExit(0 if result.wasSuccessful() else 1)
