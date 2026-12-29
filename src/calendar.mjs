const enc = new TextEncoder();
const dec = new TextDecoder();
function fail(msg) { throw new Error(msg); }
function esc(v) {
  return v.replace(/\\/g, "\\\\").replace(/;/g, "\\;").replace(/,/g, "\\,")
    .replace(/\r\n|\r|\n/g, "\\n")
    .replace(/[\u0000-\u0008\u000B\u000C\u000E-\u001F\u007F]/g, "");
}
function fold(line) {
  const b = enc.encode(line), parts = [];
  let s = 0;
  while (s < b.length) {
    const limit = parts.length ? 74 : 75;
    let e = Math.min(s + limit, b.length);
    if (e < b.length) while (e > s && (b[e] & 0xc0) === 0x80) e--;
    parts.push(dec.decode(b.slice(s, e)));
    s = e;
  }
  return parts.join("\r\n ");
}
const pad = (n, l = 2) => String(n).padStart(l, "0");
function daysIn(y, m) {
  return m === 2 ? (y % 4 === 0 && (y % 100 !== 0 || y % 400 === 0) ? 29 : 28)
    : [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31][m - 1];
}
export function makeCalendar({ day, time, title, uid, minutes = 30, alarm = 60, description = "" } = {}) {
  const dm = typeof day === "string" && /^(\d{4})-(\d{2})-(\d{2})$/.exec(day);
  if (!dm) fail("Ngày không đúng định dạng YYYY-MM-DD.");
  const [y, mo, d] = dm.slice(1).map(Number);
  if (y < 1 || mo < 1 || mo > 12 || d < 1 || d > daysIn(y, mo)) fail("Ngày không hợp lệ.");
  const tm = typeof time === "string" && /^([01]\d|2[0-3]):([0-5]\d)$/.exec(time);
  if (!tm) fail("Giờ không đúng định dạng HH:MM.");
  const hh = Number(tm[1]), mm = Number(tm[2]);
  if (typeof uid !== "string" || !/^[A-Za-z0-9-]+$/.test(uid) || uid.length > 64) fail("UID không hợp lệ.");
  if (typeof title !== "string" || !title.trim() || title.length > 1000) fail("Tiêu đề không hợp lệ.");
  if (typeof description !== "string" || description.length > 5000) fail("Mô tả không hợp lệ.");
  if (!Number.isInteger(minutes) || minutes < 1 || minutes > 1440) fail("Thời lượng phải là số nguyên từ 1 đến 1440 phút.");
  if (!Number.isInteger(alarm) || alarm < 0 || alarm > 10080) fail("Báo trước phải là số nguyên từ 0 đến 10080 phút.");
  let total = hh * 60 + mm + minutes;
  let ey = y, em = mo, ed = d + Math.floor(total / 1440);
  total %= 1440;
  while (ed > daysIn(ey, em)) {
    ed -= daysIn(ey, em);
    if (++em > 12) { em = 1; ey++; }
  }
  if (ey > 9999) fail("Ngày kết thúc vượt quá năm 9999.");
  const fmt = (a, b, c, e, f) => `${pad(a, 4)}${pad(b)}${pad(c)}T${pad(e)}${pad(f)}00`;
  const now = new Date();
  const stamp = `${pad(now.getUTCFullYear(), 4)}${pad(now.getUTCMonth() + 1)}${pad(now.getUTCDate())}T${pad(now.getUTCHours())}${pad(now.getUTCMinutes())}${pad(now.getUTCSeconds())}Z`;
  const summary = esc(`Nhắc việc cá nhân: ${title.trim()}`);
  const lines = [
    "BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Personal Reminder//VI//EN",
    "CALSCALE:GREGORIAN", "METHOD:PUBLISH",
    "BEGIN:VTIMEZONE", "TZID:Asia/Ho_Chi_Minh",
    "BEGIN:STANDARD", "DTSTART:19700101T000000", "TZOFFSETFROM:+0700",
    "TZOFFSETTO:+0700", "TZNAME:Hồ Chí Minh (UTC+7)", "END:STANDARD", "END:VTIMEZONE",
    "BEGIN:VEVENT", `UID:${uid}`, `DTSTAMP:${stamp}`,
    `DTSTART;TZID=Asia/Ho_Chi_Minh:${fmt(y, mo, d, hh, mm)}`,
    `DTEND;TZID=Asia/Ho_Chi_Minh:${fmt(ey, em, ed, Math.floor(total / 60), total % 60)}`,
    `SUMMARY:${summary}`
  ];
  if (description) lines.push(`DESCRIPTION:${esc(description)}`);
  lines.push(
    "BEGIN:VALARM", "ACTION:DISPLAY", `DESCRIPTION:${summary}`,
    `TRIGGER:${alarm ? `-PT${alarm}M` : "PT0S"}`,
    "END:VALARM", "END:VEVENT", "END:VCALENDAR"
  );
  return lines.map(fold).join("\r\n") + "\r\n";
}