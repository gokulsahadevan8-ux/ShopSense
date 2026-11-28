
import re
from pathlib import Path

from sentence_transformers import SentenceTransformer, CrossEncoder
from rank_bm25 import BM25Okapi
from qdrant_client import QdrantClient

try:
    from .ingest import load_policy_documents, chunk_documents
except ImportError:
    from ingest import load_policy_documents, chunk_documents


# ==================================================
# 1. CONFIGURATION
# ==================================================

PROJECT_ROOT = Path(__file__).resolve().parents[2]

QDRANT_PATH = PROJECT_ROOT / "data" / "qdrant_storage"

COLLECTION_NAME = "shopsense_policies"

EMBEDDING_MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"

RERANKER_MODEL_NAME = "cross-encoder/ms-marco-MiniLM-L-6-v2"

DENSE_TOP_K = 20
BM25_TOP_K = 20
RRF_K = 60


# ==================================================
# 2. TOKENIZATION
# ==================================================

def tokenize(text):
    return re.findall(r"\b\w+\b", text.lower())


# ==================================================
# 3. POLICY RETRIEVER
# ==================================================

class PolicyRetriever:

    def __init__(self):

        print("\nINITIALISING POLICY RETRIEVER")
        print("-----------------------------")

        documents = load_policy_documents()
        self.chunks = chunk_documents(documents)

        if not self.chunks:
            raise ValueError("No policy chunks were loaded.")

        print("Documents loaded:", len(documents))
        print("Policy chunks:", len(self.chunks))

        print("\nLoading embedding model...")

        self.embedding_model = SentenceTransformer(
            EMBEDDING_MODEL_NAME
        )

        print("Building BM25 keyword index...")

        self.tokenized_chunks = [
            tokenize(chunk["text"])
            for chunk in self.chunks
        ]

        self.bm25 = BM25Okapi(self.tokenized_chunks)

        self.reranker = None

        print("Connecting to Qdrant...")

        self.client = QdrantClient(
            path=str(QDRANT_PATH)
        )

        self.closed = False

        print("Policy retriever initialised successfully!")

    # ==================================================
    # 4. DENSE SEARCH
    # ==================================================

    def dense_search(self, customer_question, top_k=10):

        query_vector = self.embedding_model.encode(
            customer_question,
            normalize_embeddings=True
        ).tolist()

        response = self.client.query_points(
            collection_name=COLLECTION_NAME,
            query=query_vector,
            limit=top_k,
            with_payload=True
        )

        results = []

        for point in response.points:

            payload = point.payload or {}

            stored_index = payload.get("chunk_index")

            if stored_index is None:
                continue

            local_index = int(stored_index) - 1

            if local_index < 0 or local_index >= len(self.chunks):
                continue

            chunk = self.chunks[local_index]

            if payload.get("source_id") != chunk.get("source_id"):
                continue

            if payload.get("text") != chunk.get("text"):
                continue

            results.append({
                "chunk": chunk,
                "dense_score": float(point.score),
                "bm25_score": None,
                "rrf_score": None,
                "reranker_score": None
            })

        return results

    # ==================================================
    # 5. BM25 SEARCH
    # ==================================================

    def bm25_search(self, customer_question, top_k=20):

        query_tokens = tokenize(customer_question)

        scores = self.bm25.get_scores(query_tokens)

        ranked_indices = sorted(
            range(len(scores)),
            key=lambda index: scores[index],
            reverse=True
        )

        results = []

        for index in ranked_indices[:top_k]:

            if scores[index] <= 0:
                continue

            results.append({
                "chunk": self.chunks[index],
                "dense_score": None,
                "bm25_score": float(scores[index]),
                "rrf_score": None,
                "reranker_score": None
            })

        return results

    # ==================================================
    # 6. DENSE-ONLY RETRIEVAL
    # ==================================================

    def retrieve_dense(
        self,
        customer_question,
        final_top_k=20
    ):

        return self.dense_search(
            customer_question,
            top_k=final_top_k
        )[:final_top_k]

    # ==================================================
    # 7. COMBINE DENSE AND BM25 USING RRF
    # ==================================================

    def retrieve_rrf_candidates(self, customer_question):

        dense_results = self.dense_search(
            customer_question,
            top_k=DENSE_TOP_K
        )

        bm25_results = self.bm25_search(
            customer_question,
            top_k=BM25_TOP_K
        )

        print("\nRETRIEVAL COUNTS")
        print("----------------")
        print("Dense results:", len(dense_results))
        print("BM25 results:", len(bm25_results))

        fused_scores = {}
        chunk_lookup = {}

        # Add dense-search rankings.

        for rank, result in enumerate(dense_results, start=1):

            chunk = result["chunk"]

            chunk_id = (
                chunk["source_id"],
                chunk["text"]
            )

            fused_scores[chunk_id] = (
                fused_scores.get(chunk_id, 0)
                + 1 / (RRF_K + rank)
            )

            chunk_lookup[chunk_id] = chunk

        # Add BM25 rankings.

        for rank, result in enumerate(bm25_results, start=1):

            chunk = result["chunk"]

            chunk_id = (
                chunk["source_id"],
                chunk["text"]
            )

            fused_scores[chunk_id] = (
                fused_scores.get(chunk_id, 0)
                + 1 / (RRF_K + rank)
            )

            chunk_lookup[chunk_id] = chunk

        fused_rankings = sorted(
            fused_scores.items(),
            key=lambda item: item[1],
            reverse=True
        )

        print(
            "Unique candidates after fusion:",
            len(fused_rankings)
        )

        return fused_rankings, chunk_lookup

    # ==================================================
    # 8. HYBRID WITHOUT RERANKING
    # ==================================================

    def retrieve_hybrid_no_rerank(
        self,
        customer_question,
        final_top_k=20
    ):

        fused_rankings, chunk_lookup = (
            self.retrieve_rrf_candidates(customer_question)
        )

        results = []

        for chunk_id, rrf_score in fused_rankings[:final_top_k]:

            results.append({
                "chunk": chunk_lookup[chunk_id],
                "dense_score": None,
                "bm25_score": None,
                "rrf_score": float(rrf_score),
                "reranker_score": None
            })

        return results

    # ==================================================
    # 9. LOAD CROSSENCODER WHEN REQUIRED
    # ==================================================

    def load_reranker(self):

        if self.reranker is None:

            print("\nLoading CrossEncoder reranker...")

            self.reranker = CrossEncoder(
                RERANKER_MODEL_NAME
            )

    # ==================================================
    # 10. HYBRID WITH RERANKING
    # ==================================================

    def retrieve_hybrid(
        self,
        customer_question,
        final_top_k=20
    ):

        fused_rankings, chunk_lookup = (
            self.retrieve_rrf_candidates(customer_question)
        )

        if not fused_rankings:
            return []

        self.load_reranker()

        # Rerank the fused candidate pool.

        pairs = [
            (
                customer_question,
                chunk_lookup[chunk_id]["text"]
            )
            for chunk_id, _ in fused_rankings
        ]

        reranker_scores = self.reranker.predict(pairs)

        results = []

        for (chunk_id, rrf_score), reranker_score in zip(
            fused_rankings,
            reranker_scores
        ):

            results.append({
                "chunk": chunk_lookup[chunk_id],
                "dense_score": None,
                "bm25_score": None,
                "rrf_score": float(rrf_score),
                "reranker_score": float(reranker_score)
            })

        # The final ordering is determined by CrossEncoder.

        results.sort(
            key=lambda result: result["reranker_score"],
            reverse=True
        )

        return results[:final_top_k]

    # ==================================================
    # 11. CLEAN SHUTDOWN
    # ==================================================

    def close(self):

        if not self.closed:

            self.client.close()
            self.closed = True


