import { describe, expect, it } from "vitest";

import { safeNextPath, signInPathFor } from "@/lib/navigation";

describe("safeNextPath", () => {
  it.each([
    ["/projects/42?tab=chat", "/projects/42?tab=chat"],
    ["/", "/"],
  ])("keeps the in-app path %s", (next, expected) => {
    expect(safeNextPath(next)).toBe(expected);
  });

  it.each([null, undefined, "", "https://evil.example", "//evil.example", "/\\evil.example", "javascript:alert(1)"])(
    "refuses %s and goes home instead",
    (next) => {
      expect(safeNextPath(next)).toBe("/");
    },
  );

  it("never loops back to the sign-in page", () => {
    expect(safeNextPath("/sign-in")).toBe("/");
    expect(safeNextPath("/sign-in?next=%2F")).toBe("/");
  });
});

describe("signInPathFor", () => {
  it("remembers where the user was going", () => {
    expect(signInPathFor("/projects?x=1")).toBe("/sign-in?next=%2Fprojects%3Fx%3D1");
  });
});
