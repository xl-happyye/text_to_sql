"""
Conversation Manager
Maintains multi-turn dialogue context for Text-to-SQL.
"""

import time
from typing import List, Dict, Any, Optional


class ConversationManager:
    """Simple in-memory conversation context manager"""

    def __init__(self, max_turns: int = 5):
        self.max_turns = max_turns
        self._sessions: Dict[str, List[Dict[str, Any]]] = {}

    def get_session(self, session_id: str) -> List[Dict[str, Any]]:
        """Get conversation history for a session"""
        if session_id not in self._sessions:
            self._sessions[session_id] = []
        return self._sessions[session_id]

    def add_turn(self, session_id: str, question: str, sql: str, 
                 result: Any = None, summary: str = ""):
        """Add a new turn to the conversation"""
        history = self.get_session(session_id)
        history.append({
            'timestamp': time.time(),
            'question': question,
            'sql': sql,
            'result': result,
            'summary': summary
        })
        # Keep only recent turns
        if len(history) > self.max_turns:
            self._sessions[session_id] = history[-self.max_turns:]

    def build_context_prompt(self, session_id: str, current_question: str) -> str:
        """Build a prompt with conversation context"""
        history = self.get_session(session_id)
        if not history:
            return current_question

        context_parts = []
        for turn in history:
            context_parts.append(
                f"User: {turn['question']}\nAssistant: {turn['summary'] or turn['sql']}"
            )

        context_parts.append(f"User: {current_question}")
        return "\n\n".join(context_parts)

    def clear_session(self, session_id: str):
        """Clear a conversation session"""
        self._sessions.pop(session_id, None)


# Global conversation manager instance
_conversation_manager: Optional[ConversationManager] = None


def get_conversation_manager(max_turns: int = 5) -> ConversationManager:
    """Get or create the global conversation manager"""
    global _conversation_manager
    if _conversation_manager is None:
        _conversation_manager = ConversationManager(max_turns=max_turns)
    return _conversation_manager
