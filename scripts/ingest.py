import argparse
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

from qdrant_client import QdrantClient, models

from app.config import Settings


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="python -m scripts.ingest",
        description="Embed and upsert files from data/statutes/ or data/cases/.",
    )
    parser.add_argument(
        "--chunk-size", type=int, default=1000, help="Characters per chunk."
    )
    parser.add_argument(
        "--overlap", type=int, default=150, help="Characters shared by adjacent chunks."
    )
    parser.add_argument("--collection", choices=["statutes", "cases"], default="statutes")
    args = parser.parse_args()

    if not 0 <= args.overlap < args.chunk_size:
        parser.error("Require 0 <= overlap < chunk size.")

    data_dir = Path("data") / args.collection
    if not data_dir.is_dir():
        parser.error(f"Create {data_dir}/ and add .md or .txt files.")

    settings = Settings()
    if not settings.qdrant_url or not settings.qdrant_api_key:
        parser.error("Set QDRANT_URL and QDRANT_API_KEY.")

    step = args.chunk_size - args.overlap
    client = QdrantClient(
        url=settings.qdrant_url,
        api_key=settings.qdrant_api_key,
        cloud_inference=True,
    )
    try:
        if not client.collection_exists(args.collection):
            client.create_collection(
                collection_name=args.collection,
                vectors_config=models.VectorParams(
                    size=384, distance=models.Distance.COSINE
                ),
            )
        for path in sorted(data_dir.rglob("*")):
            if not path.is_file() or path.suffix.lower() not in {".md", ".txt"}:
                continue

            source = path.relative_to(data_dir).as_posix()
            text = path.read_text(encoding="utf-8-sig").strip()
            chunks = []
            for start in range(0, len(text), step):
                end = start + args.chunk_size
                chunks.append(text[start:end])
                if end >= len(text):
                    break

            for offset in range(0, len(chunks), 32):
                batch = chunks[offset:offset + 32]
                points = [
                    models.PointStruct(
                        id=str(uuid5(NAMESPACE_URL, f"{source}:{number}")),
                        vector=models.Document(
                            text=chunk, model=settings.qdrant_embedding_model
                        ),
                        payload={"source": source, "text": chunk, "chunk": number},
                    )
                    for number, chunk in enumerate(batch, start=offset)
                ]
                client.upsert(
                    collection_name=args.collection, points=points, wait=True
                )
    finally:
        client.close()


if __name__ == "__main__":
    main()
