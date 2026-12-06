from __future__ import annotations

import hashlib
import os
import sys
from typing import TYPE_CHECKING

from in_toto_attestation.v1.resource_descriptor import ResourceDescriptor


if TYPE_CHECKING:
    from mockbuild.buildroot import Buildroot


def collect_subjects(buildroot: Buildroot) -> list[ResourceDescriptor]:
    subjects = []
    for rpm in buildroot.final_rpm_list:
        path = os.path.join(buildroot.resultdir, rpm)
        with open(path, "rb") as f:
            digest = hashlib.sha256(f.read()).hexdigest()
            # digest = hashlib.file_digest(f, "sha256")

        sub = ResourceDescriptor(
            name = rpm,
            uri = "",
            digest = {"sha256": digest},
            # content: bytes = b"",
            # download_location: str = "",
            # media_type: str = "",
            # annotations: dict | None = None, 
        )
        subjects.append(sub)
    return subjects


def get_buildroot_lock(buildroot: Buildroot) -> ResourceDescriptor | None:
    path = os.path.join(buildroot.resultdir, "buildroot_lock.json")
    if not os.path.isfile(path):
        return None
    with open(path, "rb") as f:
        digest = hashlib.sha256(f.read()).hexdigest()
    return ResourceDescriptor(name="buildroot_lock.json", digest={"sha256": digest})


def pick_srpm_name(final_rpm_list: list[str]) -> str | None:
    srpm_entries = [name for name in final_rpm_list if name.endswith(".src.rpm")]
    if len(srpm_entries) != 1:
        return None
    return srpm_entries[0].removesuffix(".src.rpm")


def get_hermetic_lockfile() -> ResourceDescriptor | None:
    argv = sys.argv
    for i, arg in enumerate(argv):
        if arg == "--hermetic-build" and i + 1 < len(argv):
            path = argv[i + 1]
            break
    else:
        return None

    if not os.path.isfile(path):
        return None
    with open(path, "rb") as f:
        digest = hashlib.sha256(f.read()).hexdigest()
        return ResourceDescriptor(
            name="buildroot_lock.json",
            digest={"sha256": digest},
            annotations={"role": "lockfile"},
        )

