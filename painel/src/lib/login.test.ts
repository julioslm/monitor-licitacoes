import { describe, expect, it } from "vitest";
import { motivoLogin } from "../components/Login";

describe("motivoLogin", () => {
  it("diz a causa real do erro", () => {
    expect(motivoLogin("Invalid login credentials")).toMatch(/incorretos/);
    expect(motivoLogin("Email not confirmed")).toMatch(/confirmada/);
    expect(motivoLogin("Email logins are disabled")).toMatch(/desligada/);
    expect(motivoLogin("algo estranho")).toMatch(/algo estranho/);
  });
});
