# -*- coding: utf-8 -*-
import sys
from pathlib import Path

VPP = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(VPP), str(VPP / "tests" / "outils")]
