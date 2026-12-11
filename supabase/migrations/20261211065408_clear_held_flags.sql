-- The transcript used to mark an offer the referee had clamped to the seller's floor. With the hours beside it,
-- that mark gave the private floor away (price divided by hours). New rows no longer set it; clear the old ones.
update public.messages set held = false where held;
