# Security Policy

## Supported versions

Excalibur is in maintenance mode. Security fixes are released for the latest
minor version only.

| Version | Supported |
| ------- | --------- |
| 1.2.x   | Yes       |
| < 1.2   | No        |

## Reporting a vulnerability

Please do not report security vulnerabilities through public GitHub issues,
discussions or pull requests.

Report them privately through GitHub's
[private vulnerability reporting](https://github.com/camelot-dev/excalibur/security/advisories/new)
("Report a vulnerability" on the repository's Security tab).

Please include:

- the Excalibur and Camelot versions, Python version and operating system
- the executor in use (`SequentialExecutor` or `CeleryExecutor`)
- the HTTP request(s), PDF or steps that reproduce the issue, if you can
  share them
- what an attacker can achieve (for example reading or writing files on the
  server, code execution, or excessive memory or CPU use)

## What to expect

Excalibur is maintained by volunteers, so these are goals rather than
guarantees:

- an acknowledgement within 7 days
- an initial assessment within 14 days
- a fix or mitigation, a GitHub security advisory and a CVE where
  appropriate, coordinated with you before anything is made public

We are happy to credit reporters in the advisory unless you prefer to stay
anonymous.

## Scope

Excalibur is a web application without authentication: anyone who can reach
it can upload PDFs and run extractions. In scope are, for example:

- reading, writing or deleting files outside Excalibur's own upload and
  export directories through a crafted request, filename or PDF
- code execution triggered by a request, an uploaded PDF or a saved rule
- a crafted PDF or request that makes the server use unbounded memory or CPU

Out of scope:

- the absence of authentication itself. Excalibur is meant to run on
  localhost or behind your own access control; do not expose it to
  untrusted networks with confidential data.
- vulnerabilities in Camelot itself (report those to
  [Camelot](https://github.com/camelot-dev/camelot/security)) or in other
  dependencies that Excalibur does not make worse
- issues that need an attacker to already control the server process, its
  configuration or the local filesystem
