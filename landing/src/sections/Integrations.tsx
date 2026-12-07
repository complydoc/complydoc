import { FlaskIcon, TreeStructureIcon } from "@phosphor-icons/react";
import { BrandLogo } from "@/components/BrandLogo";
import { Logo } from "@/components/Logo";
import { type CodeTab, CodeTabs } from "@/components/CodeTabs";
import { Section, TextLink } from "@/components/Section";
import { links, VERSION } from "@/links";

const TABS: CodeTab[] = [
  {
    value: "load",
    label: "complydoc.load",
    icon: <Logo withName={false} size={12} />,
    lang: "python",
    code: `import complydoc as cd

doc = cd.load("annual-report.pdf")   # reads, masks, removes, on your machine
doc.text                             # what your model gets
doc.masked                           # how many values were masked
doc.removed                          # hidden passages taken out
doc.verdict                          # ready, careful or stop`,
    note: "Takes a path, a folder, a string, a Docling result or the documents another loader returned.",
  },
  {
    value: "langchain",
    label: "LangChain",
    icon: <BrandLogo brand="langchain" />,
    lang: "python",
    code: `from langchain_pymupdf4llm import PyMuPDF4LLMLoader
import complydoc as cd

docs = cd.load(PyMuPDF4LLMLoader("contract.pdf").load())   # same documents, cleaned

report = cd.inspect_documents(PyMuPDF4LLMLoader("contract.pdf"))
report.loader.network_attempts                             # what the loader tried to reach`,
    note: "Any loader with load(), load_data() or lazy_load() works, as does any callable that returns documents.",
  },
  {
    value: "llamaindex",
    label: "LlamaIndex",
    icon: <BrandLogo brand="llamaindex" />,
    lang: "python",
    code: `from llama_index.core import SimpleDirectoryReader
import complydoc as cd

nodes = cd.load(SimpleDirectoryReader("./documents").load_data())

# or as a step in a pipeline, with what each step changed recorded
from complydoc.integrations.llamaindex import as_transform
pipeline = IngestionPipeline(transformations=[
    as_transform(cd.MaskIdentifiers()),
    as_transform(cd.DropHiddenPassages()),
    splitter,
    embed_model,
])`,
    note: "Each step records its changes, and the document each was made in, in step.changes.",
  },
  {
    value: "local",
    label: "Docling & Unstructured",
    icon: <BrandLogo brand="docling" />,
    lang: "python",
    code: `from langchain_pymupdf4llm import PyMuPDF4LLMLoader
import complydoc as cd

report = cd.compare_loaders(
    {
        "pymupdf4llm": PyMuPDF4LLMLoader,
        "docling": cd.parsers.docling(),
        "unstructured": cd.parsers.unstructured(strategy="hi_res"),
    },
    paths="./documents",
    facts=["Payment is due within thirty days"],
)
report.to_pandas("loaders")   # text, identifiers, facts, failures and time per loader`,
    note: "The first loader is the baseline. The others are compared against it per document and per page.",
  },
  {
    value: "hosted",
    label: "LlamaParse & Azure",
    icon: <BrandLogo brand="azure" />,
    lang: "python",
    code: `report = cd.compare_loaders(
    {
        "pymupdf4llm": PyMuPDF4LLMLoader,
        "llamaparse": cd.parsers.llamaparse(tier="agentic"),
        "azure": cd.parsers.azure_document_intelligence(endpoint=ENDPOINT, api_key=KEY),
    },
    paths="./documents",
    allow_network=True,   # hosted parsers run only when you say so
    cache_dir=".cache",   # parse each file once, compare as often as you like
)`,
    note: "Hosted parsers are priced per page at their published rates.",
  },
  {
    value: "pytest",
    label: "pytest",
    icon: <FlaskIcon />,
    lang: "python",
    code: `import complydoc as cd

def test_documents_are_safe_to_index():
    report = cd.full_audit("./documents")
    (cd.expect(report)
        .no_hidden(severity="high")
        .no_failures()
        .no_regressions("baseline.json"))`,
    note: "A failed expectation lists every document and page that broke it.",
  },
  {
    value: "ci",
    label: "GitHub Actions",
    icon: <TreeStructureIcon />,
    lang: "yaml",
    code: `on:
  pull_request:
    paths: ["documents/**", "policy.yaml"]

jobs:
  check:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v5
      - uses: complydoc/complydoc@v${VERSION}
        with:
          path: documents
          policy: policy.yaml
          sarif: true   # failures in code scanning`,
    note: "Posts a summary on the pull request, and fails the job when an error rule in policy.yaml fails.",
  },
];

export function Integrations() {
  return (
    <Section
      id="integrations"
      title="Works with your loaders, or wraps them"
      lead="Use cd.load on its own, or hand it what your loader returned and get the same documents back, cleaned."
    >
      <CodeTabs tabs={TABS} />
      <p className="mt-6 text-sm text-muted-foreground">
        <TextLink href={links.api}>Python API</TextLink> ·{" "}
        <TextLink href={links.cli}>Command line</TextLink> ·{" "}
        <TextLink href={links.playground}>Runnable examples</TextLink>
      </p>
    </Section>
  );
}
