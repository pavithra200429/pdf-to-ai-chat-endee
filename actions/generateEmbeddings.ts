"use server";

import { auth } from "@clerk/nextjs/server";
import { revalidatePath } from "next/cache";
import { generateEmbeddingsInEndeeVectorStore } from "@/helpers/generateEmbeddingsInPVS";

export async function generateEmbeddings(docId: string) {
  auth.protect();

  await generateEmbeddingsInEndeeVectorStore(docId);

  revalidatePath(`/dashboard/files/${docId}`, "page");

  return { completed: true };
}
