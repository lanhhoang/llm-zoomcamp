from rag_helper import RAGBase
from tracer import tracer

INPUT_COST_PER_1M = 0.75
OUTPUT_COST_PER_1M = 4.50


class RAGTraced(RAGBase):
    def search(self, query, num_results=5):
        with tracer.start_as_current_span("search") as span:
            return super().search(query, num_results=num_results)

    def llm(self, prompt):
        with tracer.start_as_current_span("llm") as span:
            response = super().llm(prompt)
            usage = response.usage
            input_tokens = usage.input_tokens
            output_tokens = usage.output_tokens
            span.set_attribute("input_tokens", input_tokens)
            span.set_attribute("output_tokens", output_tokens)

            cost = (
                input_tokens * INPUT_COST_PER_1M / 1_000_000
                + output_tokens * OUTPUT_COST_PER_1M / 1_000_000
            )
            span.set_attribute("cost", cost)
            return response

    def rag(self, query):
        with tracer.start_as_current_span("rag") as span:
            return super().rag(query)