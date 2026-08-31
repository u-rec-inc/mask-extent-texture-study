from scripts.release_audit import SECRET_PATTERNS, audit


def test_project_name_is_not_mistaken_for_openai_token():
    pattern = SECRET_PATTERNS["OpenAI-style token"]

    assert pattern.search(b"mask-extent-texture-study") is None


def test_openai_style_token_requires_and_accepts_a_token_boundary():
    pattern = SECRET_PATTERNS["OpenAI-style token"]

    assert pattern.search(b"value=sk-" + (b"A" * 20)) is not None


def test_public_audit_rejects_unrelated_institution_reference(tmp_path):
    reference = "N" + "II"
    path = tmp_path / "notes.md"
    path.write_text(f"Unrelated external reference: {reference}", encoding="utf-8")

    errors = audit(tmp_path)

    assert any("prohibited unrelated institution acronym" in error for error in errors)


def test_public_audit_rejects_acronym_with_separator_variants(tmp_path):
    variants = [
        "n" + "ii_derived",
        "N" + "II-derived",
        "prefix_" + "n" + "ii" + "_suffix",
    ]

    for index, reference in enumerate(variants):
        path = tmp_path / f"notes-{index}.md"
        path.write_text(reference, encoding="utf-8")

    errors = audit(tmp_path)

    matched_files = {
        error.rsplit(": ", maxsplit=1)[-1]
        for error in errors
        if "prohibited unrelated institution acronym" in error
    }
    assert matched_files == {f"notes-{index}.md" for index in range(len(variants))}


def test_public_audit_requires_python_312_for_pinned_dependencies(tmp_path):
    path = tmp_path / "pyproject.toml"
    path.write_text(
        '[project]\nname = "example"\nversion = "0.0.0"\nrequires-python = ">=3.10"\n',
        encoding="utf-8",
    )

    errors = audit(tmp_path)

    assert any("requires-python must be >=3.12" in error for error in errors)


def test_public_audit_rejects_unsupported_active_runtime_pin(tmp_path):
    path = tmp_path / "pyproject.toml"
    path.write_text('dependency = "transformers==4.49.0"', encoding="utf-8")

    errors = audit(tmp_path)

    assert any("unsupported active runtime pin" in error for error in errors)


def test_public_audit_rejects_provider_dependency_in_package(tmp_path):
    path = tmp_path / "pyproject.toml"
    path.write_text(
        '[project]\nname = "example"\nversion = "0.0.0"\n'
        'requires-python = ">=3.12"\ndependencies = ["ultralytics==8.4.118"]\n',
        encoding="utf-8",
    )

    errors = audit(tmp_path)

    assert any("prohibited provider dependency in public package" in error for error in errors)


def test_public_audit_rejects_provider_dependency_in_security_baseline(tmp_path):
    path = tmp_path / "requirements" / "security-baseline.txt"
    path.parent.mkdir(parents=True)
    path.write_text("ultralytics-thop==2.1.6\n", encoding="utf-8")

    errors = audit(tmp_path)

    assert any("prohibited provider dependency in security baseline" in error for error in errors)


def test_public_audit_rejects_provider_install_in_ci(tmp_path):
    path = tmp_path / ".github" / "workflows" / "ci.yml"
    path.parent.mkdir(parents=True)
    path.write_text("steps:\n  - run: pip install ultralytics\n", encoding="utf-8")

    errors = audit(tmp_path)

    assert any("CI must not install or reference" in error for error in errors)


def test_public_audit_rejects_legacy_lock_install_in_ci(tmp_path):
    path = tmp_path / ".github" / "workflows" / "ci.yml"
    path.parent.mkdir(parents=True)
    path.write_text(
        "steps:\n  - run: pip install -r requirements/research-cu126-legacy.lock\n",
        encoding="utf-8",
    )

    errors = audit(tmp_path)

    assert any("CI must not install the legacy" in error for error in errors)


def test_public_audit_rejects_provider_import_in_runtime(tmp_path):
    path = tmp_path / "evaluator" / "bad_adapter.py"
    path.parent.mkdir(parents=True)
    path.write_text("from ultralytics import YOLO\n", encoding="utf-8")

    errors = audit(tmp_path)

    assert any("prohibited public runtime import ultralytics" in error for error in errors)


def test_public_audit_rejects_enabled_external_provider_evaluator(tmp_path):
    path = tmp_path / "evaluator" / "evaluator_config.yaml"
    path.parent.mkdir(parents=True)
    path.write_text("models:\n  - id: yolo26n\n    enabled: true\n", encoding="utf-8")

    errors = audit(tmp_path)

    assert any("external-provider model must be disabled" in error for error in errors)


def test_public_audit_rejects_model_downloader(tmp_path):
    path = tmp_path / "scripts" / "fetch_models.py"
    path.parent.mkdir(parents=True)
    path.write_text("import urllib.request\nurllib.request.urlopen('https://example.test')\n")

    errors = audit(tmp_path)

    assert any("model verifier contains prohibited download capability" in error for error in errors)


def test_code_only_audit_rejects_research_artifacts(tmp_path):
    paths = [
        tmp_path / "paper" / "main.pdf",
        tmp_path / "runs" / "R-0001" / "metrics.json",
        tmp_path / "datasets" / "example" / "data" / "sample.png",
        tmp_path / "evaluator" / "baseline_metrics.json",
        tmp_path / "sweep" / "coverage.csv",
    ]
    for path in paths:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"placeholder")

    errors = audit(tmp_path)

    assert any("PDF included" in error for error in errors)
    assert any("forbidden release path: runs/" in error for error in errors)
    assert any("generated dataset payload" in error for error in errors)
    assert any("generated evaluator metric" in error for error in errors)
    assert any("generated analysis artifact" in error for error in errors)


def test_public_audit_requires_external_contribution_gate(tmp_path):
    path = tmp_path / "CONTRIBUTING.md"
    path.write_text("External patches use the repository license.\n", encoding="utf-8")

    errors = audit(tmp_path)

    assert any("external contribution gate missing" in error for error in errors)


def test_public_audit_requires_commercial_permission_rights_scope(tmp_path):
    path = tmp_path / "COMMERCIAL_USE.md"
    path.write_text("U-Rec can license every file.\n", encoding="utf-8")

    errors = audit(tmp_path)

    assert any("commercial permission scope" in error for error in errors)


def test_public_audit_requires_english_first_bilingual_documentation(tmp_path):
    path = tmp_path / "README.md"
    path.write_text("# 日本語\n\n日本語だけの説明です。\n", encoding="utf-8")

    errors = audit(tmp_path)

    assert any("public document is not bilingual: README.md" in error for error in errors)


def test_public_audit_rejects_japanese_first_documentation(tmp_path):
    path = tmp_path / "README.md"
    path.write_text(
        "# 日本語\n\n日本語の説明。\n\n---\n\n"
        "English (primary)\n\nEnglish explanation.\n",
        encoding="utf-8",
    )

    errors = audit(tmp_path)

    assert any("public document is not English-first: README.md" in error for error in errors)


def test_public_audit_accepts_english_first_bilingual_documentation(tmp_path):
    path = tmp_path / "README.md"
    path.write_text(
        "# Example\n\nEnglish (primary) / [日本語](#日本語)\n"
        "\nEnglish explanation.\n\n---\n\n# 日本語\n\n日本語の説明。\n",
        encoding="utf-8",
    )

    errors = audit(tmp_path)

    assert not any("public document is not bilingual" in error for error in errors)
    assert not any("public document is not English-first" in error for error in errors)
