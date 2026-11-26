# Roles & permissions

Guard both API and UI. A route checks the session role before doing anything.

| Role | Can |
|---|---|
| CUSTOMER | browse menu, place & pay for own orders, view own order status |
| STAFF | everything a customer can, plus view the live queue and advance order status |
| OWNER | everything staff can, plus edit the menu and view the dashboard |

Anonymous visitors can browse the menu and build a cart, but must log in to pay.
