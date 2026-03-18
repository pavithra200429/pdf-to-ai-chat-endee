import { createStuffDocumentsChain } from "@langchain/classic/chains/combine_documents";
import { createHistoryAwareRetriever } from "@langchain/classic/chains/history_aware_retriever";
import { createRetrievalChain } from "@langchain/classic/chains/retrieval";
import { Document } from "@langchain/core/documents";
import { ChatPromptTemplate } from "@langchain/core/prompts";
import { BaseRetriever } from "@langchain/core/retrievers";

import { model } from "@/lib/langchain";
import fetchMessagesFromDB from "./fetchMessagesFromDB";
import { generateEmbeddingsInEndeeVectorStore } from "./generateEmbeddingsInPVS";

class FilteredRetriever extends BaseRetriever {
  lc_namespace = ["custom", "filtered_retriever"];

  private retriever: BaseRetriever;

  constructor(retriever: BaseRetriever) {
    super();
    this.retriever = retriever;
  }

  async _getRelevantDocuments(query: string): Promise<Document[]> {
    if (!query || typeof query !== "string") {
      console.warn("Invalid query received, using empty string");
      query = "";
    }

    const docs = await this.retriever.invoke(query);

    return docs.filter(
      (doc: Document) =>
        doc?.pageContent &&
        typeof doc.pageContent === "string" &&
        doc.pageContent.trim().length > 0,
    );
  }
}

class EndeeBackendRetriever extends BaseRetriever {
  lc_namespace = ["custom", "endee_backend_retriever"];

  private docId: string;
  private topK: number;

  constructor(docId: string, topK: number) {
    super();
    this.docId = docId;
    this.topK = topK;
  }

  async _getRelevantDocuments(query: string): Promise<Document[]> {
    const pythonBackendUrl =
      process.env.PYTHON_BACKEND_URL ?? "http://127.0.0.1:8000";

    const response = await fetch(`${pythonBackendUrl}/search`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify({
        query,
        top_k: this.topK,
        pdf_id: this.docId,
      }),
    });

    if (!response.ok) {
      const text = await response.text();
      throw new Error(`Endee search failed: ${response.status} ${text}`);
    }

    const data = (await response.json()) as {
      query: string;
      results: Array<{ id: string; similarity: number; meta_text: string }>;
    };

    const docs: Document[] = [];
    for (const r of data.results ?? []) {
      const pageContent = r.meta_text ?? "";
      if (!pageContent || typeof pageContent !== "string") continue;
      if (pageContent.trim().length === 0) continue;

      docs.push(
        new Document({
          pageContent,
          metadata: {
            id: r.id,
            similarity: r.similarity,
            docId: this.docId,
          },
        }),
      );
    }

    return docs;
  }
}

async function generateLangchainResponse(docId: string, question: string) {
  if (
    !question ||
    typeof question !== "string" ||
    question.trim().length === 0
  ) {
    throw new Error("Question must be a non-empty string");
  }

  // Ensure embeddings exist (this will index into Endee via the Python backend)
  await generateEmbeddingsInEndeeVectorStore(docId);

  console.log("---Creating a retrieval chain---");
  const baseRetriever = new EndeeBackendRetriever(docId, 4);
  const retriever = new FilteredRetriever(baseRetriever);

  const chatHistory = await fetchMessagesFromDB(docId);

  const validChatHistory = chatHistory.filter(
    (msg) =>
      msg?.content &&
      (typeof msg.content === "string" || Array.isArray(msg.content)),
  );

  console.log("---Creating a Prompt Template ---");
  const historyAwarePrompt = ChatPromptTemplate.fromMessages([
    ...validChatHistory,
    ["user", "{input}"],
    [
      "user",
      "Given the above conversation, generate a search query to look up in order to get information relevant to the conversation.",
    ],
  ]);

  console.log("---Create a history aware retrieval chain---");
  const historyAwareRetrieverChain = await createHistoryAwareRetriever({
    llm: model,
    retriever,
    rephrasePrompt: historyAwarePrompt,
  });

  console.log("---Defining a prompt template for answering questions---");

  const historyAwareAnswerPrompt = ChatPromptTemplate.fromMessages([
    [
      "system",
      "You are a helpful assistant that can answer questions based on the below provided context:\n\n{context}",
    ],

    ...validChatHistory,

    ["user", "{input}"],
  ]);

  console.log("---Creating a document combining chain---");
  const historyAwareCombineDocsChain = await createStuffDocumentsChain({
    llm: model,
    prompt: historyAwareAnswerPrompt,
  });

  console.log("---Creating a final chain---");
  const conversationalRetriervalChain = await createRetrievalChain({
    retriever: historyAwareRetrieverChain,
    combineDocsChain: historyAwareCombineDocsChain,
  });

  console.log("---Running the final sample chain---");
  const reply = await conversationalRetriervalChain.invoke({
    input: question,
  });

  console.log("---Reply generated successfully---");
  return reply.answer;
}

export default generateLangchainResponse;
