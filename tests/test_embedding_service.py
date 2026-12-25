from app.services.embedding_service import EmbeddingService


def test_missing_embedding_model_does_not_fabricate_vectors(monkeypatch):
    service = EmbeddingService()
    def unavailable():
        raise OSError("model unavailable")
    monkeypatch.setattr(service, "_ensure_model", unavailable)
    assert service.embed_text("evidence") is None
    assert service.embed_text("") is None
