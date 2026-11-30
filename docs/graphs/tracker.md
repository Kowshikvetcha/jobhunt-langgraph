# Graph: `tracker`

```mermaid
---
config:
  flowchart:
    curve: linear
---
graph TD;
	__start__(<p>__start__</p>)
	fetch_mail(fetch_mail)
	screen(screen)
	__error_handler__classify(__error_handler__classify)
	classify(classify)
	match(match)
	finish(finish)
	__end__(<p>__end__</p>)
	__start__ --> fetch_mail;
	classify --> match;
	fetch_mail --> screen;
	match --> finish;
	screen -.-> classify;
	screen -.-> match;
	finish --> __end__;
	classDef default fill:#f2f0ff,line-height:1.2
	classDef first fill-opacity:0
	classDef last fill:#bfb6fc
```
