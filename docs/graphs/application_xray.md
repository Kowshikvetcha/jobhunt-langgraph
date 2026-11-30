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
	read_form(read_form)
	fill_form(fill_form)
	prepare(prepare)
	approve(approve)
	submit(submit)
	check_sent(check_sent)
	handoff(handoff)
	record(record)
	__end__([<p>__end__</p>]):::last
	__start__ --> load_job;
	answers__save --> fill_form;
	answers_again__save --> fill_form;
	approve -.-> record;
	approve -.-> submit;
	check_sent --> record;
	fill_form --> prepare;
	handoff --> record;
	load_job -.-> read_form;
	load_job -.-> review;
	load_job -.-> tailor__load_master;
	prepare -.-> approve;
	prepare -.-> handoff;
	prepare -.-> record;
	read_form --> answers__collect_questions;
	review -.-> read_form;
	review -.-> record;
	review -.-> tailor__load_master;
	submit -.-> answers_again__collect_questions;
	submit -.-> check_sent;
	submit -.-> fill_form;
	submit -.-> record;
	tailor____end__ --> fill_form;
	record --> __end__;
	subgraph tailor
	tailor__load_master(load_master)
	tailor__rewrite(rewrite)
	tailor__check(check)
	tailor__compose(compose)
	tailor__render(render)
	tailor____end__(<p>__end__</p>)
	tailor__check -.-> tailor__compose;
	tailor__check -.-> tailor__rewrite;
	tailor__compose --> tailor__render;
	tailor__load_master -.-> tailor____end__;
	tailor__load_master -.-> tailor__compose;
	tailor__load_master -.-> tailor__rewrite;
	tailor__rewrite -.-> tailor__check;
	tailor__rewrite -.-> tailor__compose;
	tailor__render --> tailor____end__;
	end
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
	subgraph answers_again
	answers_again__collect_questions(collect_questions)
	answers_again__resolve(resolve)
	answers_again__ask_you(ask_you)
	answers_again__save(save)
	answers_again__ask_you --> answers_again__save;
	answers_again__collect_questions -.-> answers_again__ask_you;
	answers_again__collect_questions -.-> answers_again__resolve;
	answers_again__resolve --> answers_again__ask_you;
	end
	classDef default fill:#f2f0ff,line-height:1.2
	classDef first fill-opacity:0
	classDef last fill:#bfb6fc
```
