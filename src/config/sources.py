"""Official Union Budget 2026-2027 PDF source registry."""

from dataclasses import dataclass


@dataclass(frozen=True)
class BudgetDocument:
    """Metadata describing an official Union Budget PDF source."""

    filename: str
    url: str
    title: str
    doc_type: str
    fiscal_year: str = "2026-27"
    is_bilingual: bool = False
    is_two_column: bool = False


BUDGET_SOURCES: tuple[BudgetDocument, ...] = (
    BudgetDocument(
        filename="budget_speech.pdf",
        url="https://www.indiabudget.gov.in/doc/budget_speech.pdf",
        title="Budget Speech 2026-2027",
        doc_type="speech",
    ),
    BudgetDocument(
        filename="memo.pdf",
        url="https://www.indiabudget.gov.in/doc/memo.pdf",
        title="Memorandum Explaining Provisions in the Finance Bill, 2026",
        doc_type="tax_memo",
    ),
    BudgetDocument(
        filename="budget_at_a_glance.pdf",
        url="https://www.indiabudget.gov.in/doc/Budget_at_Glance/budget_at_a_glance.pdf",
        title="Budget at a Glance 2026-2027",
        doc_type="budget_glance",
        is_bilingual=True,
    ),
    BudgetDocument(
        filename="frbm1.pdf",
        url="https://www.indiabudget.gov.in/doc/frbm1.pdf",
        title="Statements of Fiscal Policy under the FRBM Act, 2003",
        doc_type="frbm",
        is_two_column=True,
    ),
)

VALID_DOC_TYPES: tuple[str, ...] = tuple(doc.doc_type for doc in BUDGET_SOURCES)
