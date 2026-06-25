"""
STM Service - Short Term Memory Management
FastAPI Compatible Version

Manages in-session conversation context.
"""

from typing import List, Dict, Optional


# ============================================================
# ADD TURN TO STM
# ============================================================

def add_to_stm(
    stm_context: List[Dict],
    user_question: str,
    assistant_answer: str,
    max_turns: int = 5
) -> None:
    """
    Adds a Q&A turn to STM.
    Keeps only last `max_turns` entries.
    """

    stm_context.append({
        "question": user_question,
        "answer": assistant_answer[:1000]  # truncate long answers
    })

    if len(stm_context) > max_turns:
        stm_context.pop(0)


# ============================================================
# GET CONVERSATION SUMMARY
# ============================================================

def get_conversation_summary(stm_context: List[Dict]) -> str:
    """
    Creates readable summary of recent conversation.
    """

    if not stm_context:
        return ""

    summary_parts = []

    for i, turn in enumerate(stm_context, 1):
        summary_parts.append(f"Turn {i}:")
        summary_parts.append(f"User asked: {turn['question']}")
        summary_parts.append(f"Assistant responded about: {turn['answer'][:200]}...")
        summary_parts.append("")

    return "\n".join(summary_parts)


# ============================================================
# REFRAME QUESTION USING CONTEXT
# ============================================================

def reframe_question_with_context(
    llm,
    current_question: str,
    stm_context: List[Dict],
    country: str,
    sector: str
) -> str:
    """
    Reframes follow-up questions into standalone questions.
    """

    if not stm_context:
        return current_question

    conversation_history = []

    for turn in stm_context[-3:]:  # last 3 turns
        conversation_history.append(f"User: {turn['question']}")
        conversation_history.append(f"Assistant: {turn['answer'][:300]}...")

    history_text = "\n".join(conversation_history)

    reframe_prompt = f"""
You are maintaining conversational continuity.

Recent Conversation:
{history_text}

Current User Question: "{current_question}"

Context: {country}'s {sector} sector

Task:
If the question references previous discussion, rewrite it as a standalone question.
If already standalone, return it unchanged.

Reframed Question:
"""

    try:
        result = llm.invoke(reframe_prompt)
        reframed = result.content.strip()

        reframed = reframed.replace("Reframed Question:", "").strip()
        reframed = reframed.strip('"').strip("'").strip()

        if not reframed or len(reframed) < 5:
            return current_question

        return reframed

    except Exception:
        return current_question


# ============================================================
# CREATE CONTEXTUAL PROMPT
# ============================================================

def create_contextualized_prompt(
    base_prompt: str,
    rag_context: str,
    question: str,
    country: str,
    sector: str,
    conversation_context: str
) -> str:
    """
    Creates final prompt combining RAG + conversation history.
    """

    if not conversation_context:
        return base_prompt.format(
            context=rag_context,
            question=question,
            country=country,
            sector=sector
        )

    enhanced_template = f"""
You are a professional Compliance Knowledge Assistant.

Recent Conversation Context:
{conversation_context}

Current Question:
"{question}"

Primary Source (RAG Context):
{rag_context}

Rules:
- Answer directly without filler.
- Use structured paragraphs.
- No mention of "document" or "context".
- Do NOT start with country/sector phrase.
- Maintain natural flow.

User Country: {country}
User Sector: {sector}

Answer:
"""

    return enhanced_template


# ============================================================
# UPDATE STM WHEN TURN REMOVED
# ============================================================

def update_stm_context(
    stm_context: List[Dict],
    removed_index: int
) -> None:
    """
    Updates STM when a chat turn is removed.
    """

    stm_index = removed_index // 2

    if 0 <= stm_index < len(stm_context):
        stm_context.pop(stm_index)


# ============================================================
# CLEAR STM
# ============================================================

def clear_stm(stm_context: List[Dict]) -> None:
    """
    Clears entire STM.
    """

    stm_context.clear()


# ============================================================
# GET STM SIZE
# ============================================================

def get_stm_size(stm_context: List[Dict]) -> int:
    """
    Returns number of STM turns.
    """

    return len(stm_context)


# ============================================================
# GET LAST TURN
# ============================================================

def get_last_turn(stm_context: List[Dict]) -> Optional[Dict]:
    """
    Returns last conversation turn.
    """

    if not stm_context:
        return None

    return stm_context[-1]