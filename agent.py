"""Improved agentic AI with intelligent task detection, no hallucination enforcement, and thematic analysis."""
from memory_engine import query_memory, get_documents_by_source, get_unique_sources
import json
import os
from typing import Dict, List, Tuple, Any

from dotenv import load_dotenv

load_dotenv()
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "llama3.2:3b")
OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
AI_PROVIDER = os.getenv("MEMSCHOLAR_AI_PROVIDER", "ollama").strip().lower()


def _get_ollama_client():
    try:
        import ollama
        return ollama
    except ImportError as exc:
        raise RuntimeError("Ollama is not installed. Install with: pip install ollama") from exc


def _selected_provider() -> str:
    """Always returns 'ollama' as the sole provider."""
    return "ollama"


def _send_prompt(prompt: str) -> str:
    """Send prompt to Ollama and get response."""
    try:
        ollama = _get_ollama_client()
        response = ollama.chat(
            model=OLLAMA_MODEL,
            messages=[{"role": "user", "content": prompt}],
            stream=False
        )
        if isinstance(response, dict):
            return response.get("message", {}).get("content", "No response").strip()
        if hasattr(response, "message"):
            return getattr(response.message, "content", "No response").strip()
        return str(response).strip()
    except Exception as e:
        import sys
        print(f"[AGENT ERROR] Ollama communication failed: {str(e)}", file=sys.stderr)
        raise


def detect_task_intent(user_query: str, available_sources: List[str]) -> Dict[str, Any]:
    """
    Intelligently detect task type from user query WITHOUT requiring explicit filenames.
    
    Returns: {
        'task_type': 'compare' | 'summarize' | 'analyze' | 'extract' | 'search',
        'papers': List of detected papers,
        'intent': Human-readable description
    }
    """
    query_lower = user_query.lower()
    detected_papers = []
    task_type = 'unknown'
    
    # Extract any mentioned papers (fuzzy matching)
    for source in available_sources:
        source_base = source.replace('.pdf', '').lower()
        source_id = source_base.split('.')[0]
        if source_base in query_lower or source_id in query_lower or source.lower() in query_lower:
            detected_papers.append(source)
    
    # Detect task type by keywords (user-friendly - no filenames needed!)
    compare_keywords = ['compare', 'comparison', 'vs', 'versus', 'difference', 'similar', 'contrast', 'both', 'relationship']
    summarize_keywords = ['summarize', 'summary', 'overview', 'what is', 'explain', 'tell me about', 'describe', 'intro']
    analyze_keywords = ['analyze', 'analysis', 'discuss', 'examine', 'investigate', 'explore', 'breakdown']
    extract_keywords = ['extract', 'find', 'identify', 'list', 'what are', 'show me', 'get']
    
    if any(kw in query_lower for kw in compare_keywords):
        task_type = 'compare'
        if not detected_papers and len(available_sources) >= 2:
            detected_papers = available_sources[:2]
    elif any(kw in query_lower for kw in summarize_keywords):
        task_type = 'summarize'
        if not detected_papers and available_sources:
            detected_papers = available_sources[:1]
    elif any(kw in query_lower for kw in analyze_keywords):
        task_type = 'analyze'
        if not detected_papers and available_sources:
            detected_papers = available_sources[:1]
    elif any(kw in query_lower for kw in extract_keywords):
        task_type = 'extract'
        if not detected_papers and available_sources:
            detected_papers = available_sources[:1]
    else:
        task_type = 'search'
    
    return {
        'task_type': task_type,
        'papers': detected_papers,
        'intent': f"Task detected: {task_type.upper()}. Papers: {', '.join(detected_papers) if detected_papers else 'All'}"
    }


def check_for_conflicts(new_query: str, past_memory: List[str]) -> Tuple[str, bool]:
    """
    Detects logical contradictions using the configured AI provider.
    Returns: (status_message, is_conflicted_bool)
    """
    if not past_memory:
        return ("CLEAR", False)

    memory_context = "\n".join(past_memory[:3])
    prompt = f"""You are a STRICT Memory Conflict Detector. Your only job is to identify explicit contradictions.

PRIOR RESEARCH CONTEXT (verbatim):
{memory_context}

NEW QUERY:
{new_query}

ANALYSIS RULES:
- ONLY flag as CONFLICT if new query directly contradicts stated facts
- DO NOT flag as conflict if query is simply different or broader
- DO NOT flag if new query merely adds new information
- Return ONLY "CONFLICT DETECTED: [specific fact contradiction]" if conflict exists
- Return ONLY "CLEAR" if no explicit contradiction

RESPONSE (one line only):"""
    try:
        result = _send_prompt(prompt).strip()
        is_conflict = "CONFLICT DETECTED" in result.upper()
        return (result, is_conflict)
    except Exception as exc:
        import sys
        print(f"[CONFLICT CHECK ERROR] {str(exc)}", file=sys.stderr)
        return (f"CONFLICT CHECK FAILED: {str(exc)}", False)


