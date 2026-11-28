
from sentence_transformers import SentenceTransformer

from ingest import load_markdown_documents, chunk_documents


# 1. LOAD THE PRETRAINED EMBEDDING MODEL

print("Loading Sentence Transformer model...")

model = SentenceTransformer("sentence-transformers/all-MiniLM-L6-v2")

print("Model loaded successfully!")


# 2. LOAD OUR SHOPSense POLICY CHUNKS

documents = load_markdown_documents()

chunks = chunk_documents(documents)


# Check whether any chunks exceed the model's token limit
token_counts = []

for chunk in chunks:
    tokens = model.tokenizer(
        chunk["text"],
        add_special_tokens=True,
        truncation=False
    )["input_ids"]

    token_counts.append({
        "filename": chunk["filename"],
        "heading": chunk["heading"],
        "token_count": len(tokens)
    })

largest_chunk = max(token_counts, key=lambda x: x["token_count"])

print("\nTOKEN VALIDATION")
print("----------------")
print("Model maximum sequence length:", model.max_seq_length)
print("Largest chunk token count:", largest_chunk["token_count"])
print("Largest chunk filename:", largest_chunk["filename"])
print("Largest chunk heading:", largest_chunk["heading"])
print(
    "Chunks exceeding model limit:",
    sum(x["token_count"] > model.max_seq_length for x in token_counts)
)

print("\nTotal policy chunks:", len(chunks))


# 3. SELECT ONE MEANINGFUL POLICY CHUNK

sample_chunk = next(
    chunk for chunk in chunks
    if len(chunk["text"]) > 250
)

text = sample_chunk["text"]

print("\nSELECTED POLICY CHUNK")
print("---------------------")
print("Filename:", sample_chunk["filename"])
print("Heading:", sample_chunk["heading"])
print("Text:", text)


# 4. GENERATE THE EMBEDDING

embedding = model.encode(text)


# 5. INSPECT THE EMBEDDING

print("\nEMBEDDING RESULTS")
print("-----------------")

print("Embedding type:", type(embedding))
print("Vector dimensions:", len(embedding))

print("\nFirst 10 numerical values:")
print(embedding[:10])

print("\nEmbedding generated successfully!")
