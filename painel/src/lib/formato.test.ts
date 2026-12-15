import { describe, expect, it } from "vitest";
import { linkSeguro } from "./formato";

describe("linkSeguro", () => {
  it("aceita http e https (qualquer caixa)", () => {
    expect(linkSeguro("https://pncp.gov.br/app/editais/1/2026/3")).toBe("https://pncp.gov.br/app/editais/1/2026/3");
    expect(linkSeguro("http://exemplo.mg.gov.br/edital")).toBe("http://exemplo.mg.gov.br/edital");
    expect(linkSeguro("HTTPS://X.COM")).toBe("HTTPS://X.COM");
    expect(linkSeguro("  https://x.com/a  ")).toBe("https://x.com/a");
  });
  it("rejeita esquemas perigosos, relativos e vazios", () => {
    expect(linkSeguro("javascript:alert(1)")).toBeNull();
    expect(linkSeguro(" JavaScript:alert(1)")).toBeNull();
    expect(linkSeguro("data:text/html,<script>")).toBeNull();
    expect(linkSeguro("//evil.com")).toBeNull();
    expect(linkSeguro("www.prefeitura.mg.gov.br")).toBeNull();
    expect(linkSeguro("")).toBeNull();
    expect(linkSeguro(null)).toBeNull();
    expect(linkSeguro(undefined)).toBeNull();
  });
});
