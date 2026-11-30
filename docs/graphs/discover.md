# Graph: `discover`

```mermaid
---
config:
  flowchart:
    curve: linear
---
graph TD;
	__start__(<p>__start__</p>)
	plan_sources(plan_sources)
	__error_handler__fetch_source(__error_handler__fetch_source)
	fetch_source(fetch_source)
	__error_handler__scan_site(__error_handler__scan_site)
	scan_site(scan_site)
	collect(collect)
	finish(finish)
	__end__(<p>__end__</p>)
	__start__ --> plan_sources;
	collect -.-> fetch_source;
	collect -.-> finish;
	fetch_source --> collect;
	plan_sources -.-> fetch_source;
	plan_sources -.-> finish;
	plan_sources -.-> scan_site;
	scan_site --> collect;
	finish --> __end__;
	classDef default fill:#f2f0ff,line-height:1.2
	classDef first fill-opacity:0
	classDef last fill:#bfb6fc
```
