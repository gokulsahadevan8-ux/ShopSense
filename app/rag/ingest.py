
from pathlib import Path
import re

# --------------------------------------------------
# 1. PROJECT CONFIGURATION
# --------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parents[2]

POLICY_DIR = (
    PROJECT_ROOT
    / "data"
    / "shopsense"
    / "corpus"
)

CHUNK_SIZE = 700
CHUNK_OVERLAP = 100

# Leave room for overlap when creating the original chunks.
BASE_CHUNK_SIZE = CHUNK_SIZE - CHUNK_OVERLAP - 1

SUPPORTED_EXTENSIONS = {".md", ".txt"}


# --------------------------------------------------
# 2. LOAD POLICY DOCUMENTS
# --------------------------------------------------

def read_document(file_path):
    """Read a document with encoding fallbacks."""

    for encoding in ("utf-8-sig", "utf-8", "cp1252"):
        try:
            return file_path.read_text(encoding=encoding)
        except UnicodeDecodeError:
            continue

    return file_path.read_text(
        encoding="utf-8",
        errors="replace"
    )


def load_policy_documents():

    documents = []

    for file_path in sorted(POLICY_DIR.rglob("*")):

        if not file_path.is_file():
            continue

        if file_path.suffix.lower() not in SUPPORTED_EXTENSIONS:
            continue

        try:
            content = read_document(file_path)

            documents.append({
                "source_id": file_path.relative_to(
                    POLICY_DIR
                ).as_posix(),
                "filename": file_path.name,
                "format": file_path.suffix.lower().replace(".", ""),
                "content": content
            })

        except OSError as error:
            print(f"Could not load {file_path}: {error}")

    return documents


# Backward-compatible function name used by index_policies.py
def load_markdown_documents():
    return load_policy_documents()


# --------------------------------------------------
# 3. SPLIT DOCUMENT INTO MARKDOWN SECTIONS
# --------------------------------------------------

def split_into_sections(content):

    sections = []

    heading_stack = []
    current_heading = "Introduction"
    current_content = []

    def save_section():

        section_text = "\n".join(current_content).strip()

        if section_text:
            sections.append({
                "heading": current_heading,
                "section_path": " > ".join(heading_stack)
                if heading_stack else "Introduction",
                "content": section_text
            })

    for line in content.splitlines():

        match = re.match(r"^(#{1,6})\s+(.+)$", line)

        if match:

            save_section()

            level = len(match.group(1))
            heading = match.group(2).strip()

            heading_stack[:] = heading_stack[:level - 1]
            heading_stack.append(heading)

            current_heading = heading
            current_content = []

        else:
            current_content.append(line)

    save_section()

    return sections


# --------------------------------------------------
# 4. SPLIT OVERSIZED TEXT
# --------------------------------------------------

def pack_pieces(pieces, limit, separator):

    chunks = []
    current = ""

    for piece in pieces:

        piece = piece.strip()

        if not piece:
            continue

        if not current:
            current = piece

        elif len(current) + len(separator) + len(piece) <= limit:
            current += separator + piece

        else:
            chunks.append(current)
            current = piece

    if current:
        chunks.append(current)

    return chunks


def split_oversized_piece(text, limit):

    if len(text) <= limit:
        return [text]

    # First try sentence boundaries.
    sentences = re.split(r"(?<=[.!?])\s+", text.strip())

    if len(sentences) > 1:
        result = []

        for sentence in sentences:
            result.extend(
                split_oversized_piece(sentence, limit)
            )

        return result

    # Next try word boundaries.
    words = text.split()

    if len(words) > 1:
        result = []

        for word in words:
            if len(word) > limit:
                result.extend([
                    word[i:i + limit]
                    for i in range(0, len(word), limit)
                ])
            else:
                result.append(word)

        return pack_pieces(result, limit, " ")

    # Final fallback: character splitting.
    return [
        text[i:i + limit]
        for i in range(0, len(text), limit)
    ]


# --------------------------------------------------
# 5. STRUCTURE-AWARE CHUNKING
# --------------------------------------------------

def recursive_split(text, chunk_size=BASE_CHUNK_SIZE):

    paragraphs = re.split(r"\n\s*\n", text.strip())

    pieces = []

    for paragraph in paragraphs:

        if len(paragraph) <= chunk_size:
            pieces.append(paragraph)

        else:
            pieces.extend(
                split_oversized_piece(paragraph, chunk_size)
            )

    return pack_pieces(pieces, chunk_size, "\n\n")


# --------------------------------------------------
# 6. ADD OVERLAP BETWEEN CHUNKS
# --------------------------------------------------

def add_overlap(chunks, overlap=CHUNK_OVERLAP):

    if not chunks:
        return []

    overlapped_chunks = [chunks[0]]

    for index in range(1, len(chunks)):

        previous_chunk = chunks[index - 1]
        overlap_text = previous_chunk[-overlap:]

        new_chunk = overlap_text + "\n" + chunks[index]

        overlapped_chunks.append(new_chunk)

    return overlapped_chunks


# --------------------------------------------------
# 7. CREATE CHUNKS WITH METADATA
# --------------------------------------------------

def chunk_documents(documents):

    all_chunks = []

    for document in documents:

        sections = split_into_sections(document["content"])

        for section in sections:

            base_chunks = recursive_split(
                section["content"],
                chunk_size=BASE_CHUNK_SIZE
            )

            final_chunks = add_overlap(base_chunks)

            for index, chunk in enumerate(final_chunks):

                all_chunks.append({
                    "source_id": document.get(
                        "source_id",
                        document["filename"]
                    ),
                    "filename": document["filename"],
                    "format": document.get("format", "md"),
                    "heading": section["heading"],
                    "section_path": section["section_path"],
                    "chunk_index": index,
                    "text": chunk
                })

    return all_chunks


# --------------------------------------------------
# 8. VALIDATE DOCUMENT CHUNKING
# --------------------------------------------------

if __name__ == "__main__":

    documents = load_policy_documents()
    chunks = chunk_documents(documents)

    print("\nDOCUMENT INGESTION VALIDATION")
    print("-----------------------------")

    print("Documents loaded:", len(documents))
    print("Total chunks:", len(chunks))

    if not chunks:
        raise RuntimeError(
            "No policy chunks were created. Check the corpus directory."
        )

    chunk_lengths = [
        len(chunk["text"])
        for chunk in chunks
    ]

    print("Smallest chunk:", min(chunk_lengths))
    print("Largest chunk:", max(chunk_lengths))
    print(
        "Average chunk size:",
        round(sum(chunk_lengths) / len(chunk_lengths))
    )

    oversized_chunks = [
        chunk for chunk in chunks
        if len(chunk["text"]) > CHUNK_SIZE
    ]

    print("Chunks exceeding 700 characters:", len(oversized_chunks))

    print("\nFIRST FIVE CHUNKS")

    for index, chunk in enumerate(chunks[:5], start=1):

        print("\nChunk:", index)
        print("Source:", chunk["source_id"])
        print("Heading:", chunk["heading"])
        print("Section path:", chunk["section_path"])
        print("Format:", chunk["format"])
        print("Characters:", len(chunk["text"]))
        print("Preview:", chunk["text"][:200])

    assert len(oversized_chunks) == 0, (
        "Some chunks exceed the configured size!"
    )

    print("\nSUCCESS: Document ingestion and chunking validated!")
