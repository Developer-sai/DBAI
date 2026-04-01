"""Causal Chain analysis service — multi-step LLM-powered root cause analysis."""
import json
import logging
import os
from typing import Any, Dict, List, Optional

logger = logging.getLogger("dbai.causal_chain")


async def _fetch_kpi_data(
    kpi_name: str,
    data_source: str,
    time_range: Optional[Dict[str, str]],
    dimensions: Optional[List[str]],
) -> Dict[str, Any]:
    """Fetch raw KPI data from the database via MCP tools."""
    from ...react.utils import get_mcp_tools

    tools_list = get_mcp_tools()
    if not tools_list:
        return {"error": "No MCP tools available", "rows": []}

    # Find a query tool matching the data_source
    tool = None
    for t in tools_list:
        name = getattr(t, "name", "") or ""
        if data_source.lower() in name.lower() and "query" in name.lower():
            tool = t
            break
    if not tool and tools_list:
        tool = tools_list[0]

    if not tool:
        return {"error": "No MCP query tool found", "rows": []}

    # Build a dynamic query based on context
    dim_cols = ", ".join(dimensions) if dimensions else "*"
    where_clause = ""
    if time_range:
        start = time_range.get("start", "")
        end = time_range.get("end", "")
        date_col = time_range.get("column", "date")
        if start and end:
            where_clause = f"WHERE {date_col} BETWEEN '{start}' AND '{end}'"
        elif start:
            where_clause = f"WHERE {date_col} >= '{start}'"

    query = f"SELECT {dim_cols} FROM {kpi_name} {where_clause} LIMIT 200"

    try:
        result = await tool.ainvoke({"query": query})
        raw = str(result)
        rows = []
        try:
            parsed = json.loads(raw)
            if isinstance(parsed, list):
                rows = parsed
        except Exception:
            pass
        return {"rows": rows, "raw": raw[:2000], "query": query}
    except Exception as e:
        logger.warning(f"KPI data fetch error: {e}")
        return {"error": str(e), "rows": []}


async def _run_llm_analysis(prompt: str, system: str, max_tokens: int = 800) -> str:
    """Call Groq LLM for a single analysis step."""
    try:
        from groq import Groq
        api_key = os.getenv("GROQ_API_KEY", "")
        model = os.getenv("CAUSAL_CHAIN_MODEL", "llama-3.3-70b-versatile")
        client = Groq(api_key=api_key)
        response = client.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": prompt},
            ],
            max_tokens=max_tokens,
            temperature=0.2,
        )
        return response.choices[0].message.content.strip()
    except Exception as e:
        logger.error(f"LLM analysis error: {e}")
        return f"Analysis unavailable: {str(e)}"


