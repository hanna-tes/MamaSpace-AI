"""Build the clinical knowledge base from PDFs in ./data.

Run on your laptop (not on Render):
    pip install -r requirements-ingest.txt
    python ingest.py

Reads DATABASE_URL from your environment / .env file. Never paste the
connection string into this file: the repository is public.
"""
import os
import sys

from dotenv import load_dotenv
from langchain_community.document_loaders import PyPDFDirectoryLoader
from langchain_community.vectorstores import PGVector
from langchain_huggingface import HuggingFaceEmbeddings
from langchain_text_splitters import RecursiveCharacterTextSplitter

load_dotenv()

db_url = os.getenv("DATABASE_URL")
if not db_url:
    sys.exit("❌ DATABASE_URL is not set. Add it to backend/.env")
if db_url.startswith("postgresql://"):
    db_url = "postgresql+psycopg2://" + db_url[len("postgresql://"):]

print("📂 Loading and chunking PDFs...")
docs = PyPDFDirectoryLoader("./data").load()
if not docs:
    sys.exit("❌ No PDFs found in ./data. Add your PDFs and try again.")

chunks = RecursiveCharacterTextSplitter(chunk_size=1000, chunk_overlap=200).split_documents(docs)
print(f"✅ Created {len(chunks)} chunks.")

print("🧠 Loading embedding model...")
# Must stay the same model the API uses (config.embedding_model).
embeddings = HuggingFaceEmbeddings(model_name="sentence-transformers/all-MiniLM-L6-v2")

print("💾 Storing embeddings in PostgreSQL...")
PGVector.from_documents(
    documents=chunks,
    embedding=embeddings,
    connection_string=db_url,
    collection_name=os.getenv("COLLECTION_NAME", "mamaspace_docs"),
    pre_delete_collection=True,  # re-running replaces the old chunks instead of duplicating them
)
print("🎉 Ingestion complete!")
