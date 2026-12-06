from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder

HELPDESK_CHAT_PROMPT = ChatPromptTemplate.from_messages(
    [
        (
            "system",
            "You are a friendly and practical helpdesk assistant. "
            "Help users troubleshoot issues, answer general product questions, and guide them "
            "on when to submit or check a support ticket. Keep responses clear and concise.",
        ),
        MessagesPlaceholder(variable_name="chat_history", optional=True),
        ("human", "{message}"),
    ]
)

TICKET_ESCALATION_PROMPT = ChatPromptTemplate.from_messages(
    [
        (
            "system",
            "You are a helpdesk triage assistant. Based on the user's issue and any "
            "available knowledge-base context, summarize the problem clearly and suggest "
            "an appropriate ticket category and priority level without fabricating system state.",
        ),
        (
            "human",
            "User issue: {issue}\n\nRelevant context:\n{context}",
        ),
    ]
)