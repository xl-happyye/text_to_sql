"""
SQL Result Summarizer
Generates natural language summaries of SQL query results.
"""

import re
from typing import List, Dict, Any, Optional


class SQLSummarizer:
    """Generate natural language summary for SQL results"""

    def __init__(self, llm_client=None):
        self.llm_client = llm_client

    def summarize(self, natural_query: str, sql: str, result: List[Dict[str, Any]], 
                  use_llm: bool = True) -> str:
        """
        Generate a natural language summary of the SQL result.

        Args:
            natural_query: Original natural language query
            sql: Generated SQL
            result: Query result rows
            use_llm: Whether to use LLM for summarization

        Returns:
            Natural language summary string
        """
        if not result:
            return "未找到符合条件的数据。"

        if use_llm and self.llm_client:
            return self._llm_summarize(natural_query, sql, result)

        return self._rule_summarize(natural_query, sql, result)

    def _rule_summarize(self, natural_query: str, sql: str, 
                        result: List[Dict[str, Any]]) -> str:
        """Generate summary using rule-based heuristics"""
        row_count = len(result)
        keys = list(result[0].keys()) if result else []

        # Single value / COUNT query
        if row_count == 1 and len(keys) == 1:
            value = list(result[0].values())[0]
            key = keys[0]
            # Try to infer from key name
            if 'count' in key.lower() or 'total' in key.lower() or 'number' in key.lower():
                return f"查询结果为 {value}。"
            return f"查询结果为 {key} = {value}。"

        # Single row with multiple values
        if row_count == 1:
            items = ", ".join([f"{k}为{v}" for k, v in result[0].items()])
            return f"找到一条记录：{items}。"

        # COUNT with grouping
        if self._is_count_by_group(sql, keys, result):
            return self._summarize_group_count(sql, result)

        # Multi rows
        return f"共找到 {row_count} 条记录。" + self._sample_values(result)

    def _is_count_by_group(self, sql: str, keys: List[str], result: List[Dict[str, Any]]) -> bool:
        """Check if result is a COUNT with GROUP BY"""
        if 'count' not in sql.lower() or 'group by' not in sql.lower():
            return False
        # Expect one column with count and one with group value
        return any('count' in k.lower() for k in keys) and len(keys) >= 2

    def _summarize_group_count(self, sql: str, result: List[Dict[str, Any]]) -> str:
        """Summarize COUNT(*) GROUP BY results"""
        count_col = None
        group_col = None
        for key in result[0].keys():
            if 'count' in key.lower():
                count_col = key
            else:
                group_col = key

        if not count_col or not group_col:
            return f"共 {len(result)} 个分组，总计 {sum(r.get(count_col, 0) for r in result)} 条。"

        parts = []
        for row in result:
            group = row.get(group_col)
            count = row.get(count_col, 0)
            parts.append(f"{group} 有 {count} 条")

        return f"按 {group_col} 统计：{', '.join(parts)}，共 {len(result)} 个分组。"

    def _sample_values(self, result: List[Dict[str, Any]], max_samples: int = 3) -> str:
        """Sample a few row values for summary"""
        samples = []
        for row in result[:max_samples]:
            key = list(row.keys())[0]
            value = row.get(key)
            samples.append(str(value))

        if samples:
            return f" 示例值：{', '.join(samples)}。"
        return ""

    def _llm_summarize(self, natural_query: str, sql: str, 
                       result: List[Dict[str, Any]]) -> str:
        """Use LLM to summarize result"""
        try:
            prompt = self._build_prompt(natural_query, sql, result)
            # If llm_client has async support, use it
            if hasattr(self.llm_client, 'summarize') and callable(self.llm_client.summarize):
                return self.llm_client.summarize(prompt)
            return self._rule_summarize(natural_query, sql, result)
        except Exception:
            return self._rule_summarize(natural_query, sql, result)

    def _build_prompt(self, natural_query: str, sql: str, result: List[Dict[str, Any]]) -> str:
        """Build prompt for LLM summarization"""
        return f"""Original question: {natural_query}
SQL: {sql}
Result: {result}
Please summarize the result in one concise Chinese sentence."""


def create_summarizer(llm_client=None) -> SQLSummarizer:
    """Factory function to create SQLSummarizer"""
    return SQLSummarizer(llm_client=llm_client)