async def run_causal_chain_analysis(
    kpi_name: str,
    data_source: str,
    time_range: Optional[Dict[str, str]],
    dimensions: Optional[List[str]],
    user_context: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Execute a full 4-step causal chain analysis:

    1. Root Cause Identification — What caused the KPI change?
    2. Multi-Factor Correlation — Which factors co-moved with the KPI?
    3. Time-Series Comparison — How does current performance compare to past?
    4. Segment Contribution — Which segments drive the most/least value?

    Returns structured analysis with all 4 steps plus an executive summary.
    """
    logger.info(f"Starting causal chain analysis: kpi={kpi_name}, source={data_source}")

    # Step 0: Fetch raw data
    raw_data = await _fetch_kpi_data(kpi_name, data_source, time_range, dimensions)
    rows_preview = raw_data.get("rows", [])[:20]
    data_context = json.dumps(rows_preview, indent=2, default=str)[:3000] if rows_preview else raw_data.get("raw", "No data fetched.")

    base_context = f"""
KPI / Metric: {kpi_name}
Data Source: {data_source}
Time Range: {json.dumps(time_range or {})}
Dimensions analyzed: {', '.join(dimensions or ['all'])}
User context: {user_context or 'None provided'}

Sample data:
{data_context}
""".strip()

    system_prompt = (
        "You are a senior business intelligence analyst performing causal chain analysis. "
        "Provide structured, data-driven insights. Be concise and actionable. "
        "Format your response as valid JSON only, no additional text outside the JSON."
    )

    # Step 1: Root Cause Identification
    step1_prompt = f"""
Analyze the following business data and identify the top root causes driving changes in the KPI '{kpi_name}'.

{base_context}

Return JSON with this exact structure:
{{
  "root_causes": [
    {{"rank": 1, "cause": "...", "impact": "high|medium|low", "confidence": "high|medium|low", "evidence": "..."}}
  ],
  "primary_driver": "...",
  "change_direction": "increase|decrease|stable|volatile"
}}
"""
    step1_raw = await _run_llm_analysis(step1_prompt, system_prompt, max_tokens=600)
    try:
        step1 = json.loads(step1_raw)
    except Exception:
        step1 = {"root_causes": [], "primary_driver": step1_raw, "change_direction": "unknown"}

    # Step 2: Multi-Factor Correlation
    step2_prompt = f"""
Based on the data for '{kpi_name}', analyze how multiple factors interact and correlate with the KPI.

{base_context}

Root causes already identified: {json.dumps(step1.get('root_causes', []))}

Return JSON with this exact structure:
{{
  "correlations": [
    {{"factor": "...", "correlation_type": "positive|negative|neutral", "strength": "strong|moderate|weak", "description": "..."}}
  ],
  "interaction_effects": "...",
  "confounding_factors": [...]
}}
"""
    step2_raw = await _run_llm_analysis(step2_prompt, system_prompt, max_tokens=600)
    try:
        step2 = json.loads(step2_raw)
    except Exception:
        step2 = {"correlations": [], "interaction_effects": step2_raw, "confounding_factors": []}

    # Step 3: Time-Series Comparison
    step3_prompt = f"""
For the KPI '{kpi_name}', compare current period performance against past periods and identify trends.

{base_context}

Return JSON with this exact structure:
{{
  "trend": "upward|downward|stable|volatile",
  "period_comparisons": [
    {{"period": "...", "value_change": "...", "pct_change": "...", "notable_events": "..."}}
  ],
  "seasonality": "present|absent|unknown",
  "forecast_outlook": "..."
}}
"""
    step3_raw = await _run_llm_analysis(step3_prompt, system_prompt, max_tokens=600)
    try:
        step3 = json.loads(step3_raw)
    except Exception:
        step3 = {"trend": "unknown", "period_comparisons": [], "seasonality": "unknown", "forecast_outlook": step3_raw}

    # Step 4: Segment Contribution
    step4_prompt = f"""
For the KPI '{kpi_name}', identify which segments, channels, or categories contribute most and least to the outcome.

{base_context}
Dimensions available: {', '.join(dimensions or [])}

Return JSON with this exact structure:
{{
  "top_contributors": [
    {{"segment": "...", "contribution_pct": ..., "contribution_value": "...", "trend": "..."}}
  ],
  "bottom_contributors": [
    {{"segment": "...", "contribution_pct": ..., "contribution_value": "...", "issue": "..."}}
  ],
  "concentration_risk": "...",
  "recommended_focus": "..."
}}
"""
    step4_raw = await _run_llm_analysis(step4_prompt, system_prompt, max_tokens=600)
    try:
        step4 = json.loads(step4_raw)
    except Exception:
        step4 = {"top_contributors": [], "bottom_contributors": [], "concentration_risk": "", "recommended_focus": step4_raw}

    # Executive Summary
    summary_prompt = f"""
Synthesize this causal chain analysis for '{kpi_name}' into a 3-4 sentence executive summary
with 3 concrete action recommendations.

Root causes: {json.dumps(step1.get('root_causes', [])[:3])}
Primary trend: {step3.get('trend', 'unknown')}
Top segment: {step4.get('top_contributors', [{}])[0].get('segment', 'unknown') if step4.get('top_contributors') else 'unknown'}
Primary driver: {step1.get('primary_driver', '')}

Return JSON:
{{
  "summary": "...",
  "recommendations": ["...", "...", "..."],
  "urgency": "high|medium|low",
  "next_steps": "..."
}}
"""
    summary_raw = await _run_llm_analysis(summary_prompt, system_prompt, max_tokens=500)
    try:
        summary = json.loads(summary_raw)
    except Exception:
        summary = {"summary": summary_raw, "recommendations": [], "urgency": "medium", "next_steps": ""}

    return {
        "kpi_name": kpi_name,
        "data_source": data_source,
        "time_range": time_range,
        "dimensions": dimensions,
        "root_causes": step1,
        "correlations": step2,
        "time_comparison": step3,
        "segments": step4,
        "executive_summary": summary,
        "data_rows_analyzed": len(raw_data.get("rows", [])),
    }