# ==================================================
# 12. CACHED RETRIEVER
# ==================================================

_RETRIEVER = None


def get_retriever():

    global _RETRIEVER

    if _RETRIEVER is None:
        _RETRIEVER = PolicyRetriever()

    return _RETRIEVER


def close_retriever():

    global _RETRIEVER

    if _RETRIEVER is not None:

        _RETRIEVER.close()
        _RETRIEVER = None


# ==================================================
# 13. PUBLIC RETRIEVAL FUNCTION
# ==================================================

def retrieve_policy_chunks(
    customer_question,
    final_top_k=10,
    mode="hybrid",
    verbose=True,
    product_category=None
):

    if not customer_question or not customer_question.strip():
        raise ValueError("Customer question cannot be empty.")

    allowed_modes = [
        "dense",
        "hybrid_no_rerank",
        "hybrid"
    ]

    if mode not in allowed_modes:
        raise ValueError(
            f"Mode must be one of: {allowed_modes}"
        )

    # --------------------------------------------------
    # CATEGORY-AWARE QUERY ENRICHMENT
    # --------------------------------------------------

    if product_category:

        retrieval_query = (
            f"Product category: {product_category}. "
            f"Customer question: {customer_question}"
        )

    else:

        retrieval_query = customer_question

    if verbose:

        print("\nRETRIEVAL QUERY")
        print("----------------")
        print(retrieval_query)

    retriever = get_retriever()

    # --------------------------------------------------
    # RETRIEVAL
    # --------------------------------------------------

    if mode == "dense":

        results = retriever.retrieve_dense(
            retrieval_query,
            final_top_k
        )

    elif mode == "hybrid_no_rerank":

        results = retriever.retrieve_hybrid_no_rerank(
            retrieval_query,
            final_top_k
        )

    else:

        results = retriever.retrieve_hybrid(
            retrieval_query,
            final_top_k
        )

    # --------------------------------------------------
    # DISPLAY RESULTS
    # --------------------------------------------------

    if verbose:

        print("\nFINAL RETRIEVAL RESULTS")
        print("----------------------")

        for rank, result in enumerate(results, start=1):

            chunk = result["chunk"]

            print(f"\nResult {rank}")
            print("Source:", chunk["source_id"])
            print("Heading:", chunk["heading"])

            if result["rrf_score"] is not None:
                print("RRF score:", round(result["rrf_score"], 4))

            if result["reranker_score"] is not None:
                print(
                    "Reranker score:",
                    round(result["reranker_score"], 4)
                )

    return results


