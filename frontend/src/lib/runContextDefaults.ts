import type { PipelineDetail } from "../api/client";

/** Sensible defaults when triggering crawler pipelines from the UI. */
export function defaultRunContext(
  pipeline: PipelineDetail,
): Record<string, unknown> {
  const name = pipeline.name;
  if (
    name === "parallel_storage_site_crawler" ||
    name === "llm_based_site_crawler"
  ) {
    const ctx: Record<string, unknown> = {
      crawl_edges: ["https://www.example.com/"],
      extraction_spec_path: "crawler_specs/example_company_overview.yaml",
    };
    if (name === "parallel_storage_site_crawler") {
      ctx.parallel_processor = "core-fast";
    }
    if (name === "llm_based_site_crawler") {
      ctx.max_depth = 2;
      ctx.max_pages = 25;
    }
    return ctx;
  }
  return {};
}
