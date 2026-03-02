-- ================================================================
-- Repo-to-Rubric Scorer — Supabase Setup Script
-- Run this in your Supabase SQL Editor (supabase.com → SQL Editor)
-- ================================================================

-- 1. Rubric criteria table
CREATE TABLE IF NOT EXISTS challenge_rubric (
  id          SERIAL PRIMARY KEY,
  name        TEXT NOT NULL,
  description TEXT NOT NULL,
  max_points  INTEGER NOT NULL,
  created_at  TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- 2. Scores table
CREATE TABLE IF NOT EXISTS scores (
  id             SERIAL PRIMARY KEY,
  repo_url       TEXT NOT NULL,
  total_score    INTEGER NOT NULL,
  breakdown_json JSONB,
  feedback_text  TEXT,
  created_at     TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- 3. Seed the rubric (edit descriptions to match your event)
INSERT INTO challenge_rubric (name, description, max_points) VALUES
  (
    'Code Quality',
    'Is the code clean, readable, and well-structured? Are there meaningful variable names, proper indentation, and comments where needed?',
    25
  ),
  (
    'Prompt Design',
    'Are prompts well-crafted, specific, and stored as variables or config rather than hardcoded strings? Is there evidence of prompt engineering best practices?',
    25
  ),
  (
    'Implementation',
    'Does the application actually work end-to-end? Is the core feature implemented and functional based on the README description?',
    25
  ),
  (
    'Documentation',
    'Is the README clear and complete? Does it explain what the project does, how to run it, and any setup steps?',
    25
  );

-- 4. Verify
SELECT * FROM challenge_rubric;
