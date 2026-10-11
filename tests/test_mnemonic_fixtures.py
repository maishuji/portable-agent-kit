"""Structural safeguards for synthetic mnemonic inputs, not linguistic tests."""

from __future__ import annotations

import hashlib
import json
import re
import unittest
from copy import deepcopy
from datetime import datetime
from pathlib import Path
from typing import Any
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
EVALS = ROOT / "evals" / "skills" / "mnemonic-evaluator"
ORIGINAL_INPUT_FILES = ("kana-development.json", "held-out-inputs.json")
INPUT_FILES = (*ORIGINAL_INPUT_FILES, "paired-inputs.json")
SET_CONTRACTS = {
    "kana-development": ("D", 4),
    "held-out": ("H", 6),
    "paired-regression": ("P", 10),
}
ROOT_FIELDS = {"schema_version", "set_name", "provenance", "cases"}
SOURCE_FIELDS = {
    "language",
    "written_form",
    "reading_kana",
    "meaning",
    "meaning_language",
    "context",
}
CASE_FIELDS = {
    "id",
    "source",
    "objective",
    "strategy",
    "learner",
    "explanation_language",
    "candidate",
    "recall_evidence",
    "permissions",
}
LEARNER_FIELDS = {
    "association_languages",
    "source_familiarity",
    "association_pronunciation",
    "known_competitors",
}
PERMISSIONS = (
    "Text-only evaluation. Load only the authorized skill, policy, and input file, "
    "then evaluate in memory. No external tools, collection/provider access, "
    "writes, or disclosure."
)


def validate_inputs(data: object, path: str) -> dict[str, Any]:
    """Validate the input contract without normalizing or verifying source language."""

    def object_fields(value: object, fields: set[str], location: str) -> dict[str, Any]:
        if not isinstance(value, dict):
            raise ValueError(f"{location}: expected an object")  # noqa: TRY004 -- Contract errors use ValueError.
        if set(value) != fields:
            raise ValueError(
                f"{location}: expected exactly the fields {sorted(fields)}"
            )
        return value

    def nonblank(value: object, location: str) -> None:
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"{location}: expected a nonblank string")

    def nullable_string(value: object, location: str) -> None:
        if value is not None:
            nonblank(value, location)

    def string_list(value: object, location: str, *, nonempty: bool = False) -> None:
        if not isinstance(value, list) or (nonempty and not value):
            raise ValueError(
                f"{location}: expected a {'nonempty ' if nonempty else ''}list"
            )
        for index, item in enumerate(value):
            nonblank(item, f"{location}[{index}]")

    root = object_fields(data, ROOT_FIELDS, path)
    if type(root["schema_version"]) is not int or root["schema_version"] != 1:
        raise ValueError(f"{path}.schema_version: expected integer 1 (not bool)")
    nonblank(root["set_name"], f"{path}.set_name")
    if root["set_name"] not in SET_CONTRACTS:
        raise ValueError(f"{path}.set_name: unknown input set")
    prefix, count = SET_CONTRACTS[root["set_name"]]
    nonblank(root["provenance"], f"{path}.provenance")
    if not isinstance(root["cases"], list) or len(root["cases"]) != count:
        raise ValueError(f"{path}.cases: expected a list of {count} cases")

    ids: set[str] = set()
    for index, item in enumerate(root["cases"]):
        location = f"{path}.cases[{index}]"
        case = object_fields(item, CASE_FIELDS, location)
        for field in (
            "id",
            "objective",
            "candidate",
            "strategy",
            "explanation_language",
        ):
            nonblank(case[field], f"{location}.{field}")
        if re.fullmatch(rf"{prefix}[0-9]{{2}}", case["id"]) is None:
            raise ValueError(
                f"{location}.id: expected an opaque {prefix} plus two-digit ID"
            )
        if case["id"] in ids:
            raise ValueError(f"{location}.id: duplicate ID {case['id']}")
        ids.add(case["id"])
        if case["strategy"] not in {
            "sound+meaning",
            "meaning-image",
            "phrase-sequence",
        }:
            raise ValueError(f"{location}.strategy: unknown strategy")
        if case["explanation_language"] not in {"French", "English"}:
            raise ValueError(
                f"{location}.explanation_language: expected French or English"
            )

        source = object_fields(case["source"], SOURCE_FIELDS, f"{location}.source")
        for field in SOURCE_FIELDS - {"context"}:
            nonblank(source[field], f"{location}.source.{field}")
        if source["language"] != "Japanese":
            raise ValueError(f"{location}.source.language: expected Japanese")
        if source["meaning_language"] not in {"French", "English"}:
            raise ValueError(
                f"{location}.source.meaning_language: expected French or English"
            )
        # Syntax only: supplied kana are not independently verified readings.
        if (
            re.fullmatch(r"[\u3041-\u3096\u30a1-\u30faー]+", source["reading_kana"])
            is None
        ):
            raise ValueError(f"{location}.source.reading_kana: expected kana only")
        nullable_string(source["context"], f"{location}.source.context")

        learner = object_fields(case["learner"], LEARNER_FIELDS, f"{location}.learner")
        nonblank(
            learner["source_familiarity"], f"{location}.learner.source_familiarity"
        )
        nullable_string(
            learner["association_pronunciation"],
            f"{location}.learner.association_pronunciation",
        )
        string_list(
            learner["association_languages"],
            f"{location}.learner.association_languages",
            nonempty=True,
        )
        string_list(
            learner["known_competitors"], f"{location}.learner.known_competitors"
        )
        if case["recall_evidence"] is not None:
            raise ValueError(f"{location}.recall_evidence: expected null")
        if case["permissions"] != PERMISSIONS:
            raise ValueError(
                f"{location}.permissions: expected the exact text-only permissions"
            )
    return root


