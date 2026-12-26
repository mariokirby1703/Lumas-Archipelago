# Shop Sanity

Shop purchases use received AP Star Coins rather than physical level Star Coins.
Each of the six slots is buyable once; purchases are checks and their sold state
survives save reloads and savestate reconciliation. Prices are 1, 2, 2, 3, 5 and
8 AP Star Coins. Native receipts track total received currency and total spent.

Version 0.14.1 imports the reviewed currency requirements for all nine real shops
from the user's logic sheet. They appear in worlds 1-8 and A. There is no World 9
shop: new seeds exclude those six unused catalogue checks. The pool supplies 189
AP Star Coins, covering all 54 real purchases. Old seed patches retain their
original check schema; Fallmart's existing IDs are not shifted.

The generation requirements follow the supplied per-purchase coin counts. They
are inventory-count rules, not a simulator of every possible spending order.
Item-specific shop models remain deferred in `notes/todo.txt`.
