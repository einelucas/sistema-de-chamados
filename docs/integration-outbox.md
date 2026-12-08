# Nexotiva delivery outbox

Opening events are committed alongside the ticket and its integration link.
All integration changes are persisted even if webhook configuration is
temporarily absent. The authenticated `POST /api/v1/integrations/nexotiva/tickets/outbox/process`
endpoint drains one event and can be invoked by the Nexotiva scheduled worker
without interactive traffic. Existing retry leases/backoff and dead-letter
retention remain in place. Deploy the updated Nexotiva receiver first because
older receivers do not understand the new opening event. No new Central DB
migration is required: the existing `mail_payload` JSON stores the snapshot.
