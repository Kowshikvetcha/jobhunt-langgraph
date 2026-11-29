# Graph: `application`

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
	answers(answers)
	prepare(prepare)
	approve(approve)
	submit(submit)
	record(record)
	__end__([<p>__end__</p>]):::last
	__start__ --> load_job;
	answers --> prepare;
	approve -.-> record;
	approve -.-> submit;
	load_job -.-> answers;
	load_job -.-> review;
	load_job -.-> tailor;
	prepare -.-> approve;
	prepare -.-> record;
	review -.-> answers;
	review -.-> record;
	review -.-> tailor;
	submit --> record;
	tailor --> prepare;
	record --> __end__;
	classDef default fill:#f2f0ff,line-height:1.2
	classDef first fill-opacity:0
	classDef last fill:#bfb6fc
```