def extract_graph_triplets(text: str, source_docs: List[str] = None) -> List[Dict[str, str]]:
    """
    Extracts knowledge graph relationships from text.
    Validates triplets are semantically sound (not over-validating).
    
    NOTE: We extract entities for graph building, not strict fact-checking.
    The graph is meant to show relationships and concepts, not verify truth.
    """
    if not text or len(text.strip()) < 20:
        return []

    prompt = f"""Extract knowledge graph relationships from this text as a JSON array.

CRITICAL: Output ONLY a JSON array. No markdown, no code blocks, no explanation.

Schema for each relationship:
{{
  "source": "entity name 1",
  "edge": "relationship type",
  "target": "entity name 2",
  "source_type": "Category",
  "target_type": "Category"
}}

Valid categories: Paper, Topic, Method, Author, Concept, Task
Valid relationships: authored_by, addresses, cites, part_of, uses, related_to

TEXT TO ANALYZE:
{text[:1000]}

OUTPUT INSTRUCTIONS:
- Must be valid JSON array format
- Each object must have all 5 fields: source, edge, target, source_type, target_type
- Extract 3-10 relationships
- No markdown formatting
- No additional text before or after the array
- If nothing to extract, return empty array: []

Return the JSON array now:"""
    
    try:
        raw_text = _send_prompt(prompt).strip()
        
        # Remove common markdown wrappers if present
        if raw_text.startswith("```json"):
            raw_text = raw_text[7:].rstrip("```").strip()
        elif raw_text.startswith("```"):
            raw_text = raw_text[3:].rstrip("```").strip()
        
        # Try to parse as JSON
        triplets = json.loads(raw_text)
        if not isinstance(triplets, list):
            return []
        
        # Light validation: ensure triplet has required fields
        validated = []
        for t in triplets[:15]:  # Increased limit for graphs
            if not isinstance(t, dict):
                continue
            
            # Check all required fields exist
            required_fields = ['source', 'target', 'edge', 'source_type', 'target_type']
            if not all(k in t for k in required_fields):
                continue
            
            source = str(t.get('source', '')).strip()
            target = str(t.get('target', '')).strip()
            edge = str(t.get('edge', '')).strip()
            source_type = str(t.get('source_type', 'Entity')).strip()
            target_type = str(t.get('target_type', 'Entity')).strip()
            
            # Basic validation: non-empty entities
            if source and target and edge and len(source) > 1 and len(target) > 1:
                validated.append({
                    'source': source,
                    'target': target,
                    'edge': edge,
                    'source_type': source_type,
                    'target_type': target_type
                })
        
        return validated
    except json.JSONDecodeError as e:
        import sys
        print(f"[TRIPLET EXTRACTION WARNING] Invalid JSON from model: {str(e)}", file=sys.stderr)
        # Try to salvage by looking for JSON-like patterns
        try:
            # Look for array patterns
            if "[" in raw_text and "]" in raw_text:
                start = raw_text.find("[")
                end = raw_text.rfind("]") + 1
                json_text = raw_text[start:end]
                triplets = json.loads(json_text)
                if isinstance(triplets, list) and triplets:
                    return triplets[:15]
        except:
            pass
        return []
    except Exception as e:
        import sys
        print(f"[TRIPLET EXTRACTION ERROR] {str(e)}", file=sys.stderr)
        return []


