# Module 05: Do not pay twice for the same answer

**Time: 25 minutes** (5 min idea, 10 min threshold sweep, 5 min live run, 5 min exercise)

## Prerequisites (advanced audience)

Vector similarity and cache invalidation. You should have an opinion about TTLs before you arrive.

## The problem

Users ask the same thing in different words. Each phrasing triggers a full model call.

## The fix

A semantic cache embeds each question and returns a stored answer when a new question is similar enough, so no model call happens. Mechanics adapted from [agent-semantic-cache-sample-for-aws](https://github.com/elizabethfuentes12/agent-semantic-cache-sample-for-aws) (Valkey and DynamoDB versions on AWS). This module keeps the idea and removes the infrastructure, so it runs on a laptop.

## Run it

Open `05_semantic_cache.ipynb`. Part A sweeps the similarity threshold and counts hits and wrong hits offline. Part B runs a real model and shows how many calls the cache avoided.

## The trade-off to leave with

Hit rate and wrong hits move together. A threshold is a product decision. Measure both on your own traffic. The sample traffic in `faq.py` is synthetic.

## Exercise

A cache keyed only by meaning can return user A's answer to user B. Add a namespace so entries are scoped per user. Check yourself against `solutions/05_namespaced_cache.py`.

## Stretch exercise (for fast finishers)

Evaluate the threshold on traffic you write yourself, including near-miss questions with different intent. Report hit rate and wrong-hit rate, and propose a per-intent threshold.
