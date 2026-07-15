from fastapi.testclient import TestClient

from app.main import app, get_pipeline


def client() -> TestClient:
    get_pipeline.cache_clear()
    return TestClient(app)


def test_health():
    response = client().get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_wiki_holds_the_scoped_roof_decision():
    response = client().get("/wiki/h3-roof-inspection-threshold")
    assert response.status_code == 200
    body = response.json()
    assert "15 years" in body["summary"]
    assert "20 years" in body["summary"]
    # The scope is the whole point: 15 years is not a general rule.
    assert "New business only" in body["scope"]
    assert "H3" in body["scope"]


def test_rationale_survives_from_an_email_that_is_not_a_policy_document():
    body = client().get("/wiki/h3-roof-inspection-threshold").json()
    assert "3.4x" in body["rationale"]
    assert body["rationale_source"] == "INS-SYN-018"


def test_hybrid_query_returns_both_layers():
    response = client().post(
        "/query",
        json={
            "question": (
                "Compare the general roof inspection threshold with the H3 update and show the "
                "source documents."
            ),
            "mode": "hybrid",
            "top_k": 6,
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert body["mode_used"] == "hybrid"
    assert body["wiki_items"]
    assert body["evidence"]


# --- the contradiction register -------------------------------------------------


def test_contradiction_register_is_exposed():
    body = client().get("/wiki/contradictions").json()
    assert body["count"] == 2
    assert body["unresolved"] == 1


def test_asking_about_trace_and_access_surfaces_the_conflict_instead_of_answering():
    """The load-bearing test.

    Two current documents disagree about whether trace and access is standard cover or a paid
    endorsement. The system must return both, refuse to choose, and name the owner.
    """
    body = client().post(
        "/query",
        json={"question": "Is trace and access covered under Hearthmere?", "mode": "wiki", "top_k": 6},
    ).json()

    assert body["contradictions"], "the trace-and-access conflict was not surfaced"
    con = body["contradictions"][0]
    assert con["id"] == "con-001"
    assert con["status"] == "unresolved"
    assert con["accountable_owner"] == "Y. Tanaka (Product)"

    # Both sides present, neither selected.
    assert {s["source_id"] for s in con["statements"]} == {"INS-SYN-008", "INS-SYN-012"}

    assert any("UNRESOLVED CONTRADICTION" in w for w in body["warnings"])
    assert "NOT SETTLED" in body["answer"]


def test_contested_concept_is_marked_and_low_confidence():
    body = client().get("/wiki/trace-and-access").json()
    assert body["status"] == "contested"
    assert body["confidence"] < 0.5
    assert "con-001" in body["contradiction_ids"]


# --- temporal scoping -----------------------------------------------------------


def test_as_of_excludes_a_rule_that_had_not_taken_effect_yet():
    """CLM-1108 has a date of loss of 2026-02-20. The H3 rule took effect 2026-03-01, so it
    cannot govern that loss and INS-SYN-004 must not come back as applicable evidence."""
    body = client().post(
        "/query",
        json={
            "question": "What roof inspection threshold applied to this property?",
            "mode": "evidence",
            "top_k": 10,
            "as_of": "2026-02-20",
        },
    ).json()

    retrieved = {chunk["source_id"] for chunk in body["evidence"]}
    assert "INS-SYN-004" not in retrieved, "the H3 update was not in force on the date of loss"
    assert body["as_of"] == "2026-02-20"
    assert any("as at 2026-02-20" in w for w in body["warnings"])


def test_as_of_keeps_a_superseded_source_that_was_in_force_at_the_time():
    """Policy v1.1 is superseded today, but it governs a loss that occurred while it was live."""
    body = client().post(
        "/query",
        json={
            "question": "What is the settlement basis and is depreciation recoverable?",
            "mode": "evidence",
            "top_k": 10,
            "as_of": "2025-08-01",
        },
    ).json()

    by_source = {c["source_id"]: c for c in body["evidence"]}
    assert "INS-SYN-009" in by_source, "the superseded v1.1 governs a 2025 loss and must be retrieved"
    assert by_source["INS-SYN-009"].get("in_force_at_as_of") is True
    assert "INS-SYN-001" not in by_source, "v1.2 had not taken effect on that date"


def test_without_as_of_a_superseded_source_is_flagged():
    body = client().post(
        "/query",
        json={
            "question": "Describe the Hearthmere policy overview settlement basis",
            "mode": "evidence",
            "top_k": 10,
        },
    ).json()
    if any(c["source_id"] == "INS-SYN-009" for c in body["evidence"]):
        assert any("SUPERSEDED SOURCE" in w for w in body["warnings"])


# --- entity resolution ----------------------------------------------------------


def test_alias_query_reaches_the_canonical_concept():
    """A broker says 'cash settlement basis'. The wiki knows that is ACV."""
    body = client().post(
        "/query",
        json={"question": "What is the cash settlement basis?", "mode": "wiki", "top_k": 5},
    ).json()
    assert "actual-cash-value" in {item["id"] for item in body["wiki_items"]}


def test_ingestion_resolves_a_synonym_onto_the_existing_concept():
    get_pipeline.cache_clear()
    pipeline = get_pipeline()
    before = len(pipeline.repository.list_items("concept"))

    result = pipeline.ingest(
        document_id="INS-SYN-TEST",
        title="Broker note on depreciated value",
        text=(
            "This synthetic note repeats that the depreciated value is the replacement cost less "
            "depreciation, settled on a cash settlement basis. It also refers to roof age."
        ),
    )
    after = len(pipeline.repository.list_items("concept"))

    assert result["concepts"], "extraction produced no concepts"
    assert any(c.get("resolved_to_existing") for c in result["concepts"]), (
        "the extracted concepts should have matched existing pages"
    )
    assert after == before, "no duplicate concept pages should have been created"


# --- the vault is a view, not a hand-written artifact ----------------------------


def test_export_regenerates_every_object_type(tmp_path):
    from app.services.obsidian_exporter import ObsidianExporter

    get_pipeline.cache_clear()
    files = ObsidianExporter(get_pipeline().repository).export(tmp_path)
    names = "\n".join(files)

    for folder in ["Concepts", "Sources", "Decisions", "Comparisons", "Contradictions", "Processes"]:
        assert folder in names, f"{folder} was not exported"
    assert (tmp_path / "Home.md").exists()
    assert (tmp_path / "Open Questions.md").exists()

    # The contested concept carries its warning into the Markdown.
    trace = (tmp_path / "Concepts" / "Trace and Access.md").read_text()
    assert "[!danger] Contested" in trace
    assert "con-001" in trace

    # The superseded source is marked as such.
    assert "[!danger] Superseded" in (tmp_path / "Sources" / "INS-SYN-009.md").read_text()
