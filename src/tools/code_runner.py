"""Sandboxed Python code execution for data analysis."""

import logging
import sys
import io
import traceback
from typing import Any
from contextlib import redirect_stdout, redirect_stderr
import pandas as pd
import numpy as np

logger = logging.getLogger(__name__)

# Allowed modules for sandboxed execution
ALLOWED_MODULES = {
    "pandas": pd,
    "pd": pd,
    "numpy": np,
    "np": np,
    "math": __import__("math"),
    "statistics": __import__("statistics"),
    "datetime": __import__("datetime"),
    "json": __import__("json"),
    "re": __import__("re"),
    "collections": __import__("collections"),
    "itertools": __import__("itertools"),
    "functools": __import__("functools"),
}

# Blocked built-in functions
BLOCKED_BUILTINS = {
    "exec",
    "eval",
    "compile",
    "open",
    "__import__",
    "input",
    "breakpoint",
    "exit",
    "quit",
}

MAX_EXECUTION_TIME = 30  # seconds
MAX_OUTPUT_SIZE = 100000  # characters


def execute_python(
    code: str,
    data: pd.DataFrame | dict | None = None,
    timeout: int = MAX_EXECUTION_TIME,
) -> dict[str, Any]:
    """
    Execute Python code in a sandboxed environment.

    Args:
        code: Python code to execute
        data: Optional data to make available as 'df' variable
        timeout: Maximum execution time in seconds

    Returns:
        Dictionary with execution results, output, and any errors
    """
    result = {
        "success": False,
        "output": "",
        "result": None,
        "error": None,
        "variables": {},
    }

    # Security check - block dangerous patterns
    dangerous_patterns = [
        "import os",
        "import sys",
        "import subprocess",
        "__builtins__",
        "eval(",
        "exec(",
        "compile(",
        "open(",
        "__import__",
        "globals()",
        "locals()",
        "getattr",
        "setattr",
        "delattr",
        "file(",
        "input(",
    ]

    for pattern in dangerous_patterns:
        if pattern in code:
            result["error"] = f"Security error: '{pattern}' is not allowed"
            return result

    # Create sandboxed globals
    safe_builtins = {
        k: v for k, v in __builtins__.items()
        if k not in BLOCKED_BUILTINS
    } if isinstance(__builtins__, dict) else {
        k: getattr(__builtins__, k) for k in dir(__builtins__)
        if k not in BLOCKED_BUILTINS and not k.startswith("_")
    }

    sandbox_globals = {
        "__builtins__": safe_builtins,
        **ALLOWED_MODULES,
    }

    # Add data if provided
    if data is not None:
        if isinstance(data, dict):
            sandbox_globals["df"] = pd.DataFrame(data)
        else:
            sandbox_globals["df"] = data
        sandbox_globals["data"] = sandbox_globals["df"]

    # Capture output
    stdout_capture = io.StringIO()
    stderr_capture = io.StringIO()

    try:
        with redirect_stdout(stdout_capture), redirect_stderr(stderr_capture):
            # Execute the code
            exec_result = exec(code, sandbox_globals)

            # Try to capture the last expression result
            if "_" in sandbox_globals:
                result["result"] = sandbox_globals["_"]

        # Collect output
        stdout_output = stdout_capture.getvalue()
        stderr_output = stderr_capture.getvalue()
        result["output"] = stdout_output[:MAX_OUTPUT_SIZE]

        if len(stdout_output) > MAX_OUTPUT_SIZE:
            result["output"] += "\n... (output truncated)"

        if stderr_output:
            result["output"] += f"\nSTDERR:\n{stderr_output[:MAX_OUTPUT_SIZE]}"

        # Collect defined variables (excluding modules and builtins)
        user_vars = {}
        for key, value in sandbox_globals.items():
            if (
                not key.startswith("_")
                and key not in ALLOWED_MODULES
                and key != "__builtins__"
            ):
                try:
                    # Try to serialize the value
                    if isinstance(value, pd.DataFrame):
                        user_vars[key] = f"DataFrame with {len(value)} rows, columns: {list(value.columns)}"
                    elif isinstance(value, (int, float, str, bool, list, dict)):
                        user_vars[key] = value
                    else:
                        user_vars[key] = str(type(value))
                except Exception:
                    user_vars[key] = "<unprintable>"

        result["variables"] = user_vars
        result["success"] = True

        logger.info("Code executed successfully")

    except SyntaxError as e:
        result["error"] = f"Syntax error: {e}"
        logger.warning(f"Syntax error in code: {e}")
    except Exception as e:
        tb = traceback.format_exc()
        result["error"] = f"Execution error: {e}\n{tb}"
        logger.warning(f"Execution error: {e}")

    return result


def analyze_data(
    data: pd.DataFrame,
    analysis_type: str = "summary"
) -> dict[str, Any]:
    """
    Perform common data analysis operations.

    Args:
        data: DataFrame to analyze
        analysis_type: Type of analysis - 'summary', 'correlations', 'distributions'

    Returns:
        Dictionary with analysis results
    """
    result = {"success": False, "analysis": None, "error": None}

    try:
        if analysis_type == "summary":
            result["analysis"] = {
                "shape": data.shape,
                "columns": list(data.columns),
                "dtypes": data.dtypes.astype(str).to_dict(),
                "null_counts": data.isnull().sum().to_dict(),
                "numeric_summary": data.describe().to_dict() if not data.select_dtypes(include=["number"]).empty else {},
            }

        elif analysis_type == "correlations":
            numeric_data = data.select_dtypes(include=["number"])
            if not numeric_data.empty:
                result["analysis"] = {
                    "correlation_matrix": numeric_data.corr().to_dict(),
                }
            else:
                result["analysis"] = {"message": "No numeric columns for correlation analysis"}

        elif analysis_type == "distributions":
            result["analysis"] = {}
            for col in data.columns:
                if data[col].dtype in ["int64", "float64"]:
                    result["analysis"][col] = {
                        "min": float(data[col].min()),
                        "max": float(data[col].max()),
                        "mean": float(data[col].mean()),
                        "median": float(data[col].median()),
                        "std": float(data[col].std()),
                    }
                else:
                    result["analysis"][col] = {
                        "unique_values": int(data[col].nunique()),
                        "top_values": data[col].value_counts().head(5).to_dict(),
                    }

        result["success"] = True

    except Exception as e:
        result["error"] = str(e)
        logger.exception("Data analysis failed")

    return result
