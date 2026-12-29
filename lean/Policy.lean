-- Bất biến quy tắc an toàn cho trợ lý Bình Tân AI (Lean 4, không cần mathlib).
-- Kiểm chứng bằng: lean Policy.lean  (cần Lean 4; app báo "chưa cấu hình" nếu không có lean).

inductive Decision where
  | skip
  | manualReview (reasons : List String)
  | autoConfirm
  deriving Repr, DecidableEq

structure Candidate where
  status : String
  hasPhone : Bool
  hasName : Bool
  hasDepartment : Bool
  dateValid : Bool
  hasCapacity : Bool
  prepaymentOk : Bool
  bhytOk : Bool
  notWalkIn : Bool
  deriving Repr

def evaluate (c : Candidate) : Decision :=
  if c.status != "pending" then Decision.skip
  else
    let reasons : List String :=
      (if c.hasPhone then [] else ["missing_phone"]) ++
      (if c.hasName then [] else ["missing_name"]) ++
      (if c.hasDepartment then [] else ["missing_department"]) ++
      (if c.dateValid then [] else ["invalid_date"]) ++
      (if c.hasCapacity then [] else ["no_capacity"]) ++
      (if c.prepaymentOk then [] else ["prepayment_unpaid"]) ++
      (if c.bhytOk then [] else ["bhyt_pending"]) ++
      (if c.notWalkIn then [] else ["walk_in"])
    if reasons.isEmpty then Decision.autoConfirm else Decision.manualReview reasons

-- Bất biến 1: thiếu số điện thoại thì không bao giờ tự động xác nhận.
theorem missing_phone_never_auto (c : Candidate) (h : c.hasPhone = false) :
    evaluate c != Decision.autoConfirm := by
  unfold evaluate
  split
  · simp
  · simp [h]

-- Bất biến 2: khung giờ hết chỗ thì không bao giờ tự động xác nhận.
theorem no_capacity_never_auto (c : Candidate) (h : c.hasCapacity = false) :
    evaluate c != Decision.autoConfirm := by
  unfold evaluate
  split
  · simp
  · simp [h]

-- Bất biến 3: trạng thái không phải "pending" thì bị bỏ qua.
theorem non_pending_skipped (c : Candidate) (h : c.status != "pending") :
    evaluate c = Decision.skip := by
  unfold evaluate
  simp [h]

-- Bất biến 4: chỉ tự động xác nhận khi mọi điều kiện đều đạt.
theorem all_ok_auto (c : Candidate)
    (hs : c.status = "pending") (hp : c.hasPhone = true) (hn : c.hasName = true)
    (hd : c.hasDepartment = true) (hv : c.dateValid = true) (hc : c.hasCapacity = true)
    (hpay : c.prepaymentOk = true) (hb : c.bhytOk = true) (hw : c.notWalkIn = true) :
    evaluate c = Decision.autoConfirm := by
  unfold evaluate
  simp [hs, hp, hn, hd, hv, hc, hpay, hb, hw]

theorem walk_in_never_auto (c : Candidate) (h : c.notWalkIn = false) :
    evaluate c != Decision.autoConfirm := by
  unfold evaluate
  split
  · simp
  · simp [h]

-- Hai kết quả kiểm tra do Rattle cung cấp. Không dùng Lean để diễn giải văn bản.
inductive ReplyAction where
  | pass | repair | block
  deriving DecidableEq

def release (originalOk repairedOk : Bool) : ReplyAction :=
  if originalOk then .pass else if repairedOk then .repair else .block

theorem pass_only_verified (a b : Bool) (h : release a b = .pass) : a = true := by
  cases a <;> cases b <;> simp_all [release]

theorem repair_only_rechecked (a b : Bool) (h : release a b = .repair) :
    a = false ∧ b = true := by
  cases a <;> cases b <;> simp_all [release]

theorem failed_both_block : release false false = .block := rfl

def actionName : ReplyAction → String
  | .pass => "pass"
  | .repair => "repair"
  | .block => "block"

-- Thứ tự 00, 01, 10, 11. Python chỉ nhận bảng đủ bốn kết quả sau khi Lean thoát thành công.
#eval IO.println ("BTAI_REPLY " ++ String.intercalate " "
  ([release false false, release false true, release true false, release true true].map actionName))
