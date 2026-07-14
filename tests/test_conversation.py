"""
Tests for multi-turn conversation context management and end-to-end integration.
"""

import pytest
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from backend.conversation_manager import ConversationManager


def test_conversation_manager_add_and_get():
    """Test adding a conversation turn and retrieving history."""
    cm = ConversationManager(max_turns=5)
    cm.add_turn('session-1', 'Show all patients', 'SELECT * FROM patients;', None, '展示所有患者。')

    history = cm.get_session('session-1')
    assert len(history) == 1
    assert history[0]['question'] == 'Show all patients'
    assert history[0]['sql'] == 'SELECT * FROM patients;'


def test_conversation_manager_max_turns():
    """Test that only the most recent max_turns are kept."""
    cm = ConversationManager(max_turns=3)
    for i in range(5):
        cm.add_turn('session-1', f'Question {i}', f'SQL {i};')

    history = cm.get_session('session-1')
    assert len(history) == 3
    assert history[0]['question'] == 'Question 2'
    assert history[-1]['question'] == 'Question 4'


def test_conversation_manager_build_context():
    """Test building a context prompt from conversation history."""
    cm = ConversationManager(max_turns=5)
    cm.add_turn('session-1', 'Show all patients', 'SELECT * FROM patients;', None, '展示所有患者。')
    cm.add_turn('session-1', 'How many doctors', 'SELECT COUNT(*) FROM doctors;', [{'count': 100}], '共有 100 名医生。')

    context = cm.build_context_prompt('session-1', 'Show their appointments')
    assert 'Show all patients' in context
    assert 'How many doctors' in context
    assert '共有 100 名医生' in context
    assert 'Show their appointments' in context


def test_conversation_manager_clear_session():
    """Test clearing a conversation session."""
    cm = ConversationManager(max_turns=5)
    cm.add_turn('session-1', 'Show all patients', 'SELECT * FROM patients;')
    cm.clear_session('session-1')

    history = cm.get_session('session-1')
    assert len(history) == 0


def test_conversation_manager_isolated_sessions():
    """Test that sessions are isolated from each other."""
    cm = ConversationManager(max_turns=5)
    cm.add_turn('session-a', 'Query A', 'SQL A;')
    cm.add_turn('session-b', 'Query B', 'SQL B;')

    assert len(cm.get_session('session-a')) == 1
    assert len(cm.get_session('session-b')) == 1
    assert cm.get_session('session-a')[0]['question'] == 'Query A'


def test_conversation_context_pronoun_resolution():
    """Test that context prompt supports a follow-up pronoun-like question."""
    cm = ConversationManager(max_turns=5)
    cm.add_turn('session-1', 'Show all patients', 'SELECT * FROM patients;', None, '展示所有患者。')

    context = cm.build_context_prompt('session-1', 'What is their blood type?')
    assert 'Show all patients' in context
    assert 'What is their blood type?' in context


def test_app_conversation_context_injection():
    """Test that the Flask app injects conversation context into the converter."""
    import backend.app as app_module
    from backend.conversation_manager import ConversationManager

    captured_calls = []

    class FakeConverter:
        def convert(self, context_query):
            captured_calls.append(context_query)
            return 'SELECT * FROM patients;'

    # Isolate this test from the real converter and conversation history
    original_converter = app_module.text_to_sql
    original_cm = app_module.conversation_manager
    app_module.text_to_sql = FakeConverter()
    app_module.conversation_manager = ConversationManager(max_turns=5)

    app = app_module.app
    client = app.test_client()

    try:
        response1 = client.post('/api/query', json={
            'query': 'Show all patients',
            'session_id': 'test-session'
        })
        assert response1.status_code == 200
        data1 = response1.get_json()
        assert data1['success'] is True

        response2 = client.post('/api/query', json={
            'query': 'How many are there',
            'session_id': 'test-session'
        })
        assert response2.status_code == 200
        data2 = response2.get_json()
        assert data2['success'] is True

        assert len(captured_calls) == 2
        first_query = captured_calls[0]
        second_query = captured_calls[1]

        # The second query should contain context from the first turn
        assert 'Show all patients' in second_query
        assert 'How many are there' in second_query
    finally:
        app_module.text_to_sql = original_converter
        app_module.conversation_manager = original_cm


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
