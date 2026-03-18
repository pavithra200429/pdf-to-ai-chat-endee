import { auth } from "@clerk/nextjs/server";
import { adminDb } from "@/firebaseAdmin";

export async function generateEmbeddingsInEndeeVectorStore(docId: string) {
  const { userId } = await auth();
  if (!userId) {
    throw new Error("Unauthorized");
  }

  const pythonBackendUrl =
    process.env.PYTHON_BACKEND_URL ?? "http://127.0.0.1:8000";

  const firebaseRef = await adminDb
    .collection("users")
    .doc(userId)
    .collection("files")
    .doc(docId)
    .get();

  const downloadUrl = firebaseRef.data()?.downloadUrl;
  if (!downloadUrl) {
    throw new Error("Download URL not found");
  }

  const response = await fetch(`${pythonBackendUrl}/index_from_url`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify({
      doc_id: docId,
      download_url: downloadUrl,
    }),
  });

  if (!response.ok) {
    const text = await response.text();
    throw new Error(`Failed to index PDF in Endee: ${response.status} ${text}`);
  }
}
