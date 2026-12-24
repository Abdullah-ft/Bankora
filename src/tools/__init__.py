"""The three tools of the assistant: plain functions, no LLM, read only.

    from tools.fee_lookup import fee_lookup
    from tools.cost_calculator import cost_calculator
    from tools.regs_search import regs_search

Each one returns a dict of plain values with a "status". They run with src on the Python path.
"""
