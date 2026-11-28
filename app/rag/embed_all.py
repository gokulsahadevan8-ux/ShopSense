
from sentence_transformers import SentenceTransformer
from ingest import load_markdown_documents, chunk_documents

# 1. Load the embedding model
print("Loading Sentence Transformer model...")

model = SentenceTransformer(
    "sentence-transformers/all-MiniLM-L6-v2"
)

print("Model loaded successfully!")

# 2. Load and split policy documents
print("\nLoading policy documents...")

documents = load_markdown_documents()
chunks = chunk_documents(documents)

print("Documents loaded:", len(documents))
print("Total chunks:", len(chunks))

# 3. Extract the text from every chunk
texts = [chunk["text"] for chunk in chunks]

# 4. Generate embeddings for all chunks
print("\nGenerating embeddings...")

embeddings = model.encode(
    texts,
    batch_size=32,
    show_progress_bar=True,
    convert_to_numpy=True
)

# 5. Validate the generated embeddings
print("\nEMBEDDING VALIDATION")
print("--------------------")

print("Number of chunks:", len(chunks))
print("Number of embeddings:", len(embeddings))
print("Dimensions per embedding:", embeddings.shape[1])
print("Overall embedding shape:", embeddings.shape)

# 6. Inspect the first embedding
print("\nFIRST EMBEDDING")
print("---------------")

print("Source file:", chunks[0]["filename"])
print("Section:", chunks[0]["heading"])
print("First 10 numerical values:")
print(embeddings[0][:10])

# 7. Final validation
assert len(embeddings) == len(chunks), "Embedding count mismatch!"
assert embeddings.shape[1] == 384, "Unexpected vector dimensions!"

print("\nSUCCESS: All policy chunks have been embedded!")
