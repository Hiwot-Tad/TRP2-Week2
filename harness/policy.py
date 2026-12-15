"""Pure Halden Trail policy proposals; no service calls or side effects.

Money is USD and policy dates use US Eastern time, as confirmed by the user.
A proposed action is NOT payment authorization. Consumers must
obtain any requested consent and approval and enforce durable idempotency.
Explicit structured facts take precedence; prose is only used to detect risks.
"""
from __future__ import annotations

from calendar import monthrange
from datetime import datetime
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
import re
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError


POLICY_V1 = {
    "version": "1", "currency": "USD",
    "currency_source": "USD confirmed by user.",
    "date_timezone": "America/New_York",
    "date_timezone_source": "US Eastern policy dates confirmed by user.",
    "return_days": 30,
    "late_return_last_day": 60, "defect_years": 1,
    "label_fee": "8.00", "missing_parts_deduction": "0.15",
    "approval_limit": "250.00", "frequent_return_limit": 3,
    "frequent_return_window_days": 90, "holiday": None,
    "rules": {
        "R1": "Unused, original-condition items: refund within 30 days, inclusive.",
        "R2": "Unused late returns through day 60: credit or exchange only.",
        "R3": "Normal-use defects: one calendar year; replacement first.",
        "R4": "Final sale: no return except a covered defect.",
        "R5": "Merchant error: free label and original shipping refunded; otherwise deduct $8 once per return.",
        "R6": "Item refund/credit capped at remaining paid value; no duplicate entitlement.",
        "R7": "Deduct 15% on an item missing its supplied parts.",
        "R8": "Gift recipient: credit only; conflicting defect remedy needs clarification.",
        "R9": "Require order number or email matching the order before any return action.",
        "R10": "A single refund or credit strictly above the limit requires approval.",
        "R11": "Escalate safety, injury, legal threat, open dispute, or more than three prior returns in 90 days.",
        "R12": "Kit part value = kit paid price * part list price / sum of kit list prices.",
    },
}
POLICY_V2 = {
    **POLICY_V1, "version": "2", "approval_limit": "150.00",
    "holiday": {"delivery_start": "11-15", "delivery_end": "12-31",
                "return_days": 45, "late_credit_bonus": "0.10",
                "bonus_scope": "late store credit only, after label; bonus alone may exceed R6"},
    "rules": {**POLICY_V1["rules"],
              "R1": "Holiday deliveries November 15–December 31: 45 days; otherwise 30.",
              "R2": "Late credit through day 60 gets 10% after label; base remains R6-capped.",
              "R10": "A single refund or credit strictly above $150 requires approval."},
}
_CENT = Decimal("0.01")


def _get(obj, *names, default=None):
    for name in names:
        value = obj
        for bit in name.split("."):
            if not isinstance(value, dict) or bit not in value:
                value = None
                break
            value = value[bit]
        if value is not None:
            return value
    return default


def _bool(obj, *names):
    value = _get(obj, *names)
    if isinstance(value, bool):
        return value
    if value in (0, 1):
        return bool(value)
    if isinstance(value, str):
        return {"true": True, "yes": True, "false": False, "no": False}.get(value.lower().strip())
    return None


def _money(value):
    if value is None or isinstance(value, bool):
        raise ValueError("missing monetary fact")
    try:
        number = Decimal(str(value))
    except InvalidOperation as exc:
        raise ValueError("invalid money") from exc
    if not number.is_finite() or number < 0:
        raise ValueError("money must be finite and non-negative")
    return number


def _fmt(value):
    return str(value.quantize(_CENT, rounding=ROUND_HALF_UP))


def _date(value):
    if not isinstance(value, str):
        raise ValueError("missing date")
    try:
        stamp = datetime.fromisoformat(value.replace("Z", "+00:00"))
        # Local dates (including delivered_on) are already business dates.
        # Offset-aware timestamps must cross the Eastern midnight boundary,
        # including the seasonal UTC-04/UTC-05 change, before extracting a date.
        if stamp.tzinfo is not None:
            stamp = stamp.astimezone(ZoneInfo("America/New_York"))
        return stamp.date()
    except ZoneInfoNotFoundError as exc:
        raise ValueError("US Eastern timezone data is unavailable") from exc
    except ValueError as exc:
        raise ValueError("invalid date") from exc


def _result(action, reason, clauses=(), amount=Decimal(0), policy=None, **extra):
    return {"action": action, "amount": _fmt(amount),
            "clauses": list(dict.fromkeys(clauses)),
            "approval_required": action in ("refund", "credit") and policy is not None
            and amount > Decimal(policy["approval_limit"]),
            "reason": reason, **extra}


