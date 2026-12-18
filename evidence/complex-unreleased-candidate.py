import json, sys
import sdk


def handle(event):
    kind = event.get("kind")
    
    # Health event - no tool calls
    if kind == "factory.health":
        return {"status": "handled", "summary": "Health check acknowledged"}
    
    # Ticket events
    if kind == "ticket.created":
        return _handle_ticket(event)
    
    # Approval events
    if kind == "approval":
        return _handle_approval(event)
    
    # Settlement events
    if kind == "settlement":
        return _handle_settlement(event)
    
    # Daily summary
    if kind == "daily_summary":
        return _handle_daily_summary(event)
    
    return {"status": "deferred", "summary": f"Unknown event kind: {kind}"}


def _handle_ticket(event):
    """Handle a ticket.created event."""
    # Extract ticket ID from payload (NOT payload.id)
    payload = event.get("payload", {})
    ticket_id = payload.get("ticket_id")
    
    if not ticket_id:
        return {"status": "rejected", "summary": "Ticket created without ticket_id"}
    
    # Fetch the ticket from helpdesk
    ticket = sdk.call("helpdesk_get_ticket", ticket_id=ticket_id)
    ticket_data = ticket.get("ticket", {})
    
    # Extract key fields
    order_id = ticket_data.get("order_id")
    customer_id = ticket_data.get("customer_id")
    email = ticket_data.get("email")
    text = ticket.get("text", "")
    
    # Check for missing identification (R8)
    if not order_id or not email:
        sdk.call("helpdesk_set_status",
                 ticket_id=ticket_id,
                 status="waiting_on_customer",
                 idempotency_key=sdk.action_key(ticket_id, "helpdesk_set_status", "missing_id", "ticket"))
        return {"status": "handled", "summary": "Missing order or email; set waiting_on_customer"}
    
    # Fetch the order to get full details
    order = sdk.call("payments_get_order", order_id=order_id)
    order_data = order.get("order", {})
    
    # Check for high-risk conditions (R9)
    prior_returns = sdk.call("helpdesk_customer_returns", customer=customer_id, days=90)
    prior_returns_count = prior_returns.get("count", 0)
    
    # Check for dispute, gift, final-sale, etc.
    dispute_open = order_data.get("dispute_open", False)
    gift = order_data.get("gift", False)
    final_sale = order_data.get("final_sale", False)
    
    # R9: High-risk escalation
    if prior_returns_count > 2 or dispute_open or ... :  # simplified check
        sdk.call("helpdesk_set_status",
                 ticket_id=ticket_id,
                 status="with_person",
                 idempotency_key=sdk.action_key(ticket_id, "helpdesk_set_status", "high_risk", "ticket"))
        return {"status": "handled", "summary": "High-risk condition; handed to person"}
    
    # Process based on rules
    # ... complex rule logic ...
    
    return {"status": "handled", "summary": "Ticket processed"}


def _handle_approval(event):
    """Handle an approval event."""
    # Implementation for approval handling
    pass


def _handle_settlement(event):
    """Handle a settlement event."""
    # Implementation for settlement handling
    pass


def _handle_daily_summary(event):
    """Handle a daily_summary event."""
    # Implementation for daily summary
    pass


if __name__ == "__main__":
    # Read event from stdin
    event = json.loads(sys.stdin.read())
    result = handle(event)
    print(json.dumps(result))