import os

from backend.app.ingestion.embeddings import HashEmbeddingProvider
from backend.app.ingestion.github_loader import load_local_repo, should_include
from backend.app.ingestion.pipeline import build_bundles


def test_filter_rules():
    assert should_include("app/main.py")
    assert not should_include("app/main.js")
    assert not should_include("node_modules/x/index.py")
    assert not should_include("app/__pycache__/mod.cpython-310.py")
    assert not should_include("huge.py", size_bytes=500_000)


def test_secret_files_are_never_indexed():
    assert not should_include(".env")
    assert not should_include(".env.production")
    assert not should_include("config/credentials.json")
    assert not should_include("keys/id_rsa")
    assert not should_include("cert.pem")
    assert not should_include("private.key")


def test_load_local_repo_and_build_bundles(tmp_path):
    pkg = tmp_path / "pkg"
    pkg.mkdir()
    (pkg / "mod.py").write_text("def f():\n    return 1\n")
    (pkg / "skip.js").write_text("console.log(1)")
    (tmp_path / "__pycache__").mkdir()
    (tmp_path / "__pycache__" / "cached.py").write_text("x = 1")

    files = load_local_repo(str(tmp_path))
    assert [f.path for f in files] == [os.path.join("pkg", "mod.py")]

    provider = HashEmbeddingProvider(dim=32)
    bundles = build_bundles(files, provider)
    assert len(bundles) == 1
    bundle = bundles[0]
    assert bundle.content_hash  # sha256 recorded for incremental reindexing
    assert any(c.symbol_name == "f" for c in bundle.chunks)
    assert len(bundle.embeddings) == len(bundle.chunks)


def test_incremental_indexing_reuses_unchanged_embeddings(tmp_path):
    pkg = tmp_path / "pkg"
    pkg.mkdir()
    (pkg / "mod.py").write_text("def f():\n    return 1\n")
    files = load_local_repo(str(tmp_path))
    provider = HashEmbeddingProvider(dim=32)

    first = build_bundles(files, provider)
    reuse = {first[0].content_hash: first[0].embeddings}
    second = build_bundles(files, provider, reuse_hashes=reuse)
    assert second[0].embeddings == first[0].embeddings
