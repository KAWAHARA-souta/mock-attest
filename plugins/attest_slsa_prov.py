# -*- coding: utf-8 -*-

from __future__ import annotations

import os
from google.protobuf.json_format import MessageToJson
from typing import TYPE_CHECKING

from mockbuild.trace_decorator import getLog, traceLog
from in_toto_attestation.v1.statement import Statement
from in_toto_attestation.v1.resource_descriptor import ResourceDescriptor

from mock_attest.statement_builder import collect_subjects, pick_srpm_name

if TYPE_CHECKING:
    from mockbuild.buildroot import Buildroot
    from mockbuild.plugin import Plugins

requires_api_version = "1.1"
run_in_bootstrap = False


def init(plugins: Plugins, conf: dict, buildroot: Buildroot):
    SlsaProvenance(plugins, conf, buildroot)


class SlsaProvenance(object):
    buildroot: Buildroot
    subject: list[ResourceDescriptor]

    def __init__(self, plugins: Plugins, conf: dict, buildroot: Buildroot):
        self.buildroot = buildroot
        self.subject: list[ResourceDescriptor] = []
        # plugins.add_hook("preinit", self._preinit_hook)
        plugins.add_hook("prebuild", self._prebuild_hook)
        plugins.add_hook("postbuild", self._postbuild_hook)

    def _prebuild_hook(self):
        pass
        # originals_dir = self.buildroot.make_chroot_path(self.buildroot.builddir, "originals")
        # self.materials = []
        # for fname in os.listdir(originals_dir):
        #     path = os.path.join(originals_dir, fname)
        #     with open(path, "rb") as f:
        #         digest = hashlib.sha256(f.read()).hexdigest()
        #     self.materials.append(
        #         ResourceDescriptor(
        #             name=fname,
        #             digest={"sha256": digest},
        #             annotations={"role": "source"},
        #         )
        #     )

    def _postbuild_hook(self):
        # final_rpm_list is still None when postbuild fires from the srpm-only
        # buildsrpm phase (--spec+--sources / --buildsrpm). We don't currently
        # produce an attestation for that step, only for the binary build.
        if self.buildroot.final_rpm_list is None:
            return

        getLog().info("attest_slsa_prov: postbuild hook fired")

        self.subject = collect_subjects(self.buildroot)

        predicate = {
            "buildDefinition": {
                "buildType": "",
                "externalParameters": {
                    "mockRoot": self.buildroot.root_name,
                },
            },
            "runDetails": {
                "builder": {
                    "id": "",
                },
            },
        }

        statement = Statement(
            subjects=[s.pb for s in self.subject],
            predicate_type="https://slsa.dev/provenance/v1",
            predicate=predicate,
        )
        statement.validate()

        statement_json = MessageToJson(statement.pb)
        srpm_name = pick_srpm_name(self.buildroot.final_rpm_list)
        out_name = f"{srpm_name}.slsa-provenance.statement.json" if srpm_name else "slsa-provenance.statement.json"
        out_path = os.path.join(self.buildroot.resultdir, out_name)
        # out_path = os.path.join(self.buildroot.resultdir, "slsa-provenance.statement.json")
        with open(out_path, "w") as f:
            f.write(statement_json)
        getLog().info("attest_slsa_prov: wrote %s", out_path)

