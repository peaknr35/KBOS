-- M60: when you last said a memory is still true. Set when you state it, approve it, resolve it, repeat it or confirm
-- it; facts unconfirmed for longer than [memory] confirm_after_days are asked about ("Still true?"), never dropped.
ALTER TABLE memories ADD COLUMN confirmed_at TEXT;
UPDATE memories SET confirmed_at = created_at WHERE status = 'active' AND COALESCE(trust, 'high') = 'high';
