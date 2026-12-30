import { render } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { Masked } from "./Masked";

const covered = (container: HTMLElement) => [...container.querySelectorAll(".weave")].map((e) => e.textContent);

describe("Masked", () => {
  it("covers the dots as one strip and leaves what the mask kept", () => {
    const { container } = render(<Masked text="GB29 •••• •••• 68 19" />);
    expect(covered(container)).toEqual(["•••• ••••"]);
    expect(container.textContent).toBe("GB29 •••• •••• 68 19");
  });

  it("covers each value of a line on its own", () => {
    const { container } = render(<Masked text="Sort code: ••-34-56. Account: ••••5678." />);
    expect(covered(container)).toEqual(["••", "••••"]);
  });

  it("leaves text with nothing masked as it is", () => {
    const { container } = render(<Masked text="Balance due" />);
    expect(container.innerHTML).toBe("Balance due");
  });
});
