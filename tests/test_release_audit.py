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


def test_public_audit_rejects_unsupported_active_runtime_pin(tmp_path):
    path = tmp_path / "pyproject.toml"
    path.write_text('dependency = "transformers==4.49.0"', encoding="utf-8")

    errors = audit(tmp_path)

    assert any("unsupported active runtime pin" in error for error in errors)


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
