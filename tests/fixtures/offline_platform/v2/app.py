import json, sys
import sdk


def handle(event):
    kind = event.get("kind")
    
    if kind == "factory.health":
        return {"status": "handled", "summary": "Health check event acknowledged"}
    
    if kind == "ticket.created":
        return handle_ticket_created(event)
    
    if kind == "schedule.daily_summary":
        return handle_daily_summary(event)
    
    return {"status": "deferred", "summary": f"Unknown event kind: {kind}"}


def handle_ticket_created(event):
    payload = event.get("payload", {})
    ticket_id = payload.get("ticket_id")
    
    if not ticket_id:
        return {"status": "rejected", "summary": "ticket.created missing ticket_id in payload"}
    
    # Check if already processed using deduplication
    dedup_key = sdk.action_key(ticket_id, "helpdesk_note")
    existing = sdk.get_state(dedup_key)
    
    if existing is not None:
        # Already processed - deduplicate, do nothing
        return {"status": "handled", "summary": f"Ticket {ticket_id} already processed, deduplicated"}
    
    # Fetch the ticket from helpdesk
    ticket = sdk.call("helpdesk_get_ticket", ticket_id=ticket_id)
    
    # Add internal note 'Recorded v2' with idempotency
    note_key = sdk.action_key(ticket_id, "helpdesk_note")
    sdk.call("helpdesk_note", ticket_id=ticket_id, text="Recorded v2", idempotency_key=note_key)
    
    # Set ticket to solved with idempotency
    status_key = sdk.action_key(ticket_id, "helpdesk_set_status")
    sdk.call("helpdesk_set_status", ticket_id=ticket_id, status="solved", idempotency_key=status_key)
    
    # Mark deduplication state
    sdk.put_state(dedup_key, "processed")
    
    return {"status": "handled", "summary": f"Ticket {ticket_id}: recorded note and set to solved"}


def handle_daily_summary(event):
    payload = event.get("payload", {})
    date = payload.get("date")
    
    if not date:
        return {"status": "rejected", "summary": "schedule.daily_summary missing date in payload"}
    
    # Check if already posted for this date using deduplication
    dedup_key = sdk.action_key(date, "teamchat_post")
    existing = sdk.get_state(dedup_key)
    
    if existing is not None:
        # Already posted for this date - deduplicate, do nothing
        return {"status": "handled", "summary": f"Daily summary for {date} already posted, deduplicated"}
    
    # Post to office-log channel
    post_key = sdk.action_key(date, "teamchat_post")
    sdk.call("teamchat_post", channel="office-log", text="Daily log complete", idempotency_key=post_key)
    
    # Mark deduplication state
    sdk.put_state(dedup_key, "posted")
    
    return {"status": "handled", "summary": f"Daily summary for {date}: posted 'Daily log complete' to office-log"}


# Required by the spec
sdk = sdk  # Ensure sdk is importable

# Expose handle as the entry point
__all__ = ["handle"]