---
type: moc
tags: [jobhunt/moc, jobhunt/concept]
aliases: [Concepts, concept index]
---
# Concepts MOC

> Every idea the project uses: 35 LangGraph/LangChain concepts (in `langgraph/`) and 46 jobhunt-specific ones (in `project/`). Each note says what it is in one sentence, why it matters here, where the code uses it, a short code sketch, gotchas and the chapter/ADR to read next.

Start with [[Glossary]] for one-line definitions, [[Learn MOC]] for the chapters in order.

## LangGraph and LangChain

### Graph basics
[[StateGraph]] · [[State and reducers]] · [[Nodes and edges]] · [[Conditional edges]] · [[Super-step]] · [[Runtime context]] · [[Input and output schemas]]

### Parallelism
[[Send fan-out]] · [[max_concurrency]] · [[Joins]]

### Reliability
[[RetryPolicy]] · [[TimeoutPolicy]] · [[Error handlers]] · [[Idle timeout and heartbeat]]

### LLM nodes and cost
[[init_chat_model]] · [[Structured output]] · [[CachePolicy]]

### Persistence and human-in-the-loop
[[Checkpointer]] · [[Threads]] · [[Durability]] · [[Interrupts]] · [[Command resume]] · [[Time travel]]

### Memory
[[Store]] · [[Embedding index]]

### Composition
[[Subgraphs]]

### Agents
[[create_agent]] · [[Tools and ToolRuntime]] · [[ToolStrategy]] · [[Agent middleware]]

### Streaming and serving
[[Stream modes]] · [[Custom stream]] · [[Agent Server and Studio]] · [[LangSmith tracing]]

### Evaluation
[[LangSmith evaluations]]

## jobhunt concepts

### LLM use
[[Model roles]] · [[LLM budget]] · [[Rules-first funnel]] · [[LLM-as-judge]] · [[Evaluator-optimizer]] · [[Citations]] · [[Prompt version]] · [[Batched classification]] · [[Workflow vs agent]] · [[State mapping]] · [[Errors as data]]

### Evaluation
[[False-answer rate]] · [[Saturated eval set]]

### Privacy
[[Reversible masking]] · [[Profile minimisation]] · [[Env isolation]] · [[Facts file]]

### Side effects and safety
[[At most once]] · [[Write-ahead record]] · [[Partial unique index]] · [[Attempt lifecycle]] · [[Fail closed]] · [[Dry run vs live]] · [[Permission in context]] · [[Approval packet hash]] · [[Leases]] · [[Content-addressed artifacts]] · [[Prompt injection defence]]

### Browser and forms
[[Launch vs attach]] · [[Read-back]] · [[Route interception]] · [[Failure snapshot]] · [[Field key]] · [[Accessible name]] · [[Hand-off]]

### Answers
[[Answer bank]] · [[Facts file]] · [[Batched interrupt]]

### Discovery and triage
[[Board registry]] · [[Source health]] · [[Home-country gates]]

### Mail
[[Security codes]] · [[Job progress stages]]

### Serving
[[Resume requests queue]] · [[Content Security Policy]] · [[Application stages]] · [[Dependency injection]]

## Related
[[Home]] · [[Glossary]] · [[Learn MOC]] · [[Graphs MOC]] · [[Decisions MOC]] · [[Code MOC]] · [[Safety model]] · [[Privacy model]]
