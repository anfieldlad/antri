"""Keep the computer from going to sleep while antri runs unattended."""

from __future__ import annotations

import contextlib
import logging
import os
import shutil
import subprocess
import sys
from collections.abc import Iterator

log = logging.getLogger(__name__)


@contextlib.contextmanager
def keep_awake() -> Iterator[None]:
    """Hold off idle sleep for as long as the block runs.

    Uses ``caffeinate`` on macOS. Elsewhere this does nothing, and the user has to
    change the power settings themselves. Closing a laptop lid still sleeps it.
    """
    path = shutil.which("caffeinate") if sys.platform == "darwin" else None
    if path is None:
        log.info("Make sure this computer will not go to sleep while antri runs.")
        yield
        return

    # -w ties caffeinate to this process, so it also ends if antri is killed.
    process = subprocess.Popen(
        [path, "-i", "-w", str(os.getpid())],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    log.info("Keeping the computer awake until antri exits. Keep the lid open.")
    try:
        yield
    finally:
        process.terminate()
