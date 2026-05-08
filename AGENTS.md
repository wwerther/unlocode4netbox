# AGENTS

This is your source of truth. Always keep it up to date and add important decisions etc. to this file.
Optimize this file so you know what is needed.
Please also create a TODO.md and README.md for this project to track how this project shall be used and what other tasks are still open.

All documentation Must be in English. If the developer uses another language answer to him in his preferred language.

## Guardrails

* Keep it simple
* Use only additional libraries if needed
* If default Bash Shell Script is sufficient it is ok. But we should avoid a chain of tools at the end a single execution should do the job.
* Separate Configuration from Code

## Project description

Implement the following flow

Download **source** if not already present as **zip** location.
Unzip **zip** to a temporary directory
Read **input** XML-File and parse it into **output**

**input** sample can be found in **docs/codelist.sample.xml**
**output** should look like **docs/un_locode.sample.py**

Additional enrichments can be found in **docs/functionclassifier.md** and **docs/statusindicators.md** which may be useful for prefiltering output
