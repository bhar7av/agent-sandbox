"""Run untrusted Python inside a locked-down, throwaway Docker container."""
import os
import secrets
import subprocess
import threading
from dataclasses import dataclass

IMAGE = os.getenv("SANDBOX_IMAGE", "python:3.12-slim")
MAX_OUTPUT = 10_000  # bytes kept per stream, so a print loop cannot fill host memory


@dataclass
class Result:
    exit_code: int
    stdout: str
    stderr: str
    timed_out: bool = False

    @property
    def ok(self) -> bool:
        return self.exit_code == 0 and not self.timed_out


def _drain(stream, buf: bytearray) -> None:
    """Keep reading so the child never blocks, but store only the first MAX_OUTPUT bytes."""
    while chunk := stream.read(4096):
        buf.extend(chunk[: MAX_OUTPUT - len(buf)])


class DockerRunner:
    def __init__(self, timeout: float = 5.0, image: str = IMAGE):
        self.timeout = timeout
        self.image = image

    def command(self, name: str) -> list[str]:
        return [
            "docker", "run", "--rm", "-i", "--name", name, "--pull", "never",
            "--network", "none",
            "--memory", "128m", "--memory-swap", "128m",
            "--cpus", "0.5",
            "--pids-limit", "64",
            "--read-only", "--tmpfs", "/tmp:size=16m",
            "--cap-drop", "ALL",
            "--security-opt", "no-new-privileges",
            "--user", "65534:65534",
            self.image, "python3", "-I", "-",
        ]

    def run(self, code: str) -> Result:
        name = f"sbx-{secrets.token_hex(8)}"
        proc = subprocess.Popen(
            self.command(name),
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        )
        out, err = bytearray(), bytearray()
        readers = [
            threading.Thread(target=_drain, args=(proc.stdout, out), daemon=True),
            threading.Thread(target=_drain, args=(proc.stderr, err), daemon=True),
        ]
        for t in readers:
            t.start()

        def feed() -> None:
            try:
                proc.stdin.write(code.encode())
                proc.stdin.close()
            except BrokenPipeError:
                pass

        threading.Thread(target=feed, daemon=True).start()

        timed_out = False
        try:
            proc.wait(timeout=self.timeout)
        except subprocess.TimeoutExpired:
            timed_out = True
            # Killing the CLI alone would leave the container running.
            subprocess.run(["docker", "kill", name], capture_output=True)
            proc.kill()
            proc.wait()
        for t in readers:
            t.join(timeout=2)

        return Result(
            proc.returncode,
            out.decode(errors="replace"),
            err.decode(errors="replace"),
            timed_out,
        )
