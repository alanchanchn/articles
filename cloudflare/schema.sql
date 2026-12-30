CREATE TABLE IF NOT EXISTS article_clicks (
  article_url TEXT NOT NULL,
  visit_date TEXT NOT NULL,
  clicks INTEGER NOT NULL DEFAULT 0 CHECK (clicks >= 0),
  PRIMARY KEY (article_url, visit_date)
);

CREATE INDEX IF NOT EXISTS idx_article_clicks_visit_date
ON article_clicks (visit_date);
