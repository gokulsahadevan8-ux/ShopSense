
from app.rag.search_policies import get_retriever, close_retriever


def main():

    print("\nSHOPSENSE RETRIEVAL EXPERIMENT")
    print("-----------------------------")

    customer_question = input("\nEnter customer complaint: ")

    if not customer_question.strip():
        print("Please enter a valid complaint.")
        return

    try:
        retriever = get_retriever()

        # 1. DENSE SEARCH
        print("\n\n========== DENSE SEARCH ==========")

        dense_results = retriever.dense_search(
            customer_question,
            top_k=20
        )

        for rank, result in enumerate(dense_results, start=1):
            chunk = result["chunk"]

            print(f"\nRank: {rank}")
            print("Dense Score:", round(result["dense_score"], 4))
            print("Source:", chunk["source_id"])
            print("Heading:", chunk["heading"])
            print("Policy Text:", chunk["text"])

        # 2. BM25 SEARCH
        print("\n\n========== BM25 SEARCH ==========")

        bm25_results = retriever.bm25_search(
            customer_question,
            top_k=20
        )

        for rank, result in enumerate(bm25_results, start=1):
            chunk = result["chunk"]

            print(f"\nRank: {rank}")
            print("BM25 Score:", round(result["bm25_score"], 4))
            print("Source:", chunk["source_id"])
            print("Heading:", chunk["heading"])
            print("Policy Text:", chunk["text"])

        # 3. RRF RANKING
        print("\n\n========== RRF RANKING ==========")

        fused_rankings, chunk_lookup = (
            retriever.retrieve_rrf_candidates(customer_question)
        )

        for rank, (chunk_id, score) in enumerate(
            fused_rankings, start=1
        ):
            chunk = chunk_lookup[chunk_id]

            print(f"\nRank: {rank}")
            print("RRF Score:", round(score, 5))
            print("Source:", chunk["source_id"])
            print("Heading:", chunk["heading"])
            print("Policy Text:", chunk["text"])

        print("\nTotal unique RRF candidates:", len(fused_rankings))

    finally:
        close_retriever()


if __name__ == "__main__":
    main()
