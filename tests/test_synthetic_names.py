from utility_knowledge_layer.paths import sample_data_dir

BANNED = [
    "maximo",
    "cityworks",
    "arcgis",
    "osi",
    "wonderware",
    "labware",
    "sap ",
    "infor",
    "npdes",
    " tceq",
    " epa",
    "acme",
]


def test_sample_data_does_not_name_real_products_or_agencies():
    root = sample_data_dir()
    blob = "\n".join(path.read_text(encoding="utf-8").lower() for path in root.rglob("*") if path.is_file())
    for banned in BANNED:
        assert banned not in blob
    assert "brindleglass" in blob
    assert "person is named" in blob or "no person" in blob
