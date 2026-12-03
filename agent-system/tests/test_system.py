"""Behavioral tests using isolated directories; never execute project programs."""
import copy
import importlib.util
import json
import shutil
import tempfile
import unittest
from pathlib import Path

SOURCE = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("migration_system", SOURCE / "scripts/system.py")
system = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(system)


class SystemTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.system_dir = self.root / "agent-system"
        shutil.copytree(SOURCE, self.system_dir, ignore=shutil.ignore_patterns("__pycache__"))
        self.data = system.manifest(self.system_dir)
        for app in self.data["applications"]:
            folder = self.root / app["path"]
            folder.mkdir()
            (folder / "README.md").write_text(app["name"], encoding="utf-8")
        self.app_path = self.root / self.data["applications"][0]["path"]

    def ref(self, name="original.cbl", content="PROGRAM-ID. EXAMPLE.", locator="PROGRAM-ID. EXAMPLE."):
        path = self.app_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        return {"path": path.relative_to(self.root).as_posix(), "locator": locator, "sha256": system.sha256(path)}

    def feature(self, identifier="FUN-001"):
        return {"id": identifier, "application_id": "APP-001", "name": "Cálculo de interés", "aliases": ["intereses"], "description": "Ejemplo aislado de prueba", "legacy": [self.ref()], "target": [], "specs": [], "tests": [], "depends_on": [], "verification": {"status": "NOT_RUN", "evidence": []}, "gaps": ["Destino pendiente"]}

    def report(self, features):
        return system.catalog_report(self.root, self.data, {"schema_version": "1.0", "features": features})

    def test_full_system_validates_with_empty_catalog(self):
        result = system.validate_system(self.root, self.system_dir)
        self.assertEqual(result["status"], "PASS", result)
        self.assertEqual(result["role_count"], 8)

    def test_missing_role_is_detected(self):
        (self.system_dir / "agents/librarian.md").unlink()
        self.assertEqual(system.validate_system(self.root, self.system_dir)["status"], "FAIL")

    def test_unknown_tool_is_detected(self):
        self.data["roles"][0]["allowed_tools"].append("nonexistent.tool")
        (self.system_dir / "system.json").write_text(json.dumps(self.data), encoding="utf-8")
        self.assertEqual(system.validate_system(self.root, self.system_dir)["status"], "FAIL")

    def test_replacing_canonical_role_is_detected(self):
        self.data["roles"][3]["id"] = "invented-role"
        (self.system_dir / "system.json").write_text(json.dumps(self.data), encoding="utf-8")
        self.assertEqual(system.validate_system(self.root, self.system_dir)["status"], "FAIL")

    def test_result_must_match_assigned_task_and_role(self):
        task = system.read_json(self.system_dir / "templates/task.json")
        result = system.read_json(self.system_dir / "templates/result.json")
        result.update(task_id="UNRELATED", role="dotnet-developer")
        errors = system.validate_handoff(task, result, self.data)
        self.assertTrue(any("task_id no corresponde" in error for error in errors))
        self.assertTrue(any("role no corresponde" in error for error in errors))

    def test_done_without_evidence_is_rejected(self):
        task = system.read_json(self.system_dir / "templates/task.json")
        result = system.read_json(self.system_dir / "templates/result.json")
        result["status"] = "DONE"
        self.assertIn("result: DONE requiere evidencia de cierre", system.validate_handoff(task, result, self.data))

    def test_reference_is_valid_when_hash_and_locator_match(self):
        self.assertEqual(self.report([self.feature()])["status"], "PASS")

    def test_modified_source_marks_reference_stale(self):
        feature = self.feature()
        (self.root / feature["legacy"][0]["path"]).write_text("MODIFIED", encoding="utf-8")
        report = self.report([feature])
        self.assertEqual(report["status"], "FAIL")
        self.assertIn("desactualizada", report["errors"][0])

    def test_missing_reference_is_detected(self):
        feature = self.feature()
        (self.root / feature["legacy"][0]["path"]).unlink()
        self.assertEqual(self.report([feature])["status"], "FAIL")

    def test_missing_locator_is_detected_even_with_current_hash(self):
        feature = self.feature()
        feature["legacy"][0]["locator"] = "DOES-NOT-EXIST"
        self.assertIn("Localizador ausente", self.report([feature])["errors"][0])

    def test_reference_cannot_escape_repository(self):
        feature = self.feature()
        feature["legacy"][0]["path"] = "../escape.cbl"
        self.assertEqual(self.report([feature])["status"], "FAIL")

    def test_reference_cannot_cross_application_boundary(self):
        feature = self.feature()
        other = self.root / self.data["applications"][1]["path"] / "README.md"
        feature["legacy"][0] = {"path": other.relative_to(self.root).as_posix(), "locator": "", "sha256": system.sha256(other)}
        self.assertIn("fuera de la aplicación", self.report([feature])["errors"][0])

    def test_unknown_dependency_is_detected(self):
        feature = self.feature()
        feature["depends_on"] = ["FUN-999"]
        self.assertEqual(self.report([feature])["status"], "FAIL")

    def test_duplicate_functionality_is_detected(self):
        feature = self.feature()
        self.assertEqual(self.report([feature, copy.deepcopy(feature)])["status"], "FAIL")

    def test_pass_requires_target_tests_and_evidence(self):
        feature = self.feature()
        feature["verification"]["status"] = "PASS"
        self.assertEqual(self.report([feature])["status"], "FAIL")

    def test_pass_can_reference_complete_existing_evidence(self):
        feature = self.feature()
        feature["target"] = [self.ref("new.cs", "class Example {}", "class Example")]
        feature["tests"] = [self.ref("case.json", '{"input": 0}', '"input"')]
        feature["verification"] = {"status": "PASS", "evidence": [self.ref("evidence/run.json", '{"status": "PASS"}', "")]}
        self.assertEqual(self.report([feature])["status"], "PASS")

    def test_query_matches_accents_and_transitive_consumers(self):
        first = self.feature()
        second = self.feature("FUN-002")
        third = self.feature("FUN-003")
        second["name"], second["aliases"], second["depends_on"] = "Cobranza", [], ["FUN-001"]
        third["name"], third["aliases"], third["depends_on"] = "Cierre", [], ["FUN-002"]
        catalog = {"features": [first, second, third]}
        result = system.query_catalog(catalog, "calculo de interes", "APP-001")
        self.assertEqual([item["id"] for item in result["matches"]], ["FUN-001"])
        self.assertEqual(result["affected_feature_ids"], ["FUN-001", "FUN-002", "FUN-003"])

    def test_inverse_query_finds_source_path(self):
        feature = self.feature()
        result = system.query_catalog({"features": [feature]}, "original.cbl")
        self.assertEqual(len(result["matches"]), 1)

    def test_query_terminates_with_dependency_cycle(self):
        first, second = self.feature(), self.feature("FUN-002")
        first["depends_on"], second["depends_on"] = ["FUN-002"], ["FUN-001"]
        result = system.query_catalog({"features": [first, second]}, "original.cbl")
        self.assertEqual(len(result["affected_feature_ids"]), 2)

    def test_brief_is_standalone_and_role_scoped(self):
        content = system.make_brief(self.root, "librarian", "APP-001", "Ubicar funcionalidades", self.system_dir)
        self.assertIn("Ubicar funcionalidades", content)
        self.assertIn("contracts/operating-contract.md", content)
        self.assertIn('"catalog.query"', content)
        self.assertNotIn('"dotnet.build"', content)

    def test_initial_analyst_brief_does_not_expose_catalog_rules(self):
        feature = self.feature()
        feature["description"] = "UNIQUE-SOLUTION-SPOILER"
        (self.system_dir / "catalog/features.json").write_text(json.dumps({"schema_version": "1.0", "features": [feature]}), encoding="utf-8")
        content = system.make_brief(self.root, "cobol-analyst", "APP-001", "Analizar código", self.system_dir)
        self.assertNotIn("UNIQUE-SOLUTION-SPOILER", content)
        self.assertIn("Primera extracción", content)
        self.assertNotIn('"id": "catalog.query"', content)
        self.assertIn("No consultar el catálogo", content)

    def test_refinement_brief_allows_catalog_after_initial_extraction(self):
        feature = self.feature()
        feature["description"] = "REFINEMENT-CONTEXT"
        (self.system_dir / "catalog/features.json").write_text(json.dumps({"schema_version": "1.0", "features": [feature]}), encoding="utf-8")
        content = system.make_brief(self.root, "cobol-analyst", "APP-001", "Contrastar análisis congelado", self.system_dir, analysis_pass="refinement")
        self.assertIn("REFINEMENT-CONTEXT", content)
        self.assertIn('"id": "catalog.query"', content)

    def test_unknown_role_and_application_are_rejected(self):
        with self.assertRaises(system.ContractError):
            system.make_brief(self.root, "invented", "APP-001", "x", self.system_dir)
        with self.assertRaises(system.ContractError):
            system.make_brief(self.root, "librarian", "APP-999", "x", self.system_dir)

    def test_outputs_never_overwrite(self):
        output = self.root / "report.json"
        output.write_text("original", encoding="utf-8")
        with self.assertRaises(system.ContractError):
            system.write_new(output, "replacement")
        self.assertEqual(output.read_text(), "original")

    def test_snapshot_omits_build_outputs_secrets_and_own_report(self):
        self.ref("cobol/example.cbl")
        self.ref("bin/compiled.exe", "BINARY", "")
        self.ref(".env.local", "SYNTHETIC-SECRET", "")
        self.ref("evidence/previous.json", "{}", "")
        output = self.app_path / "evidence/snapshot.json"
        report = system.snapshot(self.root, "APP-001", output, self.system_dir)
        paths = [record["path"] for record in report["files"]]
        self.assertEqual(len(paths), 2)
        self.assertTrue(any(path.endswith("example.cbl") for path in paths))
        self.assertNotIn("SYNTHETIC-SECRET", output.read_text())
        with self.assertRaises(system.ContractError):
            system.snapshot(self.root, "APP-001", output, self.system_dir)

    def test_exact_compare_detects_content_and_line_ending_differences(self):
        first, second = self.root / "a.bin", self.root / "b.bin"
        first.write_bytes(b"123\r\n")
        second.write_bytes(b"123\n")
        result = system.compare_files(first, second)
        self.assertEqual(result["status"], "FAIL")
        self.assertEqual(result["first_difference_offset"], 3)
        second.write_bytes(first.read_bytes())
        self.assertEqual(system.compare_files(first, second)["status"], "PASS")

    def test_compare_detects_length_difference_after_full_chunk(self):
        first, second = self.root / "a.bin", self.root / "b.bin"
        first.write_bytes(b"x" * 65536)
        second.write_bytes(b"x" * 65536 + b"y")
        self.assertEqual(system.compare_files(first, second)["first_difference_offset"], 65536)

    def test_compare_empty_files_and_missing_file(self):
        first, second = self.root / "a.bin", self.root / "b.bin"
        first.touch()
        second.touch()
        self.assertEqual(system.compare_files(first, second)["status"], "PASS")
        second.unlink()
        with self.assertRaises(system.ContractError):
            system.compare_files(first, second)

    def test_absolute_windows_and_posix_paths_are_rejected(self):
        for path in ("C:/outside.txt", "/outside.txt", "..", "a/../../outside.txt", "a\\outside.txt"):
            with self.subTest(path=path), self.assertRaises(system.ContractError):
                system.inside(self.root, path)


if __name__ == "__main__":
    unittest.main()