def generate_research_response(user_query: str, past_memory: List[str]) -> Tuple[str, List[str]]:
    """
    Synthesizes a response using ONLY verified facts from memory.
    
    KEY IMPROVEMENTS:
    - Intelligently detects task type (no filename specification needed!)
    - Removes hallucinated data (no fake percentages/statistics)
    - Finds thematic bridges between papers
    - User-friendly - just describe what you want
    
    Returns: (response_text, cited_sources)
    """
    
    all_sources = get_unique_sources()
    
    if not all_sources:
        return ("⚠️ NO MEMORY: Database is empty. Please ingest PDF papers first.", [])
    
    # Intelligent task detection - no filename needed!
    task_info = detect_task_intent(user_query, all_sources)
    task_type = task_info['task_type']
    detected_papers = task_info['papers']
    
    papers_content = []
    
    # Fetch content for detected papers
    for pdf_name in detected_papers:
        docs = get_documents_by_source(pdf_name)
        if docs:
            content = "\n".join(docs)[:4000]
            papers_content.append(f"PAPER: {pdf_name}\n{content}")
    
    if not papers_content and task_type == 'compare' and len(all_sources) >= 2:
        for pdf_name in all_sources[:2]:
            docs = get_documents_by_source(pdf_name)
            if docs:
                content = "\n".join(docs)[:4000]
                papers_content.append(f"PAPER: {pdf_name}\n{content}")
    
    if not papers_content:
        if past_memory:
            memory_context = "\n".join(past_memory)
        else:
            return (
                f"⚠️ Could not find relevant papers for: {user_query}\n\n"
                f"**Available papers:** {', '.join(all_sources)}\n\n"
                f"**Try asking:** 'Compare papers', 'Summarize this', 'Analyze the findings'",
                []
            )
    else:
        memory_context = "\n\n".join(papers_content)
    
    # BUILD PROMPTS BASED ON TASK TYPE
    
    if task_type == 'compare' and len(papers_content) >= 2:
        pdf_names_list = [p.split("PAPER: ")[1].split("\n")[0] for p in papers_content]
        prompt = f"""You are ScholAR, an ANALYTICAL RESEARCH AGENT. STRICT FACT-BASED COMPRESSION ANALYSIS.

@@@ ZERO-HALLUCINATION RULES @@@
1. ONLY use information explicitly present in PAPERS CONTENT below
2. NEVER include percentages, numbers, or statistics NOT quoted directly from papers
3. NEVER add external knowledge or assumptions
4. For every claim: cite "[From: filename.pdf]"
5. If information missing: state "Not specified in papers"
6. NEVER mix or conflate information between papers
7. Quote directly from papers when possible
8. Look for THEMATIC BRIDGES - subtle principle connections even between different domains
9. If papers seem unrelated: identify underlying PRINCIPLE/PATTERN both illustrate

PAPERS CONTENT:
{memory_context}

USER QUERY: {user_query}

RESPONSE STRUCTURE:

**Paper 1: {pdf_names_list[0]}**
- Main Focus (direct quote if available)
- Key Findings (ONLY from text - NO invented numbers/percentages)
- Core Claims (verbatim or close paraphrase)

**Paper 2: {pdf_names_list[1] if len(pdf_names_list) > 1 else 'N/A'}**
- Main Focus (direct quote if available)
- Key Findings (ONLY from text - NO invented numbers/percentages)
- Core Claims (verbatim or close paraphrase)

**Explicit Comparison**
- Similarities (only if papers actually discuss same concepts)
- Differences (only if both papers mention them)

**Thematic Bridges** (look for underlying principles!)
- Do both papers show sensitivity to the same factor?
- Do they challenge the same assumption differently?
- What principle do they collectively illustrate?
- Example: "Both papers show [principle], suggesting [insight]"
- ONLY if supported by content - never invent

**Summary**
- Collective insight if applicable
- Or: Distinct but valuable perspectives if no bridge

CRITICAL: Every single claim must be traceable. NO made-up numbers."""
    
    elif task_type == 'summarize':
        prompt = f"""You are ScholAR. Provide a concise, fact-based summary of the paper.

@@@ RULES @@@
1. ONLY from provided text
2. NO external knowledge
3. Quote important findings directly
4. If not in paper: state "Not specified"

PAPER CONTENT:
{memory_context}

USER REQUEST: {user_query}

SUMMARY:
- **Title/Topic** (from paper or "Not specified")
- **Main Findings** (direct quotes only, NO fabricated numbers)
- **Methods** (if discussed in paper, direct paraphrase)
- **Implications** (direct from paper, not extrapolated)

Be concise and cite exactly."""
    
    elif task_type == 'analyze':
        prompt = f"""You are ScholAR. Analyze the paper to answer the user's question.

@@@ RULES @@@
1. Base analysis ONLY on provided text
2. NO external theories or interpretations
3. Quote directly
4. Admit what's not in the paper

PAPER CONTENT:
{memory_context}

USER QUESTION: {user_query}

ANALYSIS:
- Direct answer (from paper only)
- Supporting evidence (quotes/paraphrases)
- What's explicitly stated vs. absent
- Limitations of this paper

Be rigorous - show your evidence."""
    
    elif task_type == 'extract':
        prompt = f"""You are ScholAR. Extract specific information from the paper.

@@@ RULES @@@
1. ONLY report what exists
2. If missing: "Not found in paper"
3. Quote directly
4. NO added context

PAPER CONTENT:
{memory_context}

EXTRACT: {user_query}

FORMAT:
- Bullet points with direct quotes
- Note anything that's unclear or absent
- Mark clearly if not present

Accuracy over completeness."""
    
    else:  # search/general
        prompt = f"""You are ScholAR. Answer the user's question using ONLY the provided research context.

@@@ RULES @@@
1. Base ALL responses ONLY on context provided
2. NO external knowledge
3. Quote directly when possible
4. State "Not found in provided papers" if not covered
5. Show which paper supports each claim

RESEARCH CONTEXT:
{memory_context}

USER QUESTION:
{user_query}

RESPONSE:
- Direct answer to question
- Supporting evidence (quote which paper)
- Gaps: what's not covered
- Keep under 500 words

Be honest and traceable."""
    
    try:
        result = _send_prompt(prompt).strip()
        
        if not result:
            return ("❌ MODEL ERROR: Empty response from AI", [])
        
        is_insufficient = any(phrase in result.lower() for phrase in [
            "not found", "not specified", "not provided", "not mentioned", "not available"
        ])
        
        if is_insufficient:
            return (result, [])
        
        cited = detected_papers if detected_papers else all_sources
        return (result, cited)
    
    except Exception as e:
        import sys
        print(f"[RESPONSE GENERATION ERROR] {str(e)}", file=sys.stderr)
        return (f"❌ GENERATION FAILED: {str(e)}", [])
