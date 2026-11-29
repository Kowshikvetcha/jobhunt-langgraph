# Graph: `triage`

```mermaid
---
config:
  flowchart:
    curve: linear
---
graph TD;
	__start__(<p>__start__</p>)
	select_jobs(select_jobs)
	__error_handler__fetch_jd(__error_handler__fetch_jd)
	fetch_jd(fetch_jd)
	apply_rules(apply_rules)
	__error_handler__assess_fit(__error_handler__assess_fit)
	assess_fit(assess_fit)
	review(review)
	__error_handler__judge(__error_handler__judge)
	judge(judge)
	finish(finish)
	__end__(<p>__end__</p>)
	__start__ --> select_jobs;
	apply_rules -.-> assess_fit;
	apply_rules -.-> finish;
	assess_fit --> review;
	fetch_jd --> apply_rules;
	judge --> finish;
	review -.-> finish;
	review -.-> judge;
	select_jobs -.-> apply_rules;
	select_jobs -.-> fetch_jd;
	finish --> __end__;
	classDef default fill:#f2f0ff,line-height:1.2
	classDef first fill-opacity:0
	classDef last fill:#bfb6fc
```
