---
id: M7
title: Integrations
status: review
updated: 2026-10-24
---
# M7 — Integrations

## Goal
Notion connector, WhatsApp Cloud API webhook, Obsidian plugin.

## Deliverables
- integrations/notion.py, whatsapp.py
- packages/obsidian-plugin

## Acceptance test
Webhook rejects bad signatures; duplicate WhatsApp message ids are ignored.

## Human check
Owner runs the acceptance test (or reads its output) and sets `status: done`.
