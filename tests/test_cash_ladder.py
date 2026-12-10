import os
from pathlib import Path
import subprocess

import pytest


def test_cash_ladder(tmp_path):
    project = Path(__file__).resolve().parents[1] / "projects" / "cash-ladder"
    java_home = os.environ.get("JAVA_HOME_17_X64")
    java = str(Path(java_home) / "bin" / "java") if java_home else "java"
    javac = str(Path(java_home) / "bin" / "javac") if java_home else "javac"
    if not os.environ.get("CI"):
        try:
            subprocess.run([javac, "-version"], check=True, capture_output=True)
        except (OSError, subprocess.CalledProcessError):
            pytest.skip("Install a JDK to run the Java portfolio checks")
    subprocess.run([javac, "--release", "17", "-d", str(tmp_path), "CashLadder.java",
                    "CashLadderTest.java"], cwd=project, check=True)
    subprocess.run([java, "-cp", str(tmp_path), "CashLadderTest"], cwd=project, check=True)
    result = subprocess.run([java, "-cp", str(tmp_path), "CashLadder", "2026-12-10", "opening.csv", "flows.csv"],
                            cwd=project, check=True, capture_output=True, text=True)
    assert "First confirmed gap: USD 3000.00 on 2026-12-10" in result.stdout
