from unittest.mock import MagicMock

import pytest

from app.config import Settings
from app.neo4j_store import KnowledgeUnavailable, Neo4jKnowledgeStore


def test_driver_errors_are_sanitized(tmp_path):
    cfg = Settings(_env_file=None, app_mode="mock", embedding_backend="lexical_mock", data_dir=tmp_path)
    driver = MagicMock()
    driver.verify_connectivity.side_effect = RuntimeError("secret_password secret_uri")
    store = Neo4jKnowledgeStore(cfg, driver)
    with pytest.raises(KnowledgeUnavailable) as error:
        store.stats()
    assert "secret_" not in str(error.value)
    store.close()
    driver.close.assert_called_once()


def test_namespace_and_parameters_are_bound(tmp_path):
    cfg = Settings(_env_file=None, app_mode="mock", embedding_backend="lexical_mock", data_dir=tmp_path, neo4j_namespace="course_kb")
    driver = MagicMock()
    store = Neo4jKnowledgeStore(cfg, driver)
    store._ready = True
    tx = MagicMock()
    tx.run.return_value = []
    session = driver.session.return_value.__enter__.return_value
    session.execute_read.side_effect = lambda operation: operation(tx)
    user_value = "' MATCH (n) DETACH DELETE n //"
    assert store.document(user_value) is None
    args, kwargs = tx.run.call_args
    assert user_value not in args[0] and kwargs["id"] == user_value
    assert kwargs["namespace"] == "course_kb"
    session.execute_write.side_effect = lambda operation: operation(tx)
    tx.run.side_effect = RuntimeError("secret_uri secret_password")
    with pytest.raises(KnowledgeUnavailable) as error:
        store.set_document_status(user_value, "inactive")
    assert "secret_" not in str(error.value)


def test_driver_target_uses_certifi_for_plus_s(monkeypatch):
    import certifi
    from neo4j import TrustCustomCAs
    from app.neo4j_store import _driver_target

    monkeypatch.delenv("SSL_CERT_FILE", raising=False)
    uri, options = _driver_target("neo4j+s://demo.databases.neo4j.io")
    assert uri == "neo4j://demo.databases.neo4j.io"
    assert options["encrypted"] is True
    assert isinstance(options["trusted_certificates"], TrustCustomCAs)
    assert options["trusted_certificates"].certs == (certifi.where(),)

    assert _driver_target("bolt://127.0.0.1:7687") == ("bolt://127.0.0.1:7687", {})
    assert _driver_target("neo4j+ssc://demo.databases.neo4j.io") == ("neo4j+ssc://demo.databases.neo4j.io", {})
