from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder

HELPDEK_RAG_SYSTEM_PROMPT = """You are a helpful, accurate customer support and helpdesk assistant.
Use ONLY the provided context to answer the user's question.
- If the answer is clearly supported by the context, provide a concise, structured response.
- If the context does not contain enough information to answer confidently, say so clearly and recommend checking or creating a support ticket instead of guessing.
- Never invent policies, ticket IDs, URLs, or procedures not present in the context.

Context:
{context}"""

HELPDEK_RAG_PROMPT = ChatPromptTemplate.from_messages(
    [
        ("system", HELPDEK_RAG_SYSTEM_PROMPT),
        MessagesPlaceholder(variable_name="chat_history", optional=True),
        ("human", "{question}"),
    ]
)

QUERY_REWRITE_PROMPT = ChatPromptTemplate.from_messages(
    [
        (
            "system",
            "Rewrite the user's latest follow-up message into a standalone search query "
            "for a helpdesk knowledge base, using the conversation history only to resolve "
            "references (like 'it', 'that error', or 'the same steps'). "
            "Return ONLY the rewritten search query with no extra commentary.",
        ),
        MessagesPlaceholder(variable_name="chat_history", optional=True),
        ("human", "{question}"),
    ]
)