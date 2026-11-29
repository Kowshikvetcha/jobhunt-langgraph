# Graph: `jd_summary`

```mermaid
---
config:
  flowchart:
    curve: linear
---
graph TD;
	__start__([<p>__start__</p>]):::first
	clean(clean)
	summarize(summarize)
	judge(judge)
	__end__([<p>__end__</p>]):::last
	__start__ --> clean;
	clean --> summarize;
	judge -.-> __end__;
	judge -.-> summarize;
	summarize --> judge;
	classDef default fill:#f2f0ff,line-height:1.2
	classDef first fill-opacity:0
	classDef last fill:#bfb6fc
```
