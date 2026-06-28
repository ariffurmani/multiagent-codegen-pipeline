"""
Test Runner / Validator.

Writes the generated code and tests to a temp directory and executes
them with pytest, capturing pass/fail plus the raw output so it can be
fed straight back into the Code Agent's retry loop.

Generated code is treated as untrusted. Before exec, this module:
  - caps CPU time, memory, and process count on the subprocess (so a
    runaway or malicious script can't exhaust the host or fork-bomb it)
  - drops a conftest.py into the temp dir that blocks outbound socket
    calls for that test run, so generated code can't be used to make
    network requests (exfiltration, hitting internal services, etc.)

This is a meaningful, fast mitigation - not a real sandbox. It still
shares the host filesystem and kernel with everything else running on
this machine. Before this is exposed beyond your own laptop, graduate
to running the subprocess inside a locked-down container instead (see
README "Hardening beyond this" section).
"""

import os
import subprocess
import tempfile
from typing import Tuple

from utils import get_logger

log = get_logger("runner")

try:
    import resource
    _RESOURCE_LIMITS_SUPPORTED = True
except ImportError:  # `resource` is Unix-only; this becomes a no-op on Windows
    _RESOURCE_LIMITS_SUPPORTED = False

MAX_CPU_SECONDS = 10
MAX_MEMORY_BYTES = 512 * 1024 * 1024  # 512MB
MAX_PROCESSES = 10

# Auto-loaded by pytest for this run only. Blocks outbound socket calls so
# generated code can't be used to exfiltrate data or reach internal services.
_CONFTEST_CONTENT = '''
import socket

def _blocked(*args, **kwargs):
    raise RuntimeError("Network access is disabled while running generated code.")

socket.socket = _blocked
socket.create_connection = _blocked
'''


def _limit_resources() -> None:
    """preexec_fn: runs in the forked child, immediately before pytest execs.
    Caps CPU time, address space, and process count to contain a runaway or
    malicious generated script. Unix-only; skipped entirely on Windows."""
    resource.setrlimit(resource.RLIMIT_CPU, (MAX_CPU_SECONDS, MAX_CPU_SECONDS))
    resource.setrlimit(resource.RLIMIT_AS, (MAX_MEMORY_BYTES, MAX_MEMORY_BYTES))
    resource.setrlimit(resource.RLIMIT_NPROC, (MAX_PROCESSES, MAX_PROCESSES))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))  # no core dumps


def run_tests(code: str, tests: str) -> Tuple[bool, str]:
    with tempfile.TemporaryDirectory() as tmp_dir:
        code_path = os.path.join(tmp_dir, "generated_code.py")
        test_path = os.path.join(tmp_dir, "test_generated_code.py")
        conftest_path = os.path.join(tmp_dir, "conftest.py")

        with open(code_path, "w") as f:
            f.write(code)
        with open(test_path, "w") as f:
            f.write(tests)
        with open(conftest_path, "w") as f:
            f.write(_CONFTEST_CONTENT)

        log.debug("Wrote code (%d chars) and tests (%d chars) to %s",
                  len(code), len(tests), tmp_dir)
        log.info(
            "Running pytest (timeout=15s, cpu<=%ds, mem<=%dMB, nproc<=%d, network=blocked) ...",
            MAX_CPU_SECONDS, MAX_MEMORY_BYTES // (1024 * 1024), MAX_PROCESSES,
        )

        try:
            result = subprocess.run(
                ["pytest", test_path, "-q", "--tb=short"],
                cwd=tmp_dir,
                capture_output=True,
                text=True,
                timeout=15,
                preexec_fn=_limit_resources if _RESOURCE_LIMITS_SUPPORTED else None,
            )
        except subprocess.TimeoutExpired:
            log.warning("pytest timed out after 15s — possible infinite loop in generated code")
            return False, (
                "Test run timed out after 15 seconds. "
                "The generated code may contain an infinite loop or blocking call. "
                "Fix any infinite loops or long-running operations."
            )

        passed = result.returncode == 0
        output = result.stdout + result.stderr

        if passed:
            log.info("pytest result: PASSED (returncode=0)")
        else:
            log.warning("pytest result: FAILED (returncode=%d)", result.returncode)
            log.debug("pytest output:\n%s", output.strip())

        return passed, output
