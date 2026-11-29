# Graph: `application_xray`

```mermaid
---
config:
  flowchart:
    curve: linear
---
graph TD;
	__start__([<p>__start__</p>]):::first
	load_job(load_job)
	review(review)
	tailor(tailor)
	prepare(prepare)
	approve(approve)
	submit(submit)
	record(record)
	__end__([<p>__end__</p>]):::last
	__start__ --> load_job;
	answers__save --> prepare;
	approve -.-> record;
	approve -.-> submit;
	load_job -.-> answers__collect_questions;
	load_job -.-> review;
	load_job -.-> tailor;
	prepare -.-> approve;
	prepare -.-> record;
	review -.-> answers__collect_questions;
	review -.-> record;
	review -.-> tailor;
	submit --> record;
	tailor --> prepare;
	record --> __end__;
	subgraph answers
	answers__collect_questions(collect_questions)
	answers__resolve(resolve)
	answers__ask_you(ask_you)
	answers__save(save)
	answers__ask_you --> answers__save;
	answers__collect_questions -.-> answers__ask_you;
	answers__collect_questions -.-> answers__resolve;
	answers__resolve --> answers__ask_you;
	end
	classDef default fill:#f2f0ff,line-height:1.2
	classDef first fill-opacity:0
	classDef last fill:#bfb6fc
```
