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
	read_form(read_form)
	tailor(tailor)
	answers(answers)
	answers_again(answers_again)
	fill_form(fill_form)
	prepare(prepare)
	approve(approve)
	submit(submit)
	check_sent(check_sent)
	handoff(handoff)
	record(record)
	__end__([<p>__end__</p>]):::last
	__start__ --> load_job;
	answers --> fill_form;
	answers_again --> fill_form;
	approve -.-> record;
	approve -.-> submit;
	check_sent --> record;
	fill_form --> prepare;
	handoff --> record;
	load_job -.-> read_form;
	load_job -.-> review;
	load_job -.-> tailor;
	prepare -.-> approve;
	prepare -.-> handoff;
	prepare -.-> record;
	read_form --> answers;
	review -.-> read_form;
	review -.-> record;
	review -.-> tailor;
	submit -.-> answers_again;
	submit -.-> check_sent;
	submit -.-> fill_form;
	submit -.-> record;
	tailor --> fill_form;
	record --> __end__;
	classDef default fill:#f2f0ff,line-height:1.2
	classDef first fill-opacity:0
	classDef last fill:#bfb6fc
```
