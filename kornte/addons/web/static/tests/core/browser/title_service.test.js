import { beforeEach, describe, expect, test } from "@odoo/hoot";
import { getService, makeMockEnv } from "@web/../tests/web_test_helpers";

describe.current.tags("headless");

let titleService;

beforeEach(async () => {
    await makeMockEnv();
    titleService = getService("title");
});

test("simple title", () => {
    titleService.setParts({ one: "MyKornte" });
    expect(titleService.current).toBe("MyKornte");
});

test("add title part", () => {
    titleService.setParts({ one: "MyKornte", two: null });
    expect(titleService.current).toBe("MyKornte");
    titleService.setParts({ three: "Import" });
    expect(titleService.current).toBe("MyKornte - Import");
});

test("modify title part", () => {
    titleService.setParts({ one: "MyKornte" });
    expect(titleService.current).toBe("MyKornte");
    titleService.setParts({ one: "Zopenerp" });
    expect(titleService.current).toBe("Zopenerp");
});

test("delete title part", () => {
    titleService.setParts({ one: "MyKornte" });
    expect(titleService.current).toBe("MyKornte");
    titleService.setParts({ one: null });
    expect(titleService.current).toBe("Kornte");
});

test("all at once", () => {
    titleService.setParts({ one: "MyKornte", two: "Import" });
    expect(titleService.current).toBe("MyKornte - Import");
    titleService.setParts({ one: "Zopenerp", two: null, three: "Sauron" });
    expect(titleService.current).toBe("Zopenerp - Sauron");
});

test("get title parts", () => {
    expect(titleService.current).toBe("");
    titleService.setParts({ one: "MyKornte", two: "Import" });
    expect(titleService.current).toBe("MyKornte - Import");
    const parts = titleService.getParts();
    expect(parts).toEqual({ one: "MyKornte", two: "Import" });
    parts.action = "Export";
    expect(titleService.current).toBe("MyKornte - Import"); // parts is a copy!
});
