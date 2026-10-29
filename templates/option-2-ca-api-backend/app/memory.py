"""Memory & Context State Management for Option 2 CA API Backend.

Supports all three state/context patterns documented in the OKF Bundle
(`memory/ca_api_session_and_context.md`):
1. `stateful`: Cloud-persisted `ConversationReference` (`projects/*/locations/global/conversations/*`).
2. `stateless_agent`: Published `DataAgentContext` + client-managed sliding window `messages`.
3. `inline`: Ephemeral `InlineContext` + client-managed sliding window `messages` + dynamic
   semantic few-shot `ExampleQuery` injection.
"""

from __future__ import annotations

from collections import defaultdict
from typing import Literal, Optional
from google.cloud import geminidataanalytics

from app.agent_manager import build_conversation_options, build_datasource_references
from app.auth import build_looker_credentials, get_data_chat_client
from app.config import Settings, settings


class ConversationMemoryManager:
    """Manages Stateful ConversationReferences and Stateless sliding-window message history."""

    def __init__(self, cfg: Settings = settings) -> None:
        self.cfg = cfg
        # Persistent multi-turn memory is managed natively by the CA API in `stateful` mode
        # (`projects/*/locations/global/conversations/*` and Looker `/api/4.0/conversations/*`).
        # This dict holds ephemeral sliding-window history only when callers explicitly request `stateless_agent` or `inline` mode.
        self._stateless_history: dict[str, list[geminidataanalytics.Message]] = (
            defaultdict(list)
        )

    def create_cloud_conversation(
        self,
        conversation_id: Optional[str] = None,
        agent_id: Optional[str] = None,
        user_google_access_token: Optional[str] = None,
    ) -> geminidataanalytics.Conversation:
        """Create a cloud-persisted Conversation resource in `locations/global`."""
        client = get_data_chat_client(user_google_access_token)
        target_agent_id = agent_id or self.cfg.ca_data_agent_id
        global_parent = f"projects/{self.cfg.gcp_project_id}/locations/global"
        agent_path = f"{global_parent}/dataAgents/{target_agent_id}"

        return client.create_conversation(
            request=geminidataanalytics.CreateConversationRequest(
                parent=global_parent,
                conversation_id=conversation_id,
                conversation=geminidataanalytics.Conversation(
                    agents=[agent_path],
                ),
            )
        )

    def list_cloud_conversation_messages(
        self,
        conversation_id: str,
        user_google_access_token: Optional[str] = None,
    ) -> list[geminidataanalytics.Message]:
        """List persisted turns from a stateful Conversation."""
        client = get_data_chat_client(user_google_access_token)
        conv_name = (
            f"projects/{self.cfg.gcp_project_id}/locations/global/"
            f"conversations/{conversation_id}"
        )
        pager = client.list_messages(
            request=geminidataanalytics.ListMessagesRequest(parent=conv_name)
        )
        return [item.message for item in pager]

    def delete_cloud_conversation(
        self,
        conversation_id: str,
        user_google_access_token: Optional[str] = None,
    ) -> None:
        """Explicitly delete a cloud-persisted Conversation thread (GDPR / right-to-erasure)."""
        client = get_data_chat_client(user_google_access_token)
        conv_name = (
            f"projects/{self.cfg.gcp_project_id}/locations/global/"
            f"conversations/{conversation_id}"
        )
        client.delete_conversation(name=conv_name)

    def append_stateless_turn(
        self,
        conversation_id: str,
        user_question: str,
        final_agent_text: str,
    ) -> None:
        """Append a completed turn to the client-managed stateless sliding window."""
        history = self._stateless_history[conversation_id]
        history.append(
            geminidataanalytics.Message(
                user_message=geminidataanalytics.UserMessage(text=user_question)
            )
        )
        if final_agent_text:
            history.append(
                geminidataanalytics.Message(
                    system_message=geminidataanalytics.SystemMessage(
                        text=geminidataanalytics.TextMessage(
                            parts=[final_agent_text],
                            text_type=geminidataanalytics.TextMessage.TextType.FINAL_RESPONSE,
                        )
                    )
                )
            )
        max_messages = self.cfg.ca_max_history_turns * 2
        if len(history) > max_messages:
            self._stateless_history[conversation_id] = history[-max_messages:]

    def build_chat_request(
        self,
        question: str,
        conversation_id: str,
        agent_id: Optional[str] = None,
        thinking_mode: Optional[Literal["UNSPECIFIED", "FAST", "THINKING"]] = None,
        looker_user_access_token: Optional[str] = None,
        mode: Optional[Literal["stateful", "stateless_agent", "inline"]] = None,
    ) -> geminidataanalytics.ChatRequest:
        """Construct the appropriate `ChatRequest` using server configuration (`self.cfg`).

        Architectural settings (`ca_default_mode`, `ca_datasource_type`, `ca_system_instruction`,
        `looker_enable_dev_mode`) are read from environment configuration (`self.cfg`) rather than
        exposed in client request bodies.
        """
        active_mode = mode or self.cfg.ca_default_mode
        target_agent_id = agent_id or self.cfg.ca_data_agent_id
        active_datasource = self.cfg.ca_datasource_type
        active_thinking = (thinking_mode or self.cfg.ca_thinking_mode).upper()
        thinking_enum = (
            geminidataanalytics.ChatRequest.ThinkingMode.FAST
            if active_thinking == "FAST"
            else (
                geminidataanalytics.ChatRequest.ThinkingMode.THINKING
                if active_thinking == "THINKING"
                else geminidataanalytics.ChatRequest.ThinkingMode.THINKING_MODE_UNSPECIFIED
            )
        )
        looker_settings = (
            geminidataanalytics.LookerSettings(enable_dev_mode=True)
            if active_datasource == "looker" and self.cfg.looker_enable_dev_mode
            else None
        )

        current_user_msg = geminidataanalytics.Message(
            user_message=geminidataanalytics.UserMessage(text=question)
        )
        looker_creds = (
            build_looker_credentials(
                self.cfg,
                looker_user_access_token,
                force_looker=(active_datasource == "looker"),
            )
            if active_datasource == "looker"
            else None
        )

        if active_mode == "stateful":
            # Stateful mode requires `global` location
            global_parent = f"projects/{self.cfg.gcp_project_id}/locations/global"
            return geminidataanalytics.ChatRequest(
                parent=global_parent,
                messages=[current_user_msg],
                credentials=looker_creds,
                thinking_mode=thinking_enum,
                looker_settings=looker_settings,
                conversation_reference=geminidataanalytics.ConversationReference(
                    conversation=f"{global_parent}/conversations/{conversation_id}",
                    data_agent_context=geminidataanalytics.DataAgentContext(
                        data_agent=f"{global_parent}/dataAgents/{target_agent_id}",
                        context_version=(
                            geminidataanalytics.DataAgentContext.ContextVersion.PUBLISHED
                            if self.cfg.ca_context_version == "PUBLISHED"
                            else geminidataanalytics.DataAgentContext.ContextVersion.STAGING
                        ),
                    ),
                ),
            )

        # For stateless_agent and inline modes, replay sliding-window history + current user message
        prior_messages = list(self._stateless_history.get(conversation_id, []))
        prior_messages.append(current_user_msg)

        if active_mode == "stateless_agent":
            return geminidataanalytics.ChatRequest(
                parent=self.cfg.parent,
                messages=prior_messages,
                credentials=looker_creds,
                thinking_mode=thinking_enum,
                looker_settings=looker_settings,
                data_agent_context=geminidataanalytics.DataAgentContext(
                    data_agent=f"{self.cfg.parent}/dataAgents/{target_agent_id}",
                    context_version=(
                        geminidataanalytics.DataAgentContext.ContextVersion.PUBLISHED
                        if self.cfg.ca_context_version == "PUBLISHED"
                        else geminidataanalytics.DataAgentContext.ContextVersion.STAGING
                    ),
                ),
            )

        # Mode 3: Stateless Inline Context configured via environment settings (`self.cfg`).
        return geminidataanalytics.ChatRequest(
            parent=self.cfg.parent,
            messages=prior_messages,
            credentials=looker_creds,
            thinking_mode=thinking_enum,
            looker_settings=looker_settings,
            inline_context=geminidataanalytics.Context(
                system_instruction=self.cfg.ca_system_instruction,
                datasource_references=build_datasource_references(self.cfg),
                options=build_conversation_options(self.cfg),
            ),
        )


memory_manager = ConversationMemoryManager()