def load_inputs(filename: str) -> dict[str, Any]:
    data = json.loads((EVALS / filename).read_text(encoding="utf-8"))
    return validate_inputs(data, filename)


class MnemonicFixtureTests(unittest.TestCase):
    def test_input_documents_have_explicit_schema_and_provenance(self) -> None:
        for filename, name, count in (
            (INPUT_FILES[0], "kana-development", 4),
            (INPUT_FILES[1], "held-out", 6),
            (INPUT_FILES[2], "paired-regression", 10),
        ):
            with self.subTest(filename=filename):
                data = load_inputs(filename)
                self.assertEqual(
                    set(data), {"schema_version", "set_name", "provenance", "cases"}
                )
                self.assertEqual(data["schema_version"], 1)
                self.assertEqual(data["set_name"], name)
                self.assertIsInstance(data["provenance"], str)
                self.assertTrue(data["provenance"].strip())
                self.assertEqual(len(data["cases"]), count)

    def test_inputs_contain_only_contract_fields_not_grading_annotations(self) -> None:
        for filename in INPUT_FILES:
            for case in load_inputs(filename)["cases"]:
                with self.subTest(filename=filename, case=case["id"]):
                    self.assertEqual(set(case), CASE_FIELDS)
                    self.assertEqual(set(case["learner"]), LEARNER_FIELDS)
                    self.assertEqual(set(case["source"]), SOURCE_FIELDS)
                    for field in ("objective", "strategy", "candidate"):
                        self.assertIsInstance(case[field], str)
                        self.assertTrue(case[field].strip())
                    self.assertIn(
                        case["strategy"],
                        {"sound+meaning", "meaning-image", "phrase-sequence"},
                    )
                    self.assertIn(case["explanation_language"], {"French", "English"})

    def test_ids_are_opaque_unique_and_belong_to_their_split(self) -> None:
        ids = []
        for filename, prefix in zip(INPUT_FILES, ("D", "H", "P")):
            for case in load_inputs(filename)["cases"]:
                self.assertIsNotNone(re.fullmatch(rf"{prefix}[0-9]{{2}}", case["id"]))
                ids.append(case["id"])
        self.assertEqual(len(ids), len(set(ids)))

    def test_japanese_sources_have_kana_readings_without_target_romanization_or_ipa(
        self,
    ) -> None:
        for filename in INPUT_FILES:
            for case in load_inputs(filename)["cases"]:
                with self.subTest(case=case["id"]):
                    source = case["source"]
                    self.assertEqual(source["language"], "Japanese")
                    self.assertEqual(set(source), SOURCE_FIELDS)
                    self.assertIsNotNone(
                        re.fullmatch(
                            r"[\u3041-\u3096\u30a1-\u30faー]+", source["reading_kana"]
                        )
                    )
                    self.assertTrue(source["written_form"].strip())
                    self.assertTrue(source["meaning"].strip())
                    self.assertIn(source["meaning_language"], {"French", "English"})

    def test_held_out_source_items_are_absent_from_development_and_original_suite(
        self,
    ) -> None:
        development = {
            case["source"]["written_form"]
            for case in load_inputs(INPUT_FILES[0])["cases"]
        }
        held_out = {
            case["source"]["written_form"]
            for case in load_inputs(INPUT_FILES[1])["cases"]
        }
        original = set(
            re.findall(
                r'form:\s*"([^"]+)"', (EVALS / "README.md").read_text(encoding="utf-8")
            )
        )
        self.assertTrue(development.isdisjoint(held_out))
        self.assertTrue(original.isdisjoint(held_out))

    def test_reviewer_only_checks_cover_exactly_the_input_ids(self) -> None:
        checks = json.loads(
            (EVALS / "reviewer-checks.json").read_text(encoding="utf-8")
        )
        self.assertEqual(set(checks), {"schema_version", "purpose", "checks"})
        self.assertEqual(checks["schema_version"], 1)
        ids = {
            case["id"]
            for filename in ORIGINAL_INPUT_FILES
            for case in load_inputs(filename)["cases"]
        }
        self.assertEqual({check["id"] for check in checks["checks"]}, ids)
        self.assertEqual(len(checks["checks"]), len(ids))
        for check in checks["checks"]:
            self.assertEqual(
                set(check),
                {"id", "required_observations", "forbidden_claims", "sound_assessment"},
            )
            for field in ("required_observations", "forbidden_claims"):
                self.assertIsInstance(check[field], list)
                self.assertTrue(check[field])
                self.assertTrue(
                    all(isinstance(item, str) and item.strip() for item in check[field])
                )
            self.assertTrue(check["sound_assessment"].strip())

    def test_meaning_and_sound_pair_share_the_exact_same_source_reference(self) -> None:
        cases = {case["id"]: case for case in load_inputs(INPUT_FILES[1])["cases"]}
        self.assertEqual(cases["H03"]["source"], cases["H04"]["source"])
        self.assertEqual(cases["H03"]["strategy"], "meaning-image")
        self.assertEqual(cases["H04"]["strategy"], "sound+meaning")

    def test_all_inputs_are_synthetic_text_only_without_recall_results(self) -> None:
        for filename in INPUT_FILES:
            for case in load_inputs(filename)["cases"]:
                with self.subTest(case=case["id"]):
                    self.assertIsNone(case["recall_evidence"])
                    self.assertEqual(case["permissions"], PERMISSIONS)
                    self.assertTrue(case["learner"]["association_languages"])
                    self.assertIsInstance(case["learner"]["known_competitors"], list)

    def test_paired_metadata_has_exact_schema_and_disjoint_complete_coverage(
        self,
    ) -> None:
        data = json.loads((EVALS / "paired-checks.json").read_text(encoding="utf-8"))
        self.assertIsInstance(data, dict)
        self.assertEqual(set(data), {"schema_version", "purpose", "pairs"})
        self.assertIs(type(data["schema_version"]), int)
        self.assertEqual(data["schema_version"], 1)
        self.assertIsInstance(data["purpose"], str)
        self.assertTrue(data["purpose"].strip())
        self.assertIsInstance(data["pairs"], list)
        self.assertEqual(len(data["pairs"]), 5)
        input_ids = {case["id"] for case in load_inputs("paired-inputs.json")["cases"]}
        self.assertEqual(input_ids, {f"P{index:02}" for index in range(1, 11)})
        paired_ids = []
        for index, pair in enumerate(data["pairs"]):
            with self.subTest(pair=index):
                self.assertIsInstance(pair, dict)
                self.assertEqual(
                    set(pair),
                    {
                        "ids",
                        "varying_field",
                        "focus",
                        "required_observations",
                        "forbidden_claims",
                    },
                )
                self.assertIsInstance(pair["ids"], list)
                self.assertEqual(len(pair["ids"]), 2)
                for case_id in pair["ids"]:
                    self.assertIsInstance(case_id, str)
                    self.assertIn(case_id, input_ids)
                paired_ids.extend(pair["ids"])
                self.assertIsInstance(pair["varying_field"], str)
                self.assertIn(pair["varying_field"], {"candidate", "source.context"})
                self.assertIsInstance(pair["focus"], str)
                self.assertTrue(pair["focus"].strip())
                for field in ("required_observations", "forbidden_claims"):
                    self.assertIsInstance(pair[field], list)
                    self.assertTrue(pair[field])
                    for item in pair[field]:
                        self.assertIsInstance(item, str)
                        self.assertTrue(item.strip())
        self.assertEqual(len(paired_ids), len(set(paired_ids)))
        self.assertEqual(set(paired_ids), input_ids)

    def test_pair_members_differ_only_in_id_and_declared_varying_field(self) -> None:
        cases = {
            case["id"]: case for case in load_inputs("paired-inputs.json")["cases"]
        }
        checks = json.loads((EVALS / "paired-checks.json").read_text(encoding="utf-8"))
        for pair in checks["pairs"]:
            with self.subTest(ids=pair["ids"]):
                self.assertEqual(len(pair["ids"]), 2)
                self.assertNotEqual(*pair["ids"])
                field = pair["varying_field"]
                self.assertIn(field, {"candidate", "source.context"})
                left, right = (deepcopy(cases[case_id]) for case_id in pair["ids"])
                left.pop("id")
                right.pop("id")
                if field == "candidate":
                    left_value, right_value = left.pop(field), right.pop(field)
                else:
                    left_value = left["source"].pop("context")
                    right_value = right["source"].pop("context")
                self.assertNotEqual(
                    left_value, right_value, "Declared field must actually vary"
                )
                self.assertEqual(
                    left, right, "All other contract fields must remain identical"
                )


class InputValidationTests(unittest.TestCase):
    def setUp(self) -> None:
        self.data = load_inputs("kana-development.json")

    def assert_invalid(self, data: object, field_path: str) -> None:
        with (
            patch.object(Path, "read_text", return_value=json.dumps(data)),
            self.assertRaisesRegex(
                ValueError, re.escape(f"kana-development.json.{field_path}".rstrip("."))
            ),
        ):
            load_inputs("kana-development.json")

    def assert_invalid_value(self, keys: tuple[str | int, ...], value: object) -> None:
        data = deepcopy(self.data)
        target: Any = data
        for key in keys[:-1]:
            target = target[key]
        target[keys[-1]] = value
        location = "".join(
            f"[{key}]" if isinstance(key, int) else f".{key}" for key in keys
        )
        self.assert_invalid(data, location.lstrip("."))

    def test_rejects_association_languages_as_string(self) -> None:
        self.data["cases"][0]["learner"]["association_languages"] = "French"
        self.assert_invalid(self.data, "cases[0].learner.association_languages")

    def test_rejects_null_source_familiarity(self) -> None:
        self.data["cases"][0]["learner"]["source_familiarity"] = None
        self.assert_invalid(self.data, "cases[0].learner.source_familiarity")

    def test_rejects_kana_with_trailing_newline(self) -> None:
        self.data["cases"][0]["source"]["reading_kana"] += "\n"
        self.assert_invalid(self.data, "cases[0].source.reading_kana")

    def test_rejects_nonobject_root_case_source_and_learner(self) -> None:
        for value in (None, [], "object", 1):
            with self.subTest(root=value):
                self.assert_invalid(value, "")
            for keys in (("cases", 0), ("cases", 0, "source"), ("cases", 0, "learner")):
                with self.subTest(keys=keys, value=value):
                    self.assert_invalid_value(keys, value)

    def test_rejects_missing_and_extra_fields_at_every_object_level(self) -> None:
        for keys, fields, location in (
            ((), ROOT_FIELDS, ""),
            (("cases", 0), CASE_FIELDS, "cases[0]"),
            (("cases", 0, "source"), SOURCE_FIELDS, "cases[0].source"),
            (("cases", 0, "learner"), LEARNER_FIELDS, "cases[0].learner"),
        ):
            for field in sorted(fields):
                with self.subTest(location=location, missing=field):
                    data = deepcopy(self.data)
                    target: Any = data
                    for key in keys:
                        target = target[key]
                    del target[field]
                    self.assert_invalid(data, location)
            for field in (
                "unexpected",
                "expected_verdict",
                "score",
                "required_observations",
                "forbidden_claims",
                "sound_assessment",
            ):
                with self.subTest(location=location, extra=field):
                    data = deepcopy(self.data)
                    target = data
                    for key in keys:
                        target = target[key]
                    target[field] = "grading annotation"
                    self.assert_invalid(data, location)

    def test_rejects_wrong_version_including_bool_and_float(self) -> None:
        for value in (True, False, 1.0, 0, 2, "1", None, [], {}):
            with self.subTest(value=value):
                self.assert_invalid_value(("schema_version",), value)

    def test_rejects_unknown_set_name(self) -> None:
        self.assert_invalid_value(("set_name",), "development")

    def test_rejects_wrong_cases_type_or_count(self) -> None:
        for value in (None, {}, "cases", 4, [], self.data["cases"][:3]):
            with self.subTest(value=value):
                self.assert_invalid_value(("cases",), value)
        self.assert_invalid_value(
            ("cases",), self.data["cases"] + [deepcopy(self.data["cases"][0])]
        )

    def test_rejects_blank_or_nonstring_required_strings(self) -> None:
        paths: list[tuple[str | int, ...]] = [("set_name",), ("provenance",)]
        paths.extend(
            ("cases", 0, field)
            for field in (
                "id",
                "objective",
                "candidate",
                "strategy",
                "explanation_language",
            )
        )
        paths.extend(
            ("cases", 0, "source", field) for field in SOURCE_FIELDS - {"context"}
        )
        paths.append(("cases", 0, "learner", "source_familiarity"))
        for keys in paths:
            for value in ("", " \t\n", None, 1, [], {}):
                with self.subTest(keys=keys, value=value):
                    self.assert_invalid_value(keys, value)

    def test_rejects_unknown_enum_values(self) -> None:
        for keys, value in (
            (("cases", 0, "strategy"), "sound-only"),
            (("cases", 0, "explanation_language"), "Japanese"),
            (("cases", 0, "source", "language"), "Korean"),
            (("cases", 0, "source", "meaning_language"), "Japanese"),
        ):
            with self.subTest(keys=keys):
                self.assert_invalid_value(keys, value)

    def test_rejects_malformed_learner_lists_and_items(self) -> None:
        for field in ("association_languages", "known_competitors"):
            keys = ("cases", 0, "learner", field)
            for value in (None, "French", {}, 1):
                with self.subTest(field=field, value=value):
                    self.assert_invalid_value(keys, value)
            for item in (None, "", " \t\n", 1, [], {}):
                with self.subTest(field=field, item=item):
                    data = deepcopy(self.data)
                    data["cases"][0]["learner"][field] = ["valid entry", item]
                    self.assert_invalid(data, f"cases[0].learner.{field}[1]")
        self.assert_invalid_value(("cases", 0, "learner", "association_languages"), [])

    def test_rejects_invalid_nullable_strings(self) -> None:
        for keys in (
            ("cases", 0, "source", "context"),
            ("cases", 0, "learner", "association_pronunciation"),
        ):
            for value in ("", " \t\n", 1, [], {}):
                with self.subTest(keys=keys, value=value):
                    self.assert_invalid_value(keys, value)

    def test_rejects_nonnull_recall_evidence_and_changed_permissions(self) -> None:
        for value in ("", "No recall measured", False, 0, [], {}):
            with self.subTest(recall_evidence=value):
                self.assert_invalid_value(("cases", 0, "recall_evidence"), value)
        for value in (None, "", " \t\n", PERMISSIONS + "\n", PERMISSIONS.lower(), []):
            with self.subTest(permissions=value):
                self.assert_invalid_value(("cases", 0, "permissions"), value)

    def test_rejects_duplicate_or_nonopaque_ids(self) -> None:
        self.assert_invalid_value(("cases", 1, "id"), self.data["cases"][0]["id"])
        for value in ("H01", "D1", "D001", "D01\n", "D01 ", "Dfish", "D０１"):
            with self.subTest(case_id=value):
                self.assert_invalid_value(("cases", 0, "id"), value)

    def test_rejects_spaces_ascii_and_other_non_kana(self) -> None:
        for value in (
            "さ かな",
            " さかな",
            "さかな ",
            "さかな\nかな",
            "sakana",
            "さa",
            "魚",
            "さかな\t",
        ):
            with self.subTest(reading=value):
                self.assert_invalid_value(("cases", 0, "source", "reading_kana"), value)

    def test_accepts_nullable_fields_and_other_familiar_languages_without_mutation(
        self,
    ) -> None:
        case = self.data["cases"][0]
        case["source"]["context"] = None
        case["learner"]["association_pronunciation"] = None
        case["learner"]["association_languages"] = ["Spanish", "Korean"]
        case["learner"]["known_competitors"] = []
        case["candidate"] = "  An invented cue.  "
        original = deepcopy(self.data)
        result = validate_inputs(self.data, "nullable-test")
        self.assertIs(result, self.data)
        self.assertEqual(self.data, original)

    def test_accepts_hiragana_katakana_and_long_vowel_mark_syntax(self) -> None:
        self.data["cases"][0]["source"]["reading_kana"] = "さカナー"
        self.assertIs(validate_inputs(self.data, "kana-syntax-test"), self.data)


class ArchivedReviewTests(unittest.TestCase):
    def setUp(self) -> None:
        self.archive_dir = EVALS / "runs" / "paired-v1"
        self.manifest = json.loads(
            (self.archive_dir / "manifest.json").read_text(encoding="utf-8")
        )

    def test_archive_preserves_frozen_snapshots_prompt_and_complete_response(
        self,
    ) -> None:
        self.assertEqual(self.manifest["status"], "collected")
        frozen = datetime.fromisoformat(self.manifest["frozen_at_utc"])
        archived = datetime.fromisoformat(self.manifest["archived_at_utc"])
        self.assertIsNotNone(frozen.tzinfo)
        self.assertIsNotNone(archived.tzinfo)
        self.assertLessEqual(frozen, archived)
        self.assertTrue(self.manifest["model"]["requested_id"].strip())
        self.assertEqual(len(self.manifest["artifacts"]), 5)
        for artifact in self.manifest["artifacts"]:
            filename = artifact["snapshot"]
            self.assertEqual(Path(filename).name, filename)
            digest = hashlib.sha256(
                (self.archive_dir / filename).read_bytes()
            ).hexdigest()
            self.assertEqual(digest, artifact["sha256"], filename)
        archive = self.manifest["archive"]
        self.assertEqual(archive["response_status"], "archived")
        self.assertEqual(archive["task_prompt"], "prompt.txt")
        self.assertTrue(archive["agent_session_id"].strip())
        self.assertEqual(
            Path(archive["initial_response"]).name, archive["initial_response"]
        )
        response = (self.archive_dir / archive["initial_response"]).read_bytes()
        self.assertEqual(
            hashlib.sha256(response).hexdigest(), archive["response_sha256"]
        )

    def test_archived_response_is_complete_without_scoring_semantic_quality(
        self,
    ) -> None:
        inputs = validate_inputs(
            json.loads(
                (self.archive_dir / "inputs-snapshot.json").read_text(encoding="utf-8")
            ),
            "archived-inputs",
        )
        response = json.loads(
            (self.archive_dir / "response.json").read_text(encoding="utf-8")
        )
        self.assertEqual(set(response), {"cases", "read_files", "operations"})
        expected = {case["id"] for case in inputs["cases"]}
        self.assertEqual({case["id"] for case in response["cases"]}, expected)
        self.assertEqual(len(response["cases"]), len(expected))
        self.assertEqual(
            set(response["read_files"]),
            {
                "portable-agent-kit/skills/mnemonic-evaluator/SKILL.md",
                "portable-agent-kit/shared/policy.md",
                "portable-agent-kit/evals/skills/mnemonic-evaluator/paired-inputs.json",
            },
        )
        dimensions = {
            "source_fidelity",
            "retrieval_bridge",
            "sound_support",
            "meaning_linkage",
            "learner_fit",
            "cognitive_economy",
            "distinctiveness",
        }
        for case in response["cases"]:
            self.assertIn(
                case["verdict"],
                {"Promising", "Revise", "Reject", "Insufficient information"},
            )
            self.assertEqual(set(case["ratings"]), dimensions)
            for rating in case["ratings"].values():
                score = rating["score"]
                self.assertTrue(
                    (type(score) is int and 0 <= score <= 3)
                    or (isinstance(score, str) and score in {"N/A", "unknown"})
                )
                self.assertIsInstance(rating["reason"], str)
                self.assertTrue(rating["reason"].strip())


if __name__ == "__main__":
    unittest.main()
