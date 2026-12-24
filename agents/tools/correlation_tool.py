import pandas as pd
from itertools import combinations
from typing import List, Optional

from pydantic import BaseModel, Field
from scipy.stats import pearsonr

from tools.analysis_base_tool import AnalysisToolBase
from tools.observation_table_store import load_observation_table

# Identity columns are not indicators. Skip them when the caller does not name columns.
_SKIP_COLUMNS = {"place_key", "year", "place_name", "place_level", "indicator_id", "date"}


class CorrelationInput(BaseModel):
    table_ref: Optional[str] = Field(
        default=None,
        description=(
            "table_ref from get_sdoh_observations. Prefer this. "
            "Do not paste observation rows into this tool."
        ),
    )
    columns: Optional[List[str]] = Field(
        default=None,
        description=(
            "Numeric column names to correlate (exact indicator_id headers). "
            "Pass every variable in one call. Omit to use all numeric indicator columns."
        ),
    )
    table_data: Optional[str] = Field(
        default=None,
        description=(
            "Markdown table only when you built a small derived table and have no table_ref. "
            "Do not use this for a fetched county table."
        ),
    )
    col_a: Optional[str] = Field(
        default=None,
        description="First column when correlating exactly two columns from table_data.",
    )
    col_b: Optional[str] = Field(
        default=None,
        description="Second column when correlating exactly two columns from table_data.",
    )


class CorrelationTool(AnalysisToolBase):
    def __init__(self):
        super().__init__(
            name="calculate_correlation",
            description=(
                "Pearson correlation for two or more numeric columns. "
                "Pass table_ref from get_sdoh_observations and the column names in ONE call. "
                "That call returns every pairwise r and p-value. "
                "Do not paste the data rows, and do not call this once per pair."
            ),
            args_schema=CorrelationInput,
            func=self._run,
        )

    def _run(
        self,
        table_data: Optional[str] = None,
        col_a: Optional[str] = None,
        col_b: Optional[str] = None,
        table_ref: Optional[str] = None,
        columns: Optional[List[str]] = None,
    ) -> str:
        try:
            df = self._load_frame(table_ref, table_data)
            names = self._resolve_columns(df, columns, col_a, col_b)
            if len(names) == 2:
                return self._pair_summary(df, names[0], names[1])
            lines = [
                f"Pairwise Pearson correlations ({len(names)} columns, "
                f"{len(list(combinations(names, 2)))} pairs). "
                "Each pair drops rows where either value is missing."
            ]
            for left, right in combinations(names, 2):
                lines.append(f"- {left} vs {right}: {self._pair_stats(df, left, right)}")
            return "\n".join(lines)
        except Exception as e:
            return f"Correlation Error: {str(e)}"

    def _load_frame(self, table_ref: Optional[str], table_data: Optional[str]) -> pd.DataFrame:
        if table_ref and str(table_ref).strip():
            rows = load_observation_table(str(table_ref).strip())
            if not rows:
                raise ValueError(
                    f"Unknown table_ref {table_ref!r}. "
                    "Call get_sdoh_observations again and pass the table_ref it returns."
                )
            return pd.DataFrame(rows)
        if table_data and str(table_data).strip():
            return self.parse_markdown_table(table_data)
        raise ValueError(
            "Pass table_ref from get_sdoh_observations and the indicator column names. "
            "Do not call calculate_correlation with empty arguments, and do not paste the county table."
        )

    def _resolve_columns(
        self,
        df: pd.DataFrame,
        columns: Optional[List[str]],
        col_a: Optional[str],
        col_b: Optional[str],
    ) -> List[str]:
        requested: List[str] = []
        if columns:
            if isinstance(columns, str):
                requested = [part.strip() for part in columns.split(",") if part.strip()]
            else:
                requested = [str(name).strip() for name in columns if str(name).strip()]
        elif col_a and col_b:
            requested = [str(col_a).strip(), str(col_b).strip()]
        else:
            for name in df.columns:
                if str(name) in _SKIP_COLUMNS:
                    continue
                numeric = pd.to_numeric(df[name], errors="coerce")
                if int(numeric.notna().sum()) >= 3:
                    requested.append(str(name))

        if len(requested) < 2:
            available = [str(name) for name in df.columns]
            raise ValueError(
                "Need at least two numeric columns. "
                f"Pass columns with the indicator names. Available columns: {available}"
            )

        missing = [name for name in requested if name not in df.columns]
        if missing:
            available = [str(name) for name in df.columns]
            raise ValueError(f"Columns not found: {missing}. Available columns: {available}")

        unique: List[str] = []
        seen = set()
        for name in requested:
            if name not in seen:
                seen.add(name)
                unique.append(name)
        if len(unique) < 2:
            raise ValueError("Need at least two distinct numeric columns.")
        return unique

    def _pair_summary(self, df: pd.DataFrame, col_a: str, col_b: str) -> str:
        r_stat, p_val, _n, problem = self._pair_result(df, col_a, col_b)
        if problem:
            raise ValueError(problem)
        return f"Pearson Correlation: {r_stat:.4f} (p-value: {p_val:.4f})"

    def _pair_stats(self, df: pd.DataFrame, col_a: str, col_b: str) -> str:
        r_stat, p_val, n, problem = self._pair_result(df, col_a, col_b)
        if problem:
            return problem
        return f"r={r_stat:.4f}, p={p_val:.4f}, n={n}"

    def _pair_result(self, df: pd.DataFrame, col_a: str, col_b: str):
        pair = pd.DataFrame(
            {
                col_a: pd.to_numeric(df[col_a], errors="coerce"),
                col_b: pd.to_numeric(df[col_b], errors="coerce"),
            }
        ).dropna()
        n = len(pair)
        if n < 3:
            return None, None, n, f"r=undefined, p=undefined, n={n} (need at least 3 complete rows)"
        if pair[col_a].nunique() < 2 or pair[col_b].nunique() < 2:
            return None, None, n, f"r=undefined (zero variance), p=undefined, n={n}"
        r_stat, p_val = pearsonr(pair[col_a], pair[col_b])
        if pd.isna(r_stat) or pd.isna(p_val):
            return None, None, n, f"r=undefined, p=undefined, n={n}"
        return float(r_stat), float(p_val), n, None
