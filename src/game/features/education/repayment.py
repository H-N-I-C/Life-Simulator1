"""Income-contingent student-loan repayment (A-owned engine rule).

BACKLOG (Claude's browser play): the legacy flat $1,000-3,000 yearly
repayment posted even with NO income, driving unemployed graduates
below zero while living with parents. Frozen rule: repay ONLY when the
player's yearly income is above the threshold, as a percentage of the
income ABOVE it; no payment otherwise (the debt remains and accrues
the configured interest). A scheduled repayment is additionally capped
at the cash on hand — it can never drive cash negative.
"""

# A config (D validator input): all money ints
STUDENT_LOAN_INCOME_THRESHOLD = 15000
STUDENT_LOAN_REPAYMENT_RATE = 0.09       # of income ABOVE the threshold
STUDENT_LOAN_INTEREST_BP = 300           # accrues in no-payment years


def yearly_income(player):
    """The year's income proxy for the debt_service phase (which runs
    AFTER work_income): the active salary, else 0."""
    return int(player.salary) if getattr(player, "has_job", False) \
        else 0


def income_contingent_repayment(player):
    """Scheduled repayment for this year: 0 below the threshold,
    rate x (income - threshold) above it, capped by the outstanding
    balance AND by the cash on hand (never negative cash)."""
    income = yearly_income(player)
    if income <= STUDENT_LOAN_INCOME_THRESHOLD:
        return 0
    amount = round((income - STUDENT_LOAN_INCOME_THRESHOLD)
                   * STUDENT_LOAN_REPAYMENT_RATE)
    amount = max(1, amount)
    amount = min(amount, int(player.student_loan))
    amount = min(amount, max(0, int(player.money)))
    return amount


def accrue_interest(player):
    """No-payment year: the debt remains and grows by the configured
    simple interest (model state only, no cash leg)."""
    interest = round(int(player.student_loan)
                     * STUDENT_LOAN_INTEREST_BP / 10000)
    player.student_loan += interest
    return interest
