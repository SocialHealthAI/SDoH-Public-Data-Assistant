import pytest

pytest.importorskip("langchain")
try:
    from langchain.tools import StructuredTool  # noqa: F401
except ImportError:
    pytest.skip("langchain.tools.StructuredTool not available", allow_module_level=True)

from tools.analysis_base_tool import AnalysisToolBase
from tools.correlation_tool import CorrelationTool
from tools.descriptive_stats_tool import DescriptiveStatsTool
from tools.observation_table_store import clear_observation_tables, store_observation_table
from tools.regression_tool import RegressionTool

SAMPLE_TABLE = """\
| Year | County | Value |
| --- | --- | --- |
| 2020 | A | 1.0 |
| 2021 | A | 2.0 |
| 2022 | A | 3.0 |
| 2023 | A | 4.0 |
"""


def test_parse_markdown_table():
    df = AnalysisToolBase.parse_markdown_table(None, SAMPLE_TABLE)
    assert list(df.columns) == ["Year", "County", "Value"]
    assert len(df) == 4
    assert float(df["Value"].iloc[-1]) == 4.0


def test_correlation_perfect_positive():
    tool = CorrelationTool()
    out = tool._run(
        table_data=SAMPLE_TABLE,
        col_a="Year",
        col_b="Value",
    )
    assert "Pearson Correlation:" in out
    assert "1.0000" in out or "1.0" in out


def test_descriptive_stats_numeric_columns():
    tool = DescriptiveStatsTool()
    out = tool._run(table_data=SAMPLE_TABLE)
    assert "Summary Statistics:" in out
    assert "Value" in out
    assert "mean" in out.lower()


def test_regression_ols_includes_target():
    tool = RegressionTool()
    out = tool._run(table_data=SAMPLE_TABLE, target_col="Value")
    assert "OLS Regression Results" in out or "R-squared" in out


WIDE_TABLE = """\
| place_key | Year | datacommons:Percent_Person_WithDiabetes | datacommons:Count_Person_BelowPovertyLevelInThePast12Months |
| --- | --- | --- | --- |
| geoId/18001 | 2021 | 10.5 | 1200 |
| geoId/18003 | 2021 | 11.2 | 1500 |
| geoId/18005 | 2021 | 9.8 | 900 |
"""


FOUR_VARIABLE_ROWS = [
    {"place_key": "a", "year": 2023, "A": 1, "B": 2, "C": 3, "D": 4},
    {"place_key": "b", "year": 2023, "A": 2, "B": 4, "C": 5, "D": 4},
    {"place_key": "c", "year": 2023, "A": 3, "B": 6, "C": 7, "D": 5},
    {"place_key": "d", "year": 2023, "A": 4, "B": 8, "C": 9, "D": 7},
    {"place_key": "e", "year": 2023, "A": 5, "B": 10, "C": 8, "D": 6},
]


def test_correlation_matrix_from_table_ref():
    clear_observation_tables()
    ref = store_observation_table(FOUR_VARIABLE_ROWS)
    tool = CorrelationTool()
    out = tool._run(table_ref=ref, columns=["A", "B", "C", "D"])
    assert out.count(" vs ") == 6
    assert "A vs B: r=1.0000" in out
    assert "year vs" not in out
    assert "place_key" not in out


def test_correlation_table_ref_two_columns_keeps_single_line():
    clear_observation_tables()
    ref = store_observation_table(FOUR_VARIABLE_ROWS)
    tool = CorrelationTool()
    out = tool._run(table_ref=ref, col_a="A", col_b="B")
    assert out.startswith("Pearson Correlation:")
    assert "1.0000" in out


def test_correlation_omitted_columns_skips_place_and_year():
    clear_observation_tables()
    ref = store_observation_table(FOUR_VARIABLE_ROWS)
    tool = CorrelationTool()
    out = tool._run(table_ref=ref)
    assert "A vs B" in out
    assert "year vs" not in out


def test_correlation_empty_call_returns_error_string():
    tool = CorrelationTool()
    out = tool.invoke({})
    assert isinstance(out, str)
    assert out.startswith("Correlation Error:")
    assert "table_ref" in out


def test_correlation_unknown_table_ref():
    tool = CorrelationTool()
    out = tool._run(table_ref="table_missing", columns=["A", "B"])
    assert out.startswith("Correlation Error:")
    assert "Unknown table_ref" in out


def test_correlation_on_wide_indicator_columns():
    tool = CorrelationTool()
    out = tool._run(
        table_data=WIDE_TABLE,
        col_a="datacommons:Percent_Person_WithDiabetes",
        col_b="datacommons:Count_Person_BelowPovertyLevelInThePast12Months",
    )
    assert "Pearson Correlation:" in out
    assert "Error" not in out.split(":")[0]
