from backend.app.ingestion.embeddings import HashEmbeddingProvider, cosine_similarity


def test_hash_embeddings_are_deterministic_and_normalized():
    provider = HashEmbeddingProvider(dim=64)
    a = provider.embed(["login password empty error"])[0]
    b = provider.embed(["login password empty error"])[0]
    assert a == b
    norm = sum(v * v for v in a) ** 0.5
    assert abs(norm - 1.0) < 1e-6


def test_similar_texts_score_higher_than_unrelated():
    provider = HashEmbeddingProvider(dim=128)
    login = provider.embed(["login api password error"])[0]
    similar = provider.embed(["login password validation fails"])[0]
    unrelated = provider.embed(["database migration postgres schema"])[0]
    assert cosine_similarity(login, similar) > cosine_similarity(login, unrelated)


def test_cosine_similarity_bounds():
    provider = HashEmbeddingProvider(dim=32)
    v = provider.embed(["anything"])[0]
    assert abs(cosine_similarity(v, v) - 1.0) < 1e-6