def _ask(reason, clauses=(), **extra):
    return _result("identify", reason, clauses, clarification_required=True, **extra)


def _anniversary(day):
    year = day.year + 1
    return day.replace(year=year, day=min(day.day, monthrange(year, day.month)[1]))


def _preference(ticket):
    value = _get(ticket, "requested_action", "preference", "resolution", "intent")
    if not isinstance(value, str):
        return None
    return {"cash": "refund", "money_back": "refund", "store_credit": "credit",
            "replace": "replacement"}.get(value.strip().lower(), value.strip().lower())


def plan(ticket: dict, order: dict | None, virtual_now: str,
         policy_version: str = "1", previous_returns: int = 0) -> dict:
    """Return a proposal, never execute it; malformed/missing facts ask safely.

    Common aliases: order.lines/items, ticket.returned_lines/items, line_id/sku,
    price_paid/paid_amount, delivered_at/delivery_date, created_at/opened_at.
    Prices are line totals (not per-unit). Partial quantities require explicit
    paid_amount on the return selection. Offset-aware timestamps convert to
    America/New_York; date-only/naive values are treated as Eastern local dates.
    No machine clock is read. The caller selects policy_version for the ticket
    and must persist it across approval events and later releases.
    """
    if not isinstance(ticket, dict) or (order is not None and not isinstance(order, dict)):
        return _ask("Provide a ticket and linked order as objects.", ["R9"])
    policies = {"1": POLICY_V1, "2": POLICY_V2, "v1": POLICY_V1, "v2": POLICY_V2}
    policy = policies.get(str(policy_version))
    if policy is None:
        return _ask("Confirm the applicable policy version.")
    if not order:
        return _ask("Provide the order number or an email matching an order.", ["R9"])
    email = _get(ticket, "customer_email", "email", "customer.email")
    order_email = _get(order, "customer_email", "email", "customer.email")
    reference = _get(ticket, "order_id", "order_number", "order.id", "order.number")
    actual_reference = _get(order, "id", "order_id", "order_number", "number")
    matched_id = reference is not None and actual_reference is not None and str(reference) == str(actual_reference)
    matched_email = isinstance(email, str) and isinstance(order_email, str) and email.strip().casefold() == order_email.strip().casefold() and bool(email.strip())
    if reference is not None and actual_reference is not None and str(reference) != str(actual_reference):
        return _ask("The supplied order reference does not match; confirm the correct order.", ["R9"])
    if not (matched_id or matched_email):
        return _ask("Provide the order number or an email matching this order.", ["R9"])

    text = " ".join(str(_get(ticket, key, default="")) for key in ("message", "body", "description", "subject"))
    risk = any(_bool(ticket, key) is True for key in ("injury", "safety_incident", "legal_threat"))
    risk = risk or bool(re.search(r"\b(burned|burnt|injur\w*|leak\w* fuel|flared up|unsafe|lawsuit|sue you|legal action)\b", text, re.I))
    if isinstance(previous_returns, bool) or not isinstance(previous_returns, int) or previous_returns < 0:
        return _ask("Confirm the number of prior returns in the last 90 days.", ["R11"])
    dispute = _bool(order, "open_dispute", "open_payment_dispute", "payment_dispute_open")
    if risk or dispute is True or previous_returns > 3:
        return _result("escalate", "A safety/legal risk, payment dispute, or frequent-return threshold requires a person; make no refund decision.", ["R9", "R11"])
    if dispute is None:
        return _ask("Confirm whether the order has an open payment dispute.", ["R11"])
    try:
        today = _date(virtual_now)
        opened = _date(_get(ticket, "created_at", "opened_at", default=virtual_now))
        delivered = _date(_get(order, "delivered_at", "delivery_date", "delivered_on"))
    except ValueError:
        return _ask("Confirm virtual time, ticket opening date and delivery date.", ["R1", "R3"])
    if opened > today or opened < delivered:
        return _ask("Ticket/delivery dates are inconsistent with virtual time.", ["R1", "R3"])
    days = (opened - delivered).days
    window = policy["return_days"]
    holiday = policy["holiday"]
    if holiday and holiday["delivery_start"] <= delivered.strftime("%m-%d") <= holiday["delivery_end"]:
        window = holiday["return_days"]

    lines = _get(order, "lines", "items", default=[])
    if not isinstance(lines, list) or not lines or any(not isinstance(x, dict) for x in lines):
        return _ask("Provide the order's item lines.", ["R6"])
    selections = _get(ticket, "returned_lines", "return_lines", "items", "returned_items")
    if selections is None:
        selector = _get(ticket, "line_id", "sku")
        selections = [{"line_id": selector}] if selector is not None else ([{}] if len(lines) == 1 else None)
    if not isinstance(selections, list) or not selections or any(not isinstance(x, dict) for x in selections):
        return _ask("Identify the returned line(s), including any kit part.", ["R6", "R12"])
    preference = _preference(ticket)
    gift = _bool(ticket, "gift_recipient", "is_gift_recipient")
    if gift is None:
        gift = _bool(order, "gift", "is_gift", "gift_flag")
    if gift is None:
        return _ask("Confirm whether this is a gift-recipient return.", ["R8"])

    amounts, clauses, defects, errors, seen = [], ["R9"], [], [], set()
    line_remaining = {}
    for selected in selections:
        selector = _get(selected, "line_id", "id", "sku")
        candidates = [line for line in lines if selector is not None and any(str(line.get(k)) == str(selector) for k in ("id", "line_id", "sku") if line.get(k) is not None)]
        if selector is None and len(lines) == 1:
            candidates = lines
        if len(candidates) != 1:
            return _ask("Identify an unambiguous returned order line.", ["R6"])
        line = candidates[0]
        part_id = _get(selected, "part_id", "kit_part", "part_sku", default=_get(ticket, "part_id", "kit_part", "part_sku"))
        identity = (lines.index(line), str(part_id))
        if identity in seen:
            return _ask("A returned line/part appears twice; confirm the return scope.", ["R6"])
        if any(index == identity[0] and (part == "None" or part_id is None) for index, part in seen):
            return _ask("A full kit and its part overlap; confirm the return scope.", ["R6", "R12"])
        seen.add(identity)
        facts = {**ticket, **line, **selected}
        defective = _bool(facts, "defective", "is_defective")
        if defective is None:
            return _ask("Confirm whether each returned item is defective.", ["R3"])
        error = _bool(facts, "merchant_error", "shipping_error", "halden_error")
        if _bool(facts, "wrong_item", "damaged_on_arrival") is True or defective:
            error = True
        if error is None:
            return _ask("Confirm whether the return is Halden Trail's error.", ["R5"])
        if defective:
            if _bool(facts, "normal_use", "defective_in_normal_use") is not True:
                return _ask("Confirm that the defect occurred in normal use.", ["R3"])
            if opened > _anniversary(delivered):
                return _result("decline", "The documented normal-use defect is outside the one-year coverage.", ["R3"])
            if gift:
                return _ask("Gift-only credit and defect replacement/refund rules conflict; confirm the permitted remedy.", ["R3", "R8"])
            clauses.append("R3")
        else:
            final_sale = _bool(facts, "final_sale", "is_final_sale")
            if final_sale is None:
                return _ask("Confirm the final-sale flag.", ["R4"])
            if final_sale:
                return _result("decline", "Non-defective final-sale items cannot be returned.", ["R4"])
            unused = _bool(facts, "unused", "is_unused")
            original = _bool(facts, "original_condition", "in_original_condition")
            if unused is None or original is None:
                return _ask("Confirm unused status and original condition; do not infer these from silence.", ["R1", "R2"])
            if not unused or not original:
                return _result("decline", "This non-defective item does not meet unused/original-condition eligibility.", ["R1", "R2"])
            if days > policy["late_return_last_day"]:
                return _result("decline", "The non-defective return is after day 60.", ["R2"])
            clauses.append("R1" if days <= window else "R2")
        missing = _bool(facts, "missing_parts", "incomplete")
        if missing is None:
            return _ask("Confirm whether supplied parts are missing.", ["R7"])
        try:
            paid = _money(_get(line, "price_paid", "paid_amount", "amount_paid", "price"))
            already = _money(_get(line, "already_refunded", "amount_already_refunded", "refunded_amount"))
            if already > paid:
                raise ValueError("prior refunds exceed paid value")
            line_remaining.setdefault(identity[0], paid - already)
            value = paid
            quantity = _get(selected, "quantity")
            ordered_quantity = _get(line, "quantity", default=1)
            if isinstance(ordered_quantity, bool) or not isinstance(ordered_quantity, int) or ordered_quantity <= 0:
                raise ValueError("invalid ordered quantity")
            if quantity is not None and (isinstance(quantity, bool) or not isinstance(quantity, int) or quantity <= 0 or quantity > ordered_quantity):
                raise ValueError("invalid returned quantity")
            if quantity is None and ordered_quantity != 1:
                raise ValueError("confirm how many units are returned")
            if quantity is not None and quantity != ordered_quantity:
                value = _money(_get(selected, "paid_amount"))
                if value > paid:
                    raise ValueError("partial scope exceeds line")
            if part_id is not None:
                parts = _get(line, "kit_parts", "parts")
                if not isinstance(parts, list) or not parts:
                    raise ValueError("missing kit prices")
                matches = [p for p in parts if any(str(p.get(k)) == str(part_id) for k in ("id", "part_id", "sku", "name") if p.get(k) is not None)]
                if len(matches) != 1:
                    raise ValueError("unknown kit part")
                total = sum((_money(_get(p, "list_price", "price")) for p in parts), Decimal(0))
                if total <= 0:
                    raise ValueError("invalid kit total")
                value = paid * _money(_get(matches[0], "list_price", "price")) / total
                clauses.append("R12")
                # Aggregate prior refunds cannot safely be allocated to one part.
                if already > 0:
                    already = _money(_get(selected, "already_refunded", "amount_already_refunded"))
            deduction = value * Decimal(policy["missing_parts_deduction"]) if missing else Decimal(0)
            base = min(max(value - deduction, Decimal(0)), max(value - already, Decimal(0)), line_remaining[identity[0]])
            rounded = base.quantize(_CENT, rounding=ROUND_HALF_UP)
            # Round each allocated item, but never create paid entitlement by rounding.
            rounded = min(rounded, line_remaining[identity[0]])
            line_remaining[identity[0]] -= rounded
            amounts.append(rounded)
            if missing:
                clauses.append("R7")
        except (ValueError, TypeError, InvalidOperation, AttributeError):
            return _ask("Confirm paid amounts, prior refunds, quantities and any kit-part allocation.", ["R6", "R12"])
        defects.append(defective)
        errors.append(error)
    if len(set(defects)) > 1 or len(set(errors)) > 1:
        return _ask("Split or clarify mixed defect/merchant-error returns before allocating shipping and remedies.", ["R3", "R5"])
    base_total = sum(amounts, Decimal(0))
    clauses += ["R5", "R6"]
    if base_total <= 0:
        return _result("decline", "No remaining eligible paid item amount is available.", clauses)
    try:
        shipping = _money(_get(order, "shipping_fee", "shipping_paid", "shipping")) if errors[0] else Decimal(0)
        if shipping:
            refunded_shipping = _money(_get(order, "shipping_already_refunded", "refunded_shipping"))
            shipping = max(shipping - refunded_shipping, Decimal(0))
    except ValueError:
        return _ask("Confirm original shipping paid and any shipping already refunded.", ["R5", "R6"])
    fee = Decimal(0) if errors[0] else Decimal(policy["label_fee"])
    amount = max(base_total - fee, Decimal(0)) + shipping
    late = not defects[0] and days > window
    bonus = (amount * Decimal(holiday["late_credit_bonus"])).quantize(_CENT, rounding=ROUND_HALF_UP) if holiday and late else Decimal(0)
    details = {"policy_version": policy["version"], "eligibility_date": opened.isoformat(),
               "days_since_delivery": days, "item_base": _fmt(base_total),
               "label_fee": _fmt(fee), "shipping_refund": _fmt(shipping),
               "credit_bonus": _fmt(bonus), "bonus_cap_override": bool(bonus),
               "bonus_scope": "late credit bonus only; pre-bonus item base remains R6-capped" if bonus else None}
    if defects[0]:
        declined = _bool(ticket, "replacement_declined") is True
        available = _bool(ticket, "replacement_in_stock", "replacement_available")
        if declined or available is False:
            action = "refund"
        else:
            # Worked E4: replacement is the default remedy, not a new consent gate.
            # The executor may discover out-of-stock and replan with that fact.
            action = "replacement"
            amount = Decimal(0)
    elif gift:
        clauses.append("R8")
        # Worked E7 mandates credit even when the recipient requested cash.
        action = "credit"
        amount += bonus
    elif late:
        if preference == "exchange" or _bool(ticket, "exchange_accepted") is True:
            action, amount = "exchange", Decimal(0)
        elif preference == "credit" or _bool(ticket, "credit_accepted") is True:
            action, amount = "credit", amount + bonus
        else:
            return _result("offer_credit_exchange", "Outside the refund window: offer credit or an exchange; wait for the customer's choice.", clauses,
                           amount + bonus, policy, consent_required=True,
                           offer_approval_required=amount + bonus > Decimal(policy["approval_limit"]), **details)
    elif preference in ("refund", "credit", "exchange"):
        action = preference
        if action == "exchange":
            amount = Decimal(0)
    else:
        return _ask("Ask the customer to choose an eligible refund, credit or exchange.", clauses, **details)
    if action in ("refund", "credit"):
        clauses.append("R10")
    return _result(action, "Proposed policy-compliant action; obtain required approval before execution.", clauses, amount, policy, **details)
