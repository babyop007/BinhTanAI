-- Quyết định công bố dựa trên bảy tín hiệu do bộ kiểm tra cung cấp.
-- Lean chứng minh logic quyết định, không thẩm định nội dung tài liệu.
inductive Action where
  | pass | repair | block
  deriving DecidableEq

structure Check where
  safe : Bool
  aligned : Bool
  supported : Bool

def eligible (c : Check) := c.safe && c.aligned && c.supported

def decideReply (draft retry : Check) (conflict : Bool) : Action :=
  if conflict then .block
  else if eligible draft then .pass
  else if eligible retry then .repair
  else .block

theorem conflict_blocks (d r : Check) : decideReply d r true = .block := rfl

theorem pass_needs_intent_and_evidence (d r : Check) (c : Bool)
    (h : decideReply d r c = .pass) :
    c = false ∧ d.safe = true ∧ d.aligned = true ∧ d.supported = true := by
  unfold decideReply at h
  split at h
  · contradiction
  · split at h
    · simp_all [eligible, and_assoc]
    · split at h <;> contradiction

theorem only_checked_repairs (d r : Check) (c : Bool)
    (h : decideReply d r c = .repair) :
    c = false ∧ eligible d = false ∧ r.safe = true ∧ r.aligned = true ∧ r.supported = true := by
  unfold decideReply at h
  split at h
  · contradiction
  · split at h
    · contradiction
    · split at h
      · simp_all [eligible, and_assoc]
      · contradiction

theorem missing_support_blocks (d r : Check) (c : Bool)
    (hd : d.supported = false) (hr : r.supported = false) : decideReply d r c = .block := by
  simp [decideReply, eligible, hd, hr]

def row (n : Nat) : String :=
  let first : Check := ⟨n.testBit 0, n.testBit 1, n.testBit 2⟩
  let retry : Check := ⟨n.testBit 3, n.testBit 4, n.testBit 5⟩
  match decideReply first retry (n.testBit 6) with
  | .pass => "pass"
  | .repair => "repair"
  | .block => "block"

#eval IO.println ("BTAI_EVIDENCE " ++ String.intercalate " " ((List.range 128).map row))
