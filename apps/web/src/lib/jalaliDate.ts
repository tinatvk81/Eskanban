const PERSIAN_DIGITS = "۰۱۲۳۴۵۶۷۸۹";
const ARABIC_DIGITS = "٠١٢٣٤٥٦٧٨٩";

export function normalizeDateDigits(value: string): string {
  return value.replace(/[۰-۹٠-٩]/g, (digit) => {
    const fa = PERSIAN_DIGITS.indexOf(digit);
    if (fa >= 0) return String(fa);
    const ar = ARABIC_DIGITS.indexOf(digit);
    return ar >= 0 ? String(ar) : digit;
  });
}

function pad(value: number): string {
  return String(value).padStart(2, "0");
}

export function jalaliToGregorian(value: string): string | null {
  const normalized = normalizeDateDigits(value.trim()).replace(/-/g, "/");
  const match = /^(\d{4})\/(\d{1,2})\/(\d{1,2})$/.exec(normalized);
  if (!match) return null;
  const jyInput = Number(match[1]);
  const jm = Number(match[2]);
  const jd = Number(match[3]);
  if (jyInput < 1200 || jyInput > 1600 || jm < 1 || jm > 12 || jd < 1 || jd > 31) return null;

  const jy = jyInput - 979;
  const jMonthDays = [31, 31, 31, 31, 31, 31, 30, 30, 30, 30, 30, 29];
  let jDayNo = 365 * jy + Math.floor(jy / 33) * 8 + Math.floor(((jy % 33) + 3) / 4);
  for (let i = 0; i < jm - 1; i++) jDayNo += jMonthDays[i];
  jDayNo += jd - 1;

  let gDayNo = jDayNo + 79;
  let gy = 1600 + 400 * Math.floor(gDayNo / 146097);
  gDayNo %= 146097;
  let leap = true;
  if (gDayNo >= 36525) {
    gDayNo--;
    gy += 100 * Math.floor(gDayNo / 36524);
    gDayNo %= 36524;
    if (gDayNo >= 365) gDayNo++;
    else leap = false;
  }
  gy += 4 * Math.floor(gDayNo / 1461);
  gDayNo %= 1461;
  if (gDayNo >= 366) {
    leap = false;
    gDayNo--;
    gy += Math.floor(gDayNo / 365);
    gDayNo %= 365;
  }
  const gMonthDays = [31, leap ? 29 : 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31];
  let gm = 0;
  while (gm < 12 && gDayNo >= gMonthDays[gm]) gDayNo -= gMonthDays[gm++];
  const gd = gDayNo + 1;
  const result = `${gy}-${pad(gm + 1)}-${pad(gd)}`;
  return gregorianToJalali(result) === `${jyInput}/${pad(jm)}/${pad(jd)}` ? result : null;
}

export function gregorianToJalali(value: string): string {
  const match = /^(\d{4})-(\d{2})-(\d{2})$/.exec(value);
  if (!match) return "";
  const gyInput = Number(match[1]);
  const gm = Number(match[2]);
  const gd = Number(match[3]);
  if (gm < 1 || gm > 12 || gd < 1 || gd > 31) return "";
  const gy = gyInput - 1600;
  const gMonthDays = [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31];
  let gDayNo = 365 * gy + Math.floor((gy + 3) / 4) - Math.floor((gy + 99) / 100) + Math.floor((gy + 399) / 400);
  for (let i = 0; i < gm - 1; i++) gDayNo += gMonthDays[i];
  const gregorianLeap = (gyInput % 4 === 0 && gyInput % 100 !== 0) || gyInput % 400 === 0;
  if (gm > 2 && gregorianLeap) gDayNo++;
  gDayNo += gd - 1;

  let jDayNo = gDayNo - 79;
  const jNp = Math.floor(jDayNo / 12053);
  jDayNo %= 12053;
  let jy = 979 + 33 * jNp + 4 * Math.floor(jDayNo / 1461);
  jDayNo %= 1461;
  if (jDayNo >= 366) {
    jy += Math.floor((jDayNo - 1) / 365);
    jDayNo = (jDayNo - 1) % 365;
  }
  const jMonthDays = [31, 31, 31, 31, 31, 31, 30, 30, 30, 30, 30, 29];
  let jm = 0;
  while (jm < 11 && jDayNo >= jMonthDays[jm]) jDayNo -= jMonthDays[jm++];
  const jd = jDayNo + 1;
  return `${jy}/${pad(jm + 1)}/${pad(jd)}`;
}

export function toPersianDigits(value: string): string {
  return value.replace(/\d/g, (digit) => PERSIAN_DIGITS[Number(digit)]);
}
