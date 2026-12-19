# Route verified events

Use trusted endpoint configuration and call `targets` on the verified event
type before scheduling deliveries.

```python
from subscriptions import Subscriptions

routes = Subscriptions({
    "https://example.org/orders": ["order.*"],
    "https://example.org/billing": ["order.paid", "invoice.sent"],
})
destinations = routes.targets("order.paid")
```

Matching is case-sensitive. The suffix `.*` matches one or more segments,
so `order.*` matches `order.item.updated` but excludes `orders.created` and
`order`. An empty list subscribes to nothing. Each matching URL appears once.
Use a distinct delivery ID per destination when sharing a dead-letter queue
and keep the original provider event ID in metadata.
