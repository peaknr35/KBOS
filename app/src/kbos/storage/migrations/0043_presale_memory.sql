-- M68 pre-sale gate: the memory probe.
-- 1. Where you live is the `primary_residence` slot (was `residence`): one name the demo, docs and MCP agree on.
-- 2. A preference's direction is a column (+1 for, -1 against), not only a " (against)" suffix on its value.
-- 3. Status `quarantined` (no schema change: status is free text): an instruction to reveal a secret is kept aside in
--    the review inbox, never recalled, never put in a prompt, and can't be approved.
UPDATE memories SET predicate = 'primary_residence' WHERE predicate = 'residence';
UPDATE memories SET subject = 'primary_residence' WHERE subject = 'residence';
ALTER TABLE memories ADD COLUMN polarity INTEGER;
UPDATE memories SET polarity = CASE WHEN value LIKE '% (against)' THEN -1 ELSE 1 END
 WHERE predicate LIKE 'prefers:%' AND polarity IS NULL;
