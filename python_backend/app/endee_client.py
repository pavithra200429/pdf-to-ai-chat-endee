from __future__ import annotations

import json
from typing import Any, Dict, List, Optional

import msgpack
import requests

from .config import settings


class EndeeClient:
    def __init__(self) -> None:
        self.base_url = settings.endee_base_url
        self.auth_token = settings.endee_auth_token

    def _headers(self, content_type: str = "application/json") -> Dict[str, str]:
        headers: Dict[str, str] = {"Content-Type": content_type}
        if self.auth_token:
            headers["Authorization"] = self.auth_token
        return headers

    def health(self) -> bool:
        url = f"{self.base_url}/api/v1/health"
        resp = requests.get(url, timeout=10)
        return resp.status_code == 200

    def create_index_if_needed(self, index_name: str, dim: int, space_type: str) -> None:
        url = f"{self.base_url}/api/v1/index/create"
        payload = {
            "index_name": index_name,
            "dim": dim,
            "space_type": space_type,
        }

        resp = requests.post(url, headers=self._headers(), json=payload, timeout=30)

        if resp.status_code == 200:
            return

        if resp.status_code == 409:
            return

        raise RuntimeError(f"Failed to create index: {resp.status_code} {resp.text}")

    def insert_vectors(self, index_name: str, vectors: List[Dict[str, Any]]) -> None:
        url = f"{self.base_url}/api/v1/index/{index_name}/vector/insert"

        resp = requests.post(url, headers=self._headers(), json=vectors, timeout=120)
        if resp.status_code == 200:
            return

        raise RuntimeError(f"Failed to insert vectors: {resp.status_code} {resp.text}")

    def search(
        self,
        index_name: str,
        query_vector: List[float],
        k: int = 5,
        include_vectors: bool = False,
        filter_array: Optional[List[Dict[str, Any]]] = None,
    ) -> List[Dict[str, Any]]:
        url = f"{self.base_url}/api/v1/index/{index_name}/search"

        payload: Dict[str, Any] = {
            "k": k,
            "vector": query_vector,
            "include_vectors": include_vectors,
        }

        if filter_array is not None:
            payload["filter"] = json.dumps(filter_array)

        resp = requests.post(url, headers=self._headers(), json=payload, timeout=60)
        if resp.status_code != 200:
            raise RuntimeError(f"Search failed: {resp.status_code} {resp.text}")

        content_type = resp.headers.get("Content-Type", "")
        if "application/msgpack" not in content_type:
            raise RuntimeError("Endee search did not return msgpack. Please check server version.")

        data = msgpack.unpackb(resp.content, raw=False)

        if isinstance(data, dict):
            results = data.get("results", [])
        elif isinstance(data, list):
            results = data
        else:
            results = []

        cleaned: List[Dict[str, Any]] = []
        for item in results:
            if isinstance(item, dict):
                similarity = item.get("similarity", 0.0)
                vector_id = item.get("id", "")
                meta_bytes = item.get("meta", b"")
                filter_value = item.get("filter", "")
            elif isinstance(item, (list, tuple)):
                # Endee packs VectorResult as an array in msgpack:
                # [similarity, id, meta, filter, norm, vector]
                similarity = item[0] if len(item) > 0 else 0.0
                vector_id = item[1] if len(item) > 1 else ""
                meta_bytes = item[2] if len(item) > 2 else b""
                filter_value = item[3] if len(item) > 3 else ""
            else:
                similarity = 0.0
                vector_id = ""
                meta_bytes = b""
                filter_value = ""

            try:
                if isinstance(meta_bytes, (bytes, bytearray)):
                    meta_text = meta_bytes.decode("utf-8")
                elif isinstance(meta_bytes, str):
                    meta_text = meta_bytes
                else:
                    meta_text = ""
            except Exception:
                meta_text = ""

            cleaned.append(
                {
                    "id": str(vector_id),
                    "similarity": float(similarity or 0.0),
                    "meta_text": meta_text,
                    "filter": filter_value,
                }
            )

        return cleaned

    def delete_vectors_by_filter(self, index_name: str, filter_array: List[Dict[str, Any]]) -> int:
        url = f"{self.base_url}/api/v1/index/{index_name}/vectors/delete"

        payload: Dict[str, Any] = {"filter": filter_array}
        resp = requests.delete(url, headers=self._headers(), json=payload, timeout=60)

        if resp.status_code != 200:
            raise RuntimeError(
                f"Failed to delete vectors: {resp.status_code} {resp.text}"
            )

        # Response body is like: "42 vectors deleted"
        text = (resp.text or "").strip()
        number = ""
        for ch in text:
            if ch.isdigit():
                number += ch
            else:
                break
        if number:
            return int(number)
        return 0
