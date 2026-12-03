import base64
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import installer


class InstallerTests(unittest.TestCase):
    def template(self, version="2.0.0"):
        return {"id": "template-test", "display-name": "oke-rm",
                "lifecycle-state": "ACTIVE", "freeform-tags": {
                    "installer": installer.INSTALLER, "asset": "oke-rm",
                    "template_type": "unified", "release_version": version}}

    def test_existing_match_is_skipped(self):
        template = self.template()
        self.assertEqual(installer.existing_template([template], "oke-rm", "2.0.0"), template)

    def test_oci_template_collection_is_unwrapped(self):
        template = self.template()
        items = installer.template_items({"data": {"items": [template]}})
        self.assertEqual(installer.existing_template(items, "oke-rm", "2.0.0"), template)

    def test_empty_collection_is_supported(self):
        self.assertEqual(installer.template_items({"data": {"items": []}}), [])

    def test_flat_oci_list_response_is_supported(self):
        self.assertEqual(installer.template_items({"data": [self.template()]}), [self.template()])

    def test_malformed_collection_fails_closed(self):
        for response in ({"data": {}}, {"data": {"items": ["not-a-template"]}}, {"data": None}):
            with self.subTest(response=response), self.assertRaises(ValueError):
                installer.template_items(response)

    def test_different_version_is_not_overwritten(self):
        with self.assertRaises(ValueError):
            installer.existing_template([self.template()], "oke-rm", "2.1.0")

    def test_unowned_template_is_not_overwritten(self):
        template = self.template()
        template["freeform-tags"] = {}
        with self.assertRaises(ValueError):
            installer.existing_template([template], "oke-rm", "2.0.0")

    def test_ambiguous_names_are_rejected(self):
        with self.assertRaises(ValueError):
            installer.existing_template([self.template(), self.template()], "oke-rm", "2.0.0")

    def test_missing_template_is_created_later(self):
        self.assertIsNone(installer.existing_template([], "oke-rm", "2.0.0"))

    def release(self, tag="oke-rm-2.0.0", filenames=("oke-rm.zip",), **flags):
        url = f"https://github.com/{installer.SOURCE}/releases"
        return dict(tag_name=tag, html_url=f"{url}/tag/{tag}",
                    assets=[{"name": name, "browser_download_url": f"{url}/download/{tag}/{name}"}
                            for name in filenames],
                    **({"draft": False, "prerelease": False} | flags))

    def test_latest_release_requires_a_published_unified_archive(self):
        releases = [
            self.release("other-3.0.0"),
            self.release("oke-rm-2.2.0", draft=True),
            self.release("oke-rm-2.1.0", prerelease=True),
            self.release("oke-rm-1.5.1", ("infra.zip", "oke.zip")),
            self.release(),
        ]
        with patch.object(installer, "request_json", return_value=releases):
            self.assertEqual(installer.latest_release(), releases[-1])

    def test_split_release_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "unified"):
            installer.archive_url(self.release("oke-rm-1.5.1", ("infra.zip", "oke.zip")))

    def test_asset_must_come_from_the_selected_release(self):
        release = self.release()
        release["assets"][0]["browser_download_url"] = "https://example.com/oke-rm.zip"
        with self.assertRaisesRegex(ValueError, "Unexpected release asset URL"):
            installer.archive_url(release)

    def test_create_passes_base64_contents_in_json_file(self):
        with tempfile.TemporaryDirectory() as directory:
            archive = Path(directory) / "oke-rm.zip"
            content = b"PK\x03\x04binary-zip-content\x00\xff"
            archive.write_bytes(content)

            def check_request(*args):
                self.assertEqual(args[:3], ("resource-manager", "template", "create"))
                self.assertNotIn("--config-source", args)
                self.assertEqual(args[args.index("--region") + 1], "eu-frankfurt-1")
                path = args[args.index("--from-json") + 1].removeprefix("file://")
                payload = json.loads(Path(path).read_text())
                self.assertEqual(base64.b64decode(payload["configSource"], validate=True), content)
                self.assertEqual(payload["compartmentId"], "ocid1.tenancy.oc1..test")
                self.assertEqual(payload["displayName"], "oke-rm")
                self.assertEqual(payload["freeformTags"]["release_version"], "2.0.0")
                self.assertIn("2.0.0", payload["description"])
                return {"data": {"id": "template-created"}}

            with patch.object(installer, "oci", side_effect=check_request):
                result = installer.create_template(archive, "ocid1.tenancy.oc1..test",
                                                   "eu-frankfurt-1", "oke-rm",
                                                   "2.0.0", "https://example.com/release")
                self.assertEqual(result["data"]["id"], "template-created")

    def test_cancel_does_not_create_anything(self):
        release = self.release()
        answers = ["eu-amsterdam-1", "ocid1.tenancy.oc1..test", "2.0.0", "oke-rm", "no"]
        with patch("sys.argv", ["installer.py"]), patch.object(installer, "defaults", return_value=("", "")), \
                patch.object(installer, "prompt", side_effect=answers), \
                patch.object(installer, "latest_release", return_value=release), \
                patch.object(installer.shutil, "which", return_value="oci"), \
                patch.object(installer, "oci", return_value={"data": {"items": []}}) as cli:
            installer.main()
            self.assertEqual(cli.call_count, 1)
            self.assertEqual(cli.call_args.args[:3], ("resource-manager", "template", "list"))

    def test_unified_install_and_dry_run(self):
        from io import BytesIO
        from zipfile import ZipFile

        buf = BytesIO()
        with ZipFile(buf, "w") as archive:
            archive.writestr("main.tf", "")
            archive.writestr("schema.yaml", "")
        for dry_run in (False, True):
            with self.subTest(dry_run=dry_run):
                args = ["installer.py"] + (["--dry-run"] if dry_run else [])
                answers = ["eu-amsterdam-1", "ocid1.tenancy.oc1..test", "2.0.0", "oke-rm"]
                if not dry_run:
                    answers.append("yes")
                with patch("sys.argv", args), patch.object(installer, "defaults", return_value=("", "")), \
                        patch.object(installer, "prompt", side_effect=answers), \
                        patch.object(installer, "latest_release", return_value=self.release()), \
                        patch.object(installer.shutil, "which", return_value="oci"), \
                        patch.object(installer, "oci", return_value={"data": {"items": []}}), \
                        patch.object(installer.urllib.request, "urlopen", return_value=BytesIO(buf.getvalue())), \
                        patch.object(installer, "create_template", return_value={"data": {"id": "test"}}) as create:
                    installer.main()
                self.assertEqual(create.call_count, 0 if dry_run else 1)
                if not dry_run:
                    self.assertEqual(create.call_args.args[0].name, "oke-rm.zip")
                    self.assertEqual(create.call_args.args[3:5], ("oke-rm", "2.0.0"))


if __name__ == "__main__":
    unittest.main()
