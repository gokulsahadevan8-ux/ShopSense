
from pathlib import Path

from sentence_transformers import SentenceTransformer
from qdrant_client import QdrantClient
from qdrant_client.models import (
    Distance,
    VectorParams,
    PointStruct,
    PointIdsList
)

from .ingest import load_markdown_documents, chunk_documents


# --------------------------------------------------
# 1. CONFIGURATION
# --------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parents[2]

QDRANT_PATH = PROJECT_ROOT / "data" / "qdrant_storage"

COLLECTION_NAME = "shopsense_policies"

VECTOR_SIZE = 384

MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"


# --------------------------------------------------
# 2. LOAD EMBEDDING MODEL
# --------------------------------------------------

print("Loading Sentence Transformer model...")

model = SentenceTransformer(MODEL_NAME)

print("Model loaded successfully!")


# --------------------------------------------------
# 3. LOAD POLICY DOCUMENTS AND CREATE CHUNKS
# --------------------------------------------------

print("\nLoading policy documents...")

documents = load_markdown_documents()

chunks = chunk_documents(documents)

print("Documents loaded:", len(documents))
print("Total chunks:", len(chunks))

if not chunks:
    raise RuntimeError("No policy chunks found!")


# --------------------------------------------------
# 4. GENERATE EMBEDDINGS
# --------------------------------------------------

print("\nGenerating embeddings...")

texts = [chunk["text"] for chunk in chunks]

embeddings = model.encode(
    texts,
    batch_size=32,
    show_progress_bar=True,
    convert_to_numpy=True
)

print("Embeddings generated:", len(embeddings))


# --------------------------------------------------
# 5. CONNECT TO QDRANT
# --------------------------------------------------

print("\nConnecting to Qdrant...")

client = QdrantClient(path=str(QDRANT_PATH))

try:

    # --------------------------------------------------
    # 6. CREATE COLLECTION IF IT DOES NOT EXIST
    # --------------------------------------------------

    if not client.collection_exists(COLLECTION_NAME):

        client.create_collection(
            collection_name=COLLECTION_NAME,
            vectors_config=VectorParams(
                size=VECTOR_SIZE,
                distance=Distance.COSINE
            )
        )

        print("New collection created:", COLLECTION_NAME)

    else:

        print("Existing collection found.")


    # --------------------------------------------------
    # 7. EXPLICITLY DELETE ALL EXISTING POINTS
    # --------------------------------------------------

    print("\nClearing existing records...")

    existing_points, _ = client.scroll(
        collection_name=COLLECTION_NAME,
        limit=10000,
        with_payload=False,
        with_vectors=False
    )

    existing_ids = [point.id for point in existing_points]

    print("Existing records found:", len(existing_ids))

    if existing_ids:

        client.delete(
            collection_name=COLLECTION_NAME,
            points_selector=PointIdsList(points=existing_ids),
            wait=True
        )

    remaining = client.count(
        collection_name=COLLECTION_NAME,
        exact=True
    )

    print("Records remaining after deletion:", remaining.count)

    if remaining.count != 0:
        raise RuntimeError("Could not clear the existing Qdrant records!")


    # --------------------------------------------------
    # 8. PREPARE NEW RECORDS
    # --------------------------------------------------

    print("\nPreparing new records...")

    points = []

    for index, chunk in enumerate(chunks):

        point = PointStruct(
            id=index + 1,

            vector=embeddings[index].tolist(),

            payload={
                "chunk_index": index + 1,
                "source_id": chunk["source_id"],
                "filename": chunk["filename"],
                "format": chunk["format"],
                "heading": chunk["heading"],
                "section_path": chunk["section_path"],
                "text": chunk["text"]
            }
        )

        points.append(point)

    print("New records prepared:", len(points))


    # --------------------------------------------------
    # 9. UPLOAD NEW RECORDS
    # --------------------------------------------------

    print("\nUploading records to Qdrant...")

    client.upsert(
        collection_name=COLLECTION_NAME,
        points=points,
        wait=True
    )

    print("Records uploaded successfully!")


    # --------------------------------------------------
    # 10. VALIDATE RECORD COUNT
    # --------------------------------------------------

    result = client.count(
        collection_name=COLLECTION_NAME,
        exact=True
    )

    print("\nQDRANT VALIDATION")
    print("-----------------")

    print("Collection:", COLLECTION_NAME)
    print("Expected chunks:", len(chunks))
    print("Records stored:", result.count)
    print("Vector dimensions:", VECTOR_SIZE)
    print("Storage location:", QDRANT_PATH)

    assert result.count == len(chunks), (
        f"Record count mismatch! "
        f"Expected {len(chunks)}, found {result.count}"
    )


    # --------------------------------------------------
    # 11. VERIFY STORED METADATA
    # --------------------------------------------------

    sample = client.retrieve(
        collection_name=COLLECTION_NAME,
        ids=[1],
        with_payload=True,
        with_vectors=False
    )

    assert sample, "Could not retrieve sample point!"

    payload = sample[0].payload

    required_fields = [
        "source_id",
        "filename",
        "format",
        "heading",
        "section_path",
        "text"
    ]

    for field in required_fields:

        assert field in payload, f"Missing metadata field: {field}"

        assert payload[field] is not None, (
            f"Metadata field is empty: {field}"
        )


    print("\nSAMPLE STORED METADATA")
    print("----------------------")

    for field in required_fields:

        print(f"{field}: {payload[field]}")


    # --------------------------------------------------
    # 12. FINAL VALIDATION
    # --------------------------------------------------

    print("\nSUCCESS!")
    print("All policy chunks have been indexed correctly.")
    print("All records have the required metadata.")


finally:

    client.close()
