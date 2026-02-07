"""3-stage LLM Council orchestration."""

from typing import List, Dict, Any, Tuple
from .openrouter import query_models_parallel, query_model
from .config import COUNCIL_MODELS, CHAIRMAN_MODEL


# =========================
# STAGE 1
# =========================
async def stage1_collect_responses(user_query: str) -> List[Dict[str, Any]]:
    """Collect individual responses from all council models."""
    messages = [{"role": "user", "content": user_query}]

    responses = await query_models_parallel(COUNCIL_MODELS, messages)

    results = []
    for model, response in responses.items():
        if response is not None:
            results.append({
                "model": model,
                "response": response.get("content", "")
            })

    return results


# =========================
# STAGE 2
# =========================
async def stage2_collect_rankings(
    user_query: str,
    stage1_results: List[Dict[str, Any]]
) -> Tuple[List[Dict[str, Any]], Dict[str, str]]:
    """Each model ranks anonymized responses."""

    labels = [chr(65 + i) for i in range(len(stage1_results))]  # A, B, C...
    label_to_model = {
        f"Response {label}": result["model"]
        for label, result in zip(labels, stage1_results)
    }

    responses_text = "\n\n".join([
        f"Response {label}:\n{result['response']}"
        for label, result in zip(labels, stage1_results)
    ])

    ranking_prompt = f"""You are evaluating responses to the following question.

Question:
{user_query}

Responses (anonymized):
{responses_text}

Analyze each response briefly, then provide a final ranking.

FINAL RANKING:
1. Response X
2. Response Y
"""

    messages = [{"role": "user", "content": ranking_prompt}]
    responses = await query_models_parallel(COUNCIL_MODELS, messages)

    results = []
    for model, response in responses.items():
        if response is not None:
            text = response.get("content", "")
            parsed = parse_ranking_from_text(text)
            results.append({
                "model": model,
                "ranking": text,
                "parsed_ranking": parsed
            })

    return results, label_to_model


# =========================
# STAGE 3 (CHAIRMAN)
# =========================
async def stage3_synthesize_final(
    user_query: str,
    stage1_results: List[Dict[str, Any]],
    stage2_results: List[Dict[str, Any]]
) -> Dict[str, Any]:
    """Chairman synthesizes the final answer."""

    stage1_text = "\n\n".join(
        f"Model: {r['model']}\nResponse: {r['response']}"
        for r in stage1_results
    )

    stage2_text = "\n\n".join(
        f"Model: {r['model']}\nRanking:\n{r['ranking']}"
        for r in stage2_results
    )

    # Prevent token overflow (important for 5–6 models)
    MAX_CHARS = 9000
    stage1_text = stage1_text[:MAX_CHARS]
    stage2_text = stage2_text[:MAX_CHARS]

    chairman_prompt = f"""You are the Chairman of an LLM Council.

Original Question:
{user_query}

STAGE 1 – Individual Responses:
{stage1_text}

STAGE 2 – Peer Rankings:
{stage2_text}

Produce one clear, accurate, well-structured final answer.
"""

    messages = [{"role": "user", "content": chairman_prompt}]
    response = await query_model(CHAIRMAN_MODEL, messages)

    # -------- FALLBACK (NO HARD FAIL) --------
    if response is None:
        for r in stage1_results:
            if r.get("response"):
                return {
                    "model": r["model"],
                    "response": r["response"]
                }

        return {
            "model": "error",
            "response": "No model was able to generate a response."
        }

    return {
        "model": CHAIRMAN_MODEL,
        "response": response.get("content", "")
    }


# =========================
# HELPERS
# =========================
def parse_ranking_from_text(text: str) -> List[str]:
    """Extract ranked response labels."""
    import re
    if "FINAL RANKING:" in text:
        section = text.split("FINAL RANKING:")[-1]
        matches = re.findall(r'\d+\.\s*(Response [A-Z])', section)
        return matches
    return re.findall(r'Response [A-Z]', text)


def calculate_aggregate_rankings(
    stage2_results: List[Dict[str, Any]],
    label_to_model: Dict[str, str]
) -> List[Dict[str, Any]]:
    from collections import defaultdict

    positions = defaultdict(list)

    for r in stage2_results:
        for idx, label in enumerate(r["parsed_ranking"], start=1):
            if label in label_to_model:
                positions[label_to_model[label]].append(idx)

    aggregate = []
    for model, vals in positions.items():
        aggregate.append({
            "model": model,
            "average_rank": round(sum(vals) / len(vals), 2),
            "count": len(vals)
        })

    return sorted(aggregate, key=lambda x: x["average_rank"])


# =========================
# TITLE GENERATION (FIXED)
# =========================
async def generate_conversation_title(user_query: str) -> str:
    """Generate a short (3–5 word) title for the conversation."""

    prompt = f"""Generate a very short title (3–5 words).
Do not use quotes or punctuation.

Question:
{user_query}

Title:"""

    messages = [{"role": "user", "content": prompt}]

    response = await query_model(
        "openai/gpt-4o-mini",
        messages,
        timeout=20.0
    )

    if response is None:
        return "New Conversation"

    return response.get("content", "New Conversation").strip()[:50]


# =========================
# FULL PIPELINE
# =========================
async def run_full_council(
    user_query: str
) -> Tuple[List, List, Dict, Dict]:
    stage1 = await stage1_collect_responses(user_query)

    if not stage1:
        return [], [], {
            "model": "error",
            "response": "All models failed to respond."
        }, {}

    stage2, label_map = await stage2_collect_rankings(user_query, stage1)
    aggregate = calculate_aggregate_rankings(stage2, label_map)
    stage3 = await stage3_synthesize_final(user_query, stage1, stage2)

    metadata = {
        "label_to_model": label_map,
        "aggregate_rankings": aggregate
    }

    return stage1, stage2, stage3, metadata
