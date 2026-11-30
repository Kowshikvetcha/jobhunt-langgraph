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
	fill_form(fill_form)
	prepare(prepare)
	approve(approve)
	submit(submit)
	check_sent(check_sent)
	record(record)
	__end__([<p>__end__</p>]):::last
	__start__ --> load_job;
	answers --> fill_form;
	approve -.-> record;
	approve -.-> submit;
	check_sent --> record;
	fill_form --> prepare;
	load_job -.-> answers;
	load_job -.-> review;
	load_job -.-> tailor;
	prepare -.-> approve;
	prepare -.-> record;
	review -.-> answers;
	review -.-> record;
	review -.-> tailor;
	submit -.-> check_sent;
	submit -.-> fill_form;
	submit -.-> record;
	tailor --> fill_form;
	record --> __end__;
	classDef default fill:#f2f0ff,line-height:1.2
	classDef first fill-opacity:0
	classDef last fill:#bfb6fc
```
