import { render, screen, within } from "@testing-library/react";
import { required } from "@/test/sample";
import { stage, traceReport } from "@/test/trace";
import { PipelinesTable } from "./PipelinesTable";

it("counts each identifier once across requests to different hosts", () => {
  const report = traceReport();
  const trace = required(report.trace);
  const first = required(trace.stages.at(-1));
  const shared = required(first.identifiers[0]);
  trace.stages.push(
    stage(5, {
      component: "SecondClient",
      hosts: ["other.example.com"],
      identifiers: [shared, { ...shared, fingerprint: "id-extra" }],
    }),
  );
  const runs = [{ id: "run", name: "trace.json", report }];
  render(<PipelinesTable pipelines={[{ id: "pipeline:test", name: "test", runs }]} onOpen={vi.fn()} />);
  const row = screen.getByRole("row", { name: /test/ });
  expect(within(row).getAllByRole("cell").at(-1)).toHaveTextContent(/^3$/);
});
