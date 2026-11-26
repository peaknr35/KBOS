# Entities — the single home for each noun

Runnable schema lives in `product/backend/prisma/schema.prisma` and must match this exactly. Reconcile drift the same day.

| Entity | Key fields (type) | Relations |
|---|---|---|
| User | id, name, email, role(Role), createdAt | has many Order |
| MenuItem | id, name, description, priceCents(int), category(str), available(bool), imageUrl | has many OrderItem |
| Order | id, userId, status(OrderStatus), totalCents(int), stripePaymentId, createdAt | belongs to User; has many OrderItem |
| OrderItem | id, orderId, menuItemId, qty(int), priceCents(int) | belongs to Order, MenuItem |

Enums: `Role = CUSTOMER | STAFF | OWNER`. `OrderStatus = NEW | MAKING | READY | PICKED_UP`.
