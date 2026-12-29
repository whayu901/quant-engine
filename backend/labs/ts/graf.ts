// L9b: agent L5 versi TypeScript. Bentuknya sama: state, cabang, jeda manusia.
import { Annotation, Command, END, interrupt, MemorySaver, START, StateGraph } from "@langchain/langgraph";

const State = Annotation.Root({
  id: Annotation<string>(),
  log: Annotation<string[]>({ reducer: (a, b) => a.concat(b), default: () => [] }),
  aksi: Annotation<string>(),
  keputusan: Annotation<string>(),
});

export function bangun(pilih: (log: string[]) => Promise<string>, maks = 5) {
  return new StateGraph(State)
    .addNode("pilih", async (s) => ({ aksi: await pilih(s.log) }))
    .addNode("jalankan", async (s) => ({ log: [s.aksi] }))
    .addNode("manusia", async (s) => ({ keputusan: interrupt({ id: s.id, log: s.log }) as string }))
    .addEdge(START, "pilih")
    .addConditionalEdges("pilih", (s) =>
      s.aksi === "selesai" || s.log.includes(s.aksi) || s.log.length >= maks ? "manusia" : "jalankan", ["manusia", "jalankan"])
    .addEdge("jalankan", "pilih")
    .addEdge("manusia", END)
    .compile({ checkpointer: new MemorySaver() });
}
export { Command };
