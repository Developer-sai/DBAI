"""Project data fetching and file content extraction utilities."""
import io
import logging
import os
import re
from typing import Dict, Optional

logger = logging.getLogger("cogentai.project_utils")

_mongo_client = None
_mongo_db = None
_long_term_memory = None

MONGO_URI = os.getenv("PROJECT_MONGODB_URL", "mongodb://localhost:27017")
DB_NAME = os.getenv("PROJECT_MONGODB_DATABASE", "core")
COLLECTION_NAME = os.getenv("PROJECT_MONGODB_COLLECTION", "project")


async def get_mongo_collection():
    global _mongo_client, _mongo_db, _long_term_memory
    if _long_term_memory is not None:
        return _long_term_memory
    try:
        from motor.motor_asyncio import AsyncIOMotorClient
        _mongo_client = AsyncIOMotorClient(MONGO_URI, serverSelectionTimeoutMS=5000)
        await _mongo_client.admin.command("ping")
        _mongo_db = _mongo_client[DB_NAME]
        _long_term_memory = _mongo_db[COLLECTION_NAME]
        return _long_term_memory
    except Exception as e:
        logger.warning(f"Project MongoDB connection failed: {e}")
        return None


async def extract_docx_text(file_path_or_bytes, is_bytes: bool = False) -> str:
    try:
        import docx
        if is_bytes:
            doc = docx.Document(io.BytesIO(file_path_or_bytes))
        else:
            doc = docx.Document(file_path_or_bytes)
        return "\n".join(p.text for p in doc.paragraphs if p.text.strip())
    except Exception as e:
        logger.error(f"extract_docx_text error: {e}")
        return ""


async def extract_pdf_text(file_path_or_bytes, is_bytes: bool = False) -> str:
    # Try PyMuPDF first
    try:
        import fitz  # PyMuPDF
        if is_bytes:
            doc = fitz.open(stream=file_path_or_bytes, filetype="pdf")
        else:
            doc = fitz.open(file_path_or_bytes)
        return "\n".join(page.get_text() for page in doc)
    except Exception:
        pass
    # Fallback to pypdf
    try:
        from pypdf import PdfReader
        if is_bytes:
            reader = PdfReader(io.BytesIO(file_path_or_bytes))
        else:
            reader = PdfReader(file_path_or_bytes)
        return "\n".join(page.extract_text() or "" for page in reader.pages)
    except Exception as e:
        logger.error(f"extract_pdf_text error: {e}")
        return ""


async def extract_text_file(file_path_or_bytes, is_bytes: bool = False) -> str:
    try:
        if is_bytes:
            return file_path_or_bytes.decode("utf-8", errors="ignore")
        with open(file_path_or_bytes, encoding="utf-8", errors="ignore") as f:
            return f.read()
    except Exception as e:
        logger.error(f"extract_text_file error: {e}")
        return ""


async def fetch_project_data(user_id: str, project_id: str) -> Optional[Dict]:
    try:
        collection = await get_mongo_collection()
        if not collection:
            return None
        doc = await collection.find_one({"owner_id": user_id, "project_id": project_id})
        if not doc:
            return None

        name = doc.get("project_name", "")
        description = doc.get("description", "")
        combined_text = ""

        for file_entry in doc.get("files", []):
            content_bytes = file_entry.get("content", b"")
            file_type = file_entry.get("file_type", "").lower()
            extracted = ""
            try:
                if "pdf" in file_type:
                    extracted = await extract_pdf_text(content_bytes, is_bytes=True)
                elif "docx" in file_type or "word" in file_type:
                    extracted = await extract_docx_text(content_bytes, is_bytes=True)
                elif "txt" in file_type or "md" in file_type or "markdown" in file_type:
                    extracted = await extract_text_file(content_bytes, is_bytes=True)
            except Exception as e:
                logger.warning(f"File extraction error: {e}")
            if extracted:
                combined_text += f"\n\n--- {file_entry.get('filename', 'file')} ---\n{extracted}"

        return {"name": name, "description": description, "file_text": combined_text.strip()}
    except Exception as e:
        logger.error(f"fetch_project_data error: {e}")
        return None


async def fetch_project_details(user_id: str, project_id: str) -> Optional[Dict]:
    try:
        collection = await get_mongo_collection()
        if not collection:
            return None
        doc = await collection.find_one({"owner_id": user_id, "project_id": project_id})
        if not doc:
            return None
        return {
            "name": doc.get("project_name", ""),
            "description": doc.get("description", ""),
            "status": doc.get("status", ""),
            "visibility": doc.get("visibility", ""),
            "starred": doc.get("starred", False),
            "created_at": str(doc.get("created_at", "")),
            "updated_at": str(doc.get("updated_at", "")),
            "owner_id": doc.get("owner_id", ""),
            "project_id": doc.get("project_id", ""),
        }
    except Exception as e:
        logger.error(f"fetch_project_details error: {e}")
        return None


async def extract_key(content: str, key: str) -> Optional[str]:
    match = re.search(rf"{re.escape(key)}\s*:\s*([\w\-]+)", content)
    return match.group(1) if match else None
