# -*- coding: utf-8 -*-

from __future__ import annotations

import hashlib
import os
from google.protobuf.json_format import MessageToDict, MessageToJson
from typing import TYPE_CHECKING

from mockbuild.installed_packages import query_packages, query_packages_location
from mockbuild.trace_decorator import getLog, traceLog
from in_toto_attestation.v1.statement import Statement
from in_toto_attestation.v1.resource_descriptor import ResourceDescriptor

from mock_attest.statement_builder import collect_subjects, get_buildroot_lock, pick_srpm_name, get_hermetic_lockfile

if TYPE_CHECKING:
    from mockbuild.buildroot import Buildroot
    from mockbuild.plugin import Plugins

requires_api_version = "1.1"
run_in_bootstrap = False


def init(plugins: Plugins, conf: dict, buildroot: Buildroot):
    IntotoLink(plugins, conf, buildroot)


class IntotoLink(object):
    buildroot: Buildroot
    materials: list[ResourceDescriptor]
    subject: list[ResourceDescriptor]

    def __init__(self, plugins: Plugins, conf: dict, buildroot: Buildroot):
        self.buildroot = buildroot
        self.materials: list[ResourceDescriptor] = []
        self.subject: list[ResourceDescriptor] = []
        # plugins.add_hook("preinit", self._preinit_hook)
        plugins.add_hook("prebuild", self._prebuild_hook)
        plugins.add_hook("postdeps", self._postdeps_hook)
        plugins.add_hook("postbuild", self._postbuild_hook)


    def _earlyprebuild_hook(self):
        getLog().info("attest_link: earlyprebuild fired!!!")


    def _prebuild_hook(self):
        originals_dir = self.buildroot.make_chroot_path(self.buildroot.builddir, "originals")
        self.materials = []
        for fname in os.listdir(originals_dir):
            path = os.path.join(originals_dir, fname)
            with open(path, "rb") as f:
                digest = hashlib.sha256(f.read()).hexdigest()
            self.materials.append(
                ResourceDescriptor(
                    name=fname,
                    digest={"sha256": digest},
                    annotations={"role": "source"},
                )
            )

        lockfile_material = get_hermetic_lockfile()
        if lockfile_material is not None:
            self.materials.append(lockfile_material)


    def _postdeps_hook(self):
        # def _executor(cmd):
        #     with self.buildroot.uid_manager.elevated_privileges():
        #         out, _ = self.buildroot.doOutChroot(cmd, returnOutput=True, returnStderr=False)
        #         return out
        # chrootpath = self.buildroot.make_chroot_path()
        # fields = ["name", "arch", "version", "release", "epoch", "packagedigestalgos", "packagedigests"]
        # packages = query_packages(fields, chrootpath, _executor)
        # getLog().info("attest_link: packages = %s", packages)

        # OpenPGP (RFC 4880) hash algorithm IDs, reused by RPM's PACKAGEDIGESTALGOS.
        pgp_hash_algo_names = {
            1: "md5",
            2: "sha1",
            3: "ripemd160",
            8: "sha256",
            9: "sha384",
            10: "sha512",
            11: "sha224",
            12: "sha3_256",
            14: "sha3_512",
        }

        chrootpath = self.buildroot.make_chroot_path()

        from_repo_cmd = ["dnf5", f"--installroot={chrootpath}", "repoquery", "--installed", "--qf", "%{name} %{from_repo}\n"]
        from_repo_map = {}
        with self.buildroot.uid_manager.elevated_privileges():
            from_repo_output, _ = self.buildroot.doOutChroot(from_repo_cmd, returnOutput=True, returnStderr=False)
        for line in from_repo_output.splitlines():
            pkg_name, _, repo_name = line.partition(" ")
            from_repo_map[pkg_name] = repo_name

        field_sep = "|/@"
        qf = field_sep.join([
            "%{name}",
            "%{NVRA}",
            "[%{PACKAGEDIGESTALGOS} ]",
            "[%{PACKAGEDIGESTS} ]",
        ]) + "\n"
        cmd = ["rpm", "-qa", "--root", chrootpath, "--qf", qf]
        with self.buildroot.uid_manager.elevated_privileges():
            output, _ = self.buildroot.doOutChroot(cmd, returnOutput=True, returnStderr=False)

        for line in sorted(output.splitlines()):
            name, nvra, algos_raw, digests_raw = line.split(field_sep)
            if name == "gpg-pubkey":
            # if nvra == "gpg-pubkey":
                continue
            algos = algos_raw.strip().split(" ")
            digests = digests_raw.strip().split(" ")

            digest = {}
            for algo_code, hexval in zip(algos, digests):
                algo_name = pgp_hash_algo_names.get(int(algo_code))
                if algo_name:
                    digest[algo_name] = hexval
            if not digest:
                continue

            annotations = {"role": "resolvedDependency"}
            if name in from_repo_map:
                annotations["fromRepo"] = from_repo_map[name]

            self.materials.append(
                ResourceDescriptor(
                    name=f"{nvra}.rpm",
                    digest=digest,
                    annotations=annotations,
                )
            )


    def _postbuild_hook(self):
        # final_rpm_list is still None when postbuild fires from the srpm-only
        # buildsrpm phase (--spec+--sources / --buildsrpm). We don't currently
        # produce an attestation for that step, only for the binary build.
        if self.buildroot.final_rpm_list is None:
            return

        getLog().info("attest_link: postbuild hook fired")

        self.subject = collect_subjects(self.buildroot)
        buildroot_lock = get_buildroot_lock(self.buildroot)

        predicate = {
            "name": "mock-build",
            "command": [],
            "materials": [MessageToDict(m.pb) for m in self.materials],
        }
        if buildroot_lock is not None:
            predicate["byproducts"] = [MessageToDict(buildroot_lock.pb)]


        statement = Statement(
            subjects=[s.pb for s in self.subject],
            predicate_type="https://in-toto.io/attestation/link/v0.3",
            predicate=predicate,
        )
        statement.validate()

        statement_json = MessageToJson(statement.pb)
        srpm_name = pick_srpm_name(self.buildroot.final_rpm_list)
        out_name = f"{srpm_name}.link.statement.json" if srpm_name else "link.statement.json"
        out_path = os.path.join(self.buildroot.resultdir, out_name)
        with open(out_path, "w") as f:
            f.write(statement_json)
        getLog().info("attest_link: wrote %s", out_path)


