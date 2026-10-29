# Memory & State Management

* [Conversational Analytics Memory Taxonomy](memory_taxonomy.md) - The four architectural tiers of agent memory: Working (Session), Episodic (Cross-Session), Semantic (Authored Context), and Procedural (Verified Queries).
* [CA API Session State & Context Modes](ca_api_session_and_context.md) - Stateful `ConversationReference` vs. stateless `DataAgentContext` and `InlineContext`, plus retention and deletion policies.
* [ADK Session Scopes & Vertex AI Agent Engine Memory Bank](agent_engine_memory_bank.md) - Managing ADK state prefixes (`Session`, `user:`, `app:`, `temp:`), `VertexAiSessionService`, and long-term `VertexAiMemoryBankService`.
* [Custom Memory Stores (AlloyDB pgvector & Firestore)](custom_memory_stores.md) - Implementing dynamic few-shot example retrieval, user KPI preferences, and feedback loops in custom backends.
