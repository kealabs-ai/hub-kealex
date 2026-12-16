import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from app.domain.vector_store import ChunkHit, ChunkRecord, VectorStoreUnavailable
from app.infrastructure.vector.weaviate_store import COLLECTION_NAME, WeaviateVectorStore, chunk_uuid


def _store(collection_exists: bool = True, tenant_exists: bool = True):
    """Cliente simulado do Weaviate. Nenhuma conexão de rede é feita."""
    client = MagicMock()
    client.collections.exists.return_value = collection_exists
    collection = client.collections.get.return_value
    collection.tenants.exists.return_value = tenant_exists
    tenant_collection = collection.with_tenant.return_value
    tenant_collection.data.insert_many.return_value.has_errors = False
    return WeaviateVectorStore(client, timeout_seconds=30), client, collection, tenant_collection


def _record(file_id: str = "file-1", index: int = 0, content: str = "trecho de teste") -> ChunkRecord:
    return ChunkRecord(
        file_id=file_id,
        chunk_index=index,
        content=content,
        title="Contrato",
        mime_type="text/plain",
        vector=[0.1, 0.2, 0.3],
    )


class ChunkUuidTests(unittest.TestCase):
    def test_uuid_is_deterministic_and_unique_per_file_and_position(self):
        self.assertEqual(chunk_uuid("file-1", 0), chunk_uuid("file-1", 0))
        self.assertNotEqual(chunk_uuid("file-1", 0), chunk_uuid("file-1", 1))
        self.assertNotEqual(chunk_uuid("file-1", 0), chunk_uuid("file-2", 0))


class AddChunksTests(unittest.TestCase):
    def test_creates_missing_tenant_and_inserts_objects_with_properties(self):
        store, _client, collection, tenant = _store(tenant_exists=False)

        store.add_chunks("tenant-a", [_record()])

        collection.tenants.create.assert_called_once_with("tenant-a")
        collection.with_tenant.assert_called_with("tenant-a")
        objects = tenant.data.insert_many.call_args.args[0]
        self.assertEqual(len(objects), 1)
        self.assertEqual(objects[0].uuid, chunk_uuid("file-1", 0))
        self.assertEqual(
            objects[0].properties,
            {
                "content": "trecho de teste",
                "file_id": "file-1",
                "chunk_index": 0,
                "title": "Contrato",
                "mime_type": "text/plain",
            },
        )
        self.assertEqual(objects[0].vector, [0.1, 0.2, 0.3])

    def test_existing_tenant_is_not_recreated(self):
        store, _client, collection, _tenant = _store(tenant_exists=True)

        store.add_chunks("tenant-a", [_record()])

        collection.tenants.create.assert_not_called()

    def test_creates_collection_with_multi_tenancy_when_missing(self):
        store, client, _collection, _tenant = _store(collection_exists=False)

        store.add_chunks("tenant-a", [_record()])

        self.assertEqual(client.collections.create.call_args.args[0], COLLECTION_NAME)
        self.assertIn("multi_tenancy_config", client.collections.create.call_args.kwargs)

    def test_partial_insert_errors_are_compensated_and_reported_safely(self):
        store, _client, collection, tenant = _store()
        tenant.data.insert_many.return_value.has_errors = True

        with self.assertRaises(VectorStoreUnavailable) as raised:
            store.add_chunks("tenant-a", [_record()])

        self.assertTrue(tenant.data.delete_many.called)
        self.assertNotIn("Traceback", str(raised.exception))

    def test_transport_error_is_mapped_without_leaking_details(self):
        store, _client, _collection, tenant = _store()
        tenant.data.insert_many.side_effect = ConnectionError("corpo secreto do provedor")

        with self.assertRaises(VectorStoreUnavailable) as raised:
            store.add_chunks("tenant-a", [_record()])

        self.assertNotIn("corpo secreto", str(raised.exception))
        self.assertTrue(tenant.data.delete_many.called)


class SearchTests(unittest.TestCase):
    def test_search_without_file_ids_makes_no_request(self):
        store, _client, _collection, tenant = _store()

        self.assertEqual(store.hybrid_search("tenant-a", "pergunta", [1.0], [], 0.5, 5), [])
        tenant.query.hybrid.assert_not_called()

    def test_search_filters_by_file_ids_uses_alpha_and_maps_hits(self):
        store, _client, _collection, tenant = _store()
        hit = SimpleNamespace(
            properties={"file_id": "file-1", "chunk_index": 2, "content": "cláusula de honorários"},
            metadata=SimpleNamespace(score=None),
        )
        tenant.query.hybrid.return_value = SimpleNamespace(objects=[hit])

        result = store.hybrid_search("tenant-a", "honorários", [1.0, 0.0], ["file-1", "file-2"], 0.3, 5)

        self.assertEqual(result, [ChunkHit(file_id="file-1", chunk_index=2, content="cláusula de honorários", score=0.0)])
        kwargs = tenant.query.hybrid.call_args.kwargs
        self.assertEqual(kwargs["query"], "honorários")
        self.assertEqual(kwargs["vector"], [1.0, 0.0])
        self.assertEqual(kwargs["alpha"], 0.3)
        self.assertEqual(kwargs["limit"], 5)
        self.assertEqual(kwargs["filters"].target, "file_id")
        self.assertEqual(list(kwargs["filters"].value), ["file-1", "file-2"])

    def test_search_on_missing_tenant_creates_it_before_querying(self):
        store, _client, collection, tenant = _store(tenant_exists=False)
        tenant.query.hybrid.return_value = SimpleNamespace(objects=[])

        store.hybrid_search("tenant-new", "pergunta", [1.0], ["file-1"], 0.5, 5)

        collection.tenants.create.assert_called_once_with("tenant-new")

    def test_search_transport_error_is_mapped(self):
        store, _client, _collection, tenant = _store()
        tenant.query.hybrid.side_effect = ConnectionError("timeout interno")

        with self.assertRaises(VectorStoreUnavailable) as raised:
            store.hybrid_search("tenant-a", "pergunta", [1.0], ["file-1"], 0.5, 5)

        self.assertNotIn("timeout interno", str(raised.exception))


class DeleteTests(unittest.TestCase):
    def test_delete_is_skipped_when_tenant_does_not_exist(self):
        store, _client, _collection, tenant = _store(tenant_exists=False)

        store.delete_file_chunks("tenant-a", "file-1")

        tenant.data.delete_many.assert_not_called()

    def test_delete_filters_by_file_id_within_tenant(self):
        store, _client, collection, tenant = _store()

        store.delete_file_chunks("tenant-a", "file-1")

        collection.with_tenant.assert_called_with("tenant-a")
        where = tenant.data.delete_many.call_args.kwargs["where"]
        self.assertEqual(where.target, "file_id")
        self.assertEqual(where.value, "file-1")


class ReadinessAndConnectionTests(unittest.TestCase):
    def test_is_ready_reflects_ready_endpoint(self):
        store, client, _collection, _tenant = _store()
        client.is_ready.return_value = True
        self.assertTrue(store.is_ready())

    def test_is_ready_is_false_on_network_error(self):
        store, client, _collection, _tenant = _store()
        client.is_ready.side_effect = ConnectionError("sem rota")
        self.assertFalse(store.is_ready())

    def test_connect_requires_host_and_api_key(self):
        with patch("app.infrastructure.vector.weaviate_store.weaviate.connect_to_custom") as connect:
            with self.assertRaises(VectorStoreUnavailable):
                WeaviateVectorStore.connect(
                    http_host="", http_port=8080, grpc_host="", grpc_port=50051,
                    api_key="chave", secure=False, timeout_seconds=30,
                )
            with self.assertRaises(VectorStoreUnavailable):
                WeaviateVectorStore.connect(
                    http_host="weaviate", http_port=8080, grpc_host="weaviate", grpc_port=50051,
                    api_key="", secure=False, timeout_seconds=30,
                )
        connect.assert_not_called()

    def test_connect_maps_errors_without_details(self):
        with patch("app.infrastructure.vector.weaviate_store.weaviate.connect_to_custom") as connect:
            connect.side_effect = ConnectionError("endereço interno 10.0.0.5")
            with self.assertRaises(VectorStoreUnavailable) as raised:
                WeaviateVectorStore.connect(
                    http_host="weaviate", http_port=8080, grpc_host="weaviate", grpc_port=50051,
                    api_key="chave", secure=False, timeout_seconds=30,
                )
        self.assertNotIn("10.0.0.5", str(raised.exception))


if __name__ == "__main__":
    unittest.main()
