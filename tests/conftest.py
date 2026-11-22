"""Tabla SINTÉTICA con el mismo esquema anidado que test_head_of_data (no son datos de Kala)."""

from datetime import date

import pyarrow as pa
import pyarrow.parquet as pq
import pytest


def _balance(bal_date: date, cut: str, dpd: float, principal: float) -> dict:
    bucket = "01. Current" if dpd == 0 else ("05. 90+" if dpd >= 90 else "03. 30-59")
    return {
        "bal_date": bal_date,
        "balance_type_v2": cut,
        "bal_principal": principal,
        "pdp_daysPastDue": dpd,
        "pdp_amountPaid": 100.0,
        "pdp_expectedAmountPaid": 120.0,
        "Delinquency_bucket": bucket,
    }


def _loan(n: int, city: str, age: int, income: float, instalment: float, score: str) -> dict:
    return {
        "loan_number": f"LIB-2025-01-{n:07d}",
        "origination_date": "2025-01-15 05:00:00",
        "loan_amount": 10_000_000.0,
        "loan_instalment": instalment,
        "loan_term": 120,
        "applicant_city": city,
        "applicant_gender": "F",
        "applicant_pension_fund": "Colpensiones",
        "applicant_age": age,
        "applicant_pension_income": income,
        "reason_for_delinquency": "incorporado",
        "monthlyInstallment": 300_000.0,
        "buro_risk_score": score,
        "outstanding_loans": [
            {
                "lender_name": "BANCO  X   LBZ",
                "is_libranza": True,
                "total_debt": 5_000_000.0,
                "total_delinquent_debt": 0.0,
                "account_status": "01",
                "is_charged_off": False,
            },
        ],
        "monthly_balances": [
            _balance(date(2025, 2, 28), "MONTH_END", 0, 9_900_000.0),
            _balance(date(2025, 3, 31), "LATEST_MONTH_END", 35 if n == 2 else 0, 9_800_000.0),
            _balance(date(2025, 4, 10), "CURRENT_MONTH", 0, 9_750_000.0),
        ],
    }


SYNTHETIC_LOANS = [
    _loan(1, "MEDELLÍN", 67, 2_000_000.0, 400_000.0, "720"),
    _loan(2, "BOGOTA D.C.", 15, 1_300_000.0, 900_000.0, "1"),  # edad atípica, cuota > 50%
    _loan(3, "  cali ", 72, 0.0, 300_000.0, "abc"),  # mesada inválida, score no numérico
]


@pytest.fixture
def raw_parquet(tmp_path):
    path = tmp_path / "test_head_of_data.parquet"
    pq.write_table(pa.Table.from_pylist(SYNTHETIC_LOANS), path)
    return path
