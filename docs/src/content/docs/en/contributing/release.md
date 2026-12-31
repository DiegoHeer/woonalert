---
title: Make a release
sidebar:
  order: 3
---

This page is for the maintainer of woonalert.

[release-please](https://github.com/googleapis/release-please) keeps one release pull request open. It reads the commit
messages: `feat:` raises the middle number of the version, and `fix:` the last one.

Merge that pull request to make a release. GitHub then makes the tag, runs all tests again, and publishes the image for
amd64 and arm64.
