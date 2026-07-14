"""
Query Performance Analyzer
Provides execution time, index suggestions and optimization hints.
"""

import re
import time
from typing import Dict, Any, List, Optional


class QueryOptimizer:
    """Analyze SQL queries and provide optimization suggestions"""

    def __init__(self, db_manager):
        self.db_manager = db_manager

    def analyze(self, sql: str, params: Optional[tuple] = None) -> Dict[str, Any]:
        """
        Analyze SQL query and return performance information.

        Args:
            sql: SQL query
            params: Optional query parameters

        Returns:
            Dict with execution_time_ms, query_plan, suggestions
        """
        start = time.perf_counter()
        plan = self._get_query_plan(sql, params)
        elapsed_ms = (time.perf_counter() - start) * 1000

        suggestions = self._generate_suggestions(sql, plan)

        return {
            'execution_time_ms': round(elapsed_ms, 2),
            'query_plan': plan,
            'suggestions': suggestions,
            'warnings': self._get_warnings(sql, plan)
        }

    def _get_query_plan(self, sql: str, params: Optional[tuple]) -> List[str]:
        """Get database query plan using EXPLAIN"""
        try:
            adapter = self.db_manager
            # Use EXPLAIN QUERY PLAN for SQLite
            if hasattr(adapter, 'execute_query'):
                rows = adapter.execute_query(f"EXPLAIN QUERY PLAN {sql}")
                return [str(row) for row in rows]
        except Exception as e:
            return [f"无法获取执行计划: {str(e)}"]

        return []

    def _generate_suggestions(self, sql: str, plan: List[str]) -> List[str]:
        """Generate optimization suggestions based on SQL and plan"""
        suggestions = []
        sql_lower = sql.lower()
        plan_str = " ".join([str(p).lower() for p in plan])

        # Check for SELECT *
        if re.search(r'select\s+\*', sql_lower):
            suggestions.append("建议只查询需要的列，避免 SELECT * 以减少 IO。")

        # Check for JOIN without index
        if 'join' in sql_lower and ('scan' in plan_str and 'table' in plan_str):
            suggestions.append("JOIN 操作未命中索引，建议在外键列上建立索引。")

        # Check for LIKE with leading wildcard
        if re.search(r"like\s+'%", sql_lower):
            suggestions.append("LIKE 以通配符开头无法使用索引，建议调整查询或添加全文索引。")

        # Check for missing LIMIT
        if 'select' in sql_lower and 'limit' not in sql_lower:
            suggestions.append("建议为 SELECT 查询添加 LIMIT 以限制返回行数。")

        # Check for ORDER BY without LIMIT
        if 'order by' in sql_lower and 'limit' not in sql_lower:
            suggestions.append("ORDER BY 没有 LIMIT 时可能对大数据集排序，建议结合使用。")

        # Check for subqueries
        if re.search(r'\(\s*select', sql_lower):
            suggestions.append("存在子查询，考虑是否可改写为 JOIN 以提高性能。")

        if not suggestions:
            suggestions.append("查询看起来比较合理，暂无明确优化建议。")

        return suggestions

    def _get_warnings(self, sql: str, plan: List[str]) -> List[str]:
        """Get any critical warnings"""
        warnings = []
        sql_lower = sql.lower()

        if 'drop' in sql_lower:
            warnings.append("DROP 操作会删除数据库对象，请谨慎执行。")
        if 'delete' in sql_lower and 'where' not in sql_lower:
            warnings.append("DELETE 语句缺少 WHERE 子句，将删除全表数据。")

        return warnings


def create_query_optimizer(db_manager) -> QueryOptimizer:
    """Factory function to create QueryOptimizer"""
    return QueryOptimizer(db_manager=db_manager)