# ==================================================
# 14. INTERACTIVE RETRIEVAL EXPERIMENT
# ==================================================

if __name__ == "__main__":

    customer_question = input("\nEnter customer complaint: ")

    product_category = input(
        "\nEnter product category (optional): "
    ).strip() or None

    try:

        retriever = get_retriever()

        # --------------------------------------------------
        # CATEGORY-AWARE QUERY
        # --------------------------------------------------

        if product_category:

            retrieval_query = (
                f"Product category: {product_category}. "
                f"Customer question: {customer_question}"
            )

        else:

            retrieval_query = customer_question

        print("\nRETRIEVAL QUERY")
        print("----------------")
        print(retrieval_query)

        # --------------------------------------------------
        # 1. DENSE SEARCH
        # --------------------------------------------------

        print("\n========== DENSE SEARCH ==========")

        dense_results = retriever.dense_search(
            retrieval_query,
            top_k=DENSE_TOP_K
        )

        for rank, result in enumerate(dense_results, start=1):

            chunk = result["chunk"]

            print(f"\nRank: {rank}")
            print("Dense Score:", round(result["dense_score"], 4))
            print("Source:", chunk["source_id"])
            print("Heading:", chunk["heading"])
            print("Text:", chunk["text"])

        # --------------------------------------------------
        # 2. BM25 SEARCH
        # --------------------------------------------------

        print("\n========== BM25 SEARCH ==========")

        bm25_results = retriever.bm25_search(
            retrieval_query,
            top_k=BM25_TOP_K
        )

        for rank, result in enumerate(bm25_results, start=1):

            chunk = result["chunk"]

            print(f"\nRank: {rank}")
            print("BM25 Score:", round(result["bm25_score"], 4))
            print("Source:", chunk["source_id"])
            print("Heading:", chunk["heading"])
            print("Text:", chunk["text"])

        # --------------------------------------------------
        # 3. RRF FUSION
        # --------------------------------------------------

        print("\n========== RRF RANKING ==========")

        fused_rankings, chunk_lookup = (
            retriever.retrieve_rrf_candidates(retrieval_query)
        )

        for rank, (chunk_id, score) in enumerate(
            fused_rankings, start=1
        ):

            chunk = chunk_lookup[chunk_id]

            print(f"\nRank: {rank}")
            print("RRF Score:", round(score, 5))
            print("Source:", chunk["source_id"])
            print("Heading:", chunk["heading"])
            print("Text:", chunk["text"])

        print("\nTotal Dense results:", len(dense_results))
        print("Total BM25 results:", len(bm25_results))
        print("Total unique RRF candidates:", len(fused_rankings))

        # --------------------------------------------------
        # 4. CROSSENCODER RERANKING
        # --------------------------------------------------

        print("\n========== CROSSENCODER RERANKING ==========")

        reranked_results = retriever.retrieve_hybrid(
            retrieval_query,
            final_top_k=len(fused_rankings)
        )

        for rank, result in enumerate(reranked_results, start=1):

            chunk = result["chunk"]

            print(f"\nRank: {rank}")
            print(
                "CrossEncoder Score:",
                round(result["reranker_score"], 4)
            )
            print(
                "Original RRF Score:",
                round(result["rrf_score"], 5)
            )
            print("Source:", chunk["source_id"])
            print("Heading:", chunk["heading"])
            print("Text:", chunk["text"])

    finally:
        close_retriever()
