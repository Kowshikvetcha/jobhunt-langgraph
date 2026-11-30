# Graph: `tailor`

```mermaid
---
config:
  flowchart:
    curve: linear
---
graph TD;
	__start__([<p>__start__</p>]):::first
	load_master(load_master)
	rewrite(rewrite)
	check(check)
	compose(compose)
	render(render)
	__end__([<p>__end__</p>]):::last
	__start__ --> load_master;
	check -.-> compose;
	check -.-> rewrite;
	compose --> render;
	load_master -.-> __end__;
	load_master -.-> compose;
	load_master -.-> rewrite;
	rewrite -.-> check;
	rewrite -.-> compose;
	render --> __end__;
	classDef default fill:#f2f0ff,line-height:1.2
	classDef first fill-opacity:0
	classDef last fill:#bfb6fc
```
