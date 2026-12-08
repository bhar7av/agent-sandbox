"""Real container tests. Skipped when Docker or the image is missing."""
import shutil
import subprocess

import pytest

from app.agent import check
from app.sandbox import IMAGE, MAX_OUTPUT, DockerRunner

ready = shutil.which("docker") and subprocess.run(
    ["docker", "image", "inspect", IMAGE], capture_output=True
).returncode == 0
pytestmark = pytest.mark.skipif(not ready, reason="Docker image not available")

runner = DockerRunner(timeout=8)


def test_runs_code():
    assert runner.run("print(2 + 2)").stdout.strip() == "4"


def test_infinite_loop_is_killed():
    assert DockerRunner(timeout=3).run("while True: pass").timed_out


def test_memory_hog_fails():
    assert not runner.run("x = bytearray(500 * 1024 * 1024)").ok


def test_network_is_blocked():
    assert not runner.run("import socket; socket.create_connection(('1.1.1.1', 53), 2)").ok


def test_filesystem_is_read_only():
    assert not runner.run("open('/evil', 'w').write('x')").ok


def test_output_is_capped():
    assert len(runner.run("print('a' * 10**6)").stdout) <= MAX_OUTPUT


def test_early_exit_is_caught():
    assert not check("import sys; sys.exit(0)", "assert False", runner).ok
