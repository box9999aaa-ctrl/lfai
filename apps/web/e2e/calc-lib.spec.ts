import { expect, test } from "@playwright/test";
import {
  buildRequest,
  EMPTY_FORM,
  firstInvalidField,
  normalizeDecimal,
  todayInKazakhstan,
  validate,
} from "../src/lib/calc-form";
import { formatCalendarDays, formatPercent, formatTenge } from "../src/lib/format";

const TODAY = "2026-11-21";

const valid = {
  ...EMPTY_FORM,
  debtAmount: "1 500 000,50",
  dueDate: "2025-06-01",
};

test.describe("calculator form logic", () => {
  test("accepts spaces, comma and dot as decimal separators", () => {
    expect(normalizeDecimal("1 500 000,50")).toBe("1500000.50");
    expect(normalizeDecimal("1 500 000.5")).toBe("1500000.5");
    expect(normalizeDecimal("")).toBe("");
    expect(normalizeDecimal("12abc")).toBeNull();
    expect(normalizeDecimal("-5")).toBeNull();
    expect(normalizeDecimal("1.2.3")).toBeNull();
  });

  test("a minimal valid form has no errors", () => {
    expect(validate(valid, TODAY)).toEqual({});
  });

  test("required fields are reported in screen order", () => {
    const errors = validate(EMPTY_FORM, TODAY);
    expect(errors).toEqual({ debtAmount: "required", dueDate: "required" });
    expect(firstInvalidField(errors)).toBe("debtAmount");
  });

  test("amount limits mirror the API", () => {
    expect(validate({ ...valid, debtAmount: "0" }, TODAY).debtAmount).toBe("amountPositive");
    expect(validate({ ...valid, debtAmount: "10,005" }, TODAY).debtAmount).toBe("amountInvalid");
    expect(validate({ ...valid, debtAmount: "1000000000001" }, TODAY).debtAmount).toBe(
      "amountTooLarge",
    );
    expect(validate({ ...valid, debtAmount: "1000000000000" }, TODAY).debtAmount).toBeUndefined();
  });

  test("date limits: real calendar dates between 2000 and ten years ahead", () => {
    expect(validate({ ...valid, dueDate: "2025-02-30" }, TODAY).dueDate).toBe("dateInvalid");
    expect(validate({ ...valid, dueDate: "1999-12-31" }, TODAY).dueDate).toBe("dateOutOfRange");
    expect(validate({ ...valid, dueDate: "2036-11-18" }, TODAY).dueDate).toBeUndefined();
    // 3650 days after 2026-11-21 is 2036-11-18 (three leap days in between), as on the API.
    expect(validate({ ...valid, dueDate: "2036-11-19" }, TODAY).dueDate).toBe("dateOutOfRange");
  });

  test("penalty rate and cap rules", () => {
    expect(validate({ ...valid, penaltyRate: "100,5" }, TODAY).penaltyRate).toBe("rateRange");
    expect(validate({ ...valid, penaltyRate: "abc" }, TODAY).penaltyRate).toBe("rateInvalid");
    expect(validate({ ...valid, penaltyRate: "0,1", penaltyCap: "0" }, TODAY).penaltyCap).toBe(
      "capRange",
    );
    expect(validate({ ...valid, penaltyRate: "0,1", penaltyCap: "1001" }, TODAY).penaltyCap).toBe(
      "capRange",
    );
    // A cap without a rate would be silently ignored by the API, so it is an error here.
    expect(validate({ ...valid, penaltyCap: "10" }, TODAY).penaltyCap).toBe("capNeedsRate");
    expect(validate({ ...valid, penaltyRate: "0,1", penaltyCap: "10" }, TODAY)).toEqual({});
  });

  test("a payment needs a date", () => {
    expect(validate({ ...valid, paidAmount: "100" }, TODAY).paidDate).toBe("paidDateRequired");
    expect(validate({ ...valid, paidAmount: "100", paidDate: "2026-01-01" }, TODAY)).toEqual({});
    expect(validate({ ...valid, paidAmount: "0" }, TODAY)).toEqual({});
  });

  test("request body: strings only, optional keys omitted, plaintiff is a legal entity", () => {
    expect(buildRequest(valid)).toEqual({
      debt_amount: "1500000.50",
      due_date: "2025-06-01",
      plaintiff: "legal_entity",
    });
    expect(
      buildRequest({
        ...valid,
        penaltyRate: "0,1",
        penaltyCap: "10",
        paidAmount: "200 000",
        paidDate: "2026-01-15",
      }),
    ).toEqual({
      debt_amount: "1500000.50",
      due_date: "2025-06-01",
      penalty_rate_percent_per_day: "0.1",
      penalty_cap_percent: "10",
      paid_amount: "200000",
      paid_date: "2026-01-15",
      plaintiff: "legal_entity",
    });
  });

  test("a cap without a rate is not sent, a zero payment is not sent", () => {
    const body = buildRequest({ ...valid, penaltyCap: "10", paidAmount: "0", paidDate: "2026-01-01" });
    expect(body.penalty_cap_percent).toBeUndefined();
    expect(body.paid_amount).toBeUndefined();
    expect(body.paid_date).toBeUndefined();
  });

  test("today is the Kazakhstan calendar date (UTC+5)", () => {
    expect(todayInKazakhstan(new Date("2026-11-20T19:30:00Z"))).toBe("2026-11-21");
    expect(todayInKazakhstan(new Date("2026-11-20T18:30:00Z"))).toBe("2026-11-20");
  });
});

test.describe("display formatting", () => {
  test("tenge: grouped digits, comma decimals, symbol after the number", () => {
    expect(formatTenge("1500000")).toBe("1 500 000 ₸");
    expect(formatTenge("1500000.00")).toBe("1 500 000 ₸");
    expect(formatTenge("1234.5")).toBe("1 234,50 ₸");
    expect(formatTenge("0.07")).toBe("0,07 ₸");
    expect(formatTenge("999999999999.99")).toBe("999 999 999 999,99 ₸");
    expect(formatTenge("not a number")).toBe("—");
  });

  test("percent without trailing zeros", () => {
    expect(formatPercent("3.00")).toBe("3 %");
    expect(formatPercent("1.5")).toBe("1,5 %");
  });

  test("calendar days with Russian plural forms", () => {
    expect(formatCalendarDays("ru", 1)).toBe("1 календарный день");
    expect(formatCalendarDays("ru", 2)).toBe("2 календарных дня");
    expect(formatCalendarDays("ru", 5)).toBe("5 календарных дней");
    expect(formatCalendarDays("ru", 21)).toBe("21 календарный день");
    expect(formatCalendarDays("ru", 11)).toBe("11 календарных дней");
    expect(formatCalendarDays("kk", 5)).toBe("5 күнтізбелік күн");
  });
});
