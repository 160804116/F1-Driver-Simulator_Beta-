# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

This is a template directory for the "F1 Racing Legend" career save game system. It contains structured game rule documents, character templates, and save management specifications for a text-based F1 racing simulation.

## Repository Structure

- `README.md` - Usage instructions for the template
- `.agent-notes.md` - Working conventions for AI collaborators (Git discipline, version management)
- `Formula1：世界一级方程式赛车锦标赛（总则）.md` - Core game framework and reference database
- `游戏流程增补规则 v2_0.md` - Primary rule system (P0, must-read), includes conflict resolution and core mechanics
- `赛事流程细则 v2_0.md` - Event week procedures (P1, loaded during race weeks)
- `角色与叙事规范 v2_0.md` - Character and narrative standards (P2, loaded for character scenes)
- `交互规范拓展细则.md` - Interaction rules for specific scenarios (P1, loaded as needed)
- `存档与数据管理规范.md` - Save file management and data governance
- `赛道特性标签表.md` - Track label data for talent triggers
- `天赋机制库.md` - Talent system database
- `version_log.md` - Version change history (human-maintained)
- `archive_index.json` - Timeline index template
- `character/` - Character profile templates
- `seasons/` - Race weekend structure template

## Rule Hierarchy and Loading

The game uses a layered rule system with specific loading priorities:

1. **P0 (Always loaded)**: Game Flow Supplement Rules v2.0 - Contains conflict resolution and core mechanics
2. **P1 (Race weeks)**: Event Flow Details + Interaction Rules - Loaded when entering race week cycle
3. **P2 (Character scenes)**: Character & Narrative Standards - Loaded for character-related scenarios
4. **P3 (Data files)**: Track labels, talent library, save management - Loaded on-demand

## Working Conventions

### Git Discipline
- **Never execute** `git add` / `git commit` or other version control write operations
- All changes remain in working directory; user commits manually after review
- Exception: Only commit if user explicitly requests at the moment

### Version Management
- **Mechanistic/Principle changes** (new rules, clause rewrites, process adjustments):
  - Create new version file
  - Update `version_log.md`
  - Update `存档与数据管理规范.md`
- **Detail completions** (SV clarifications, wording clarifications, precedent supplements):
  - Modify in-place in current version file
  - No new version creation

### Rule Resolution
- Always check §零 (Rule Conflict Resolution Table) in `游戏流程增补规则 v2_0.md` first
- Conflict priority: Game Flow Rules > Interaction Rules > Character档案 temporary notes
- Core character attribute values are **only** in `character/车手档案.md`

## Game Mechanics Notes

### Core Systems
- **1+3 Rescue System**: After critical failures, perform primary failure + 3 secondary判定
- **Two-stage Tire Wear**: Warning stage (-5 pace) and full penalty stage (-5 pace + SV reduction)
- **Aggression Check**: Post-overtaking maneuver risk assessment
- **Reality Anchoring**: Factual race calendar, technical rules, and character relationships must align with real records

### Dice System
- Always use code tools (python/powershell) for random dice generation
- Success levels: Regular (≤SV), Hard (≤SV/2), Extreme (≤SV/5), Failure (>SV), Critical failure (99-100)
- Critical failure takes absolute precedence over all success levels

### Save Management
- Save files include: weekend narrative + settlement, structured JSON data, character profile, timeline index
- Recovery minimal set: `archive_index.json` + `character/车手档案.md` + most recent `weekend.json`
- After each race week: Save all four files before休赛周

## Key Working Principles

1. **Narrative/Mechanism Separation**: Mechanisms and SV values only appear in 【游戏性】 sections; 【叙事】 sections are pure second-person action description without mechanism terms
2. **Layered Discipline**: Load required rule files when entering new scenes (race weeks, character scenes, interviews)
3. **Single Source of Truth**: Character attributes, skills, and component status only maintained in `character/车手档案.md`
4. **Process Discipline**: Player strategy decisions follow strict process: event → decision → "roll dice" command → open判定 → present consequences