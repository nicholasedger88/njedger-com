-- Existing URLs still use kind; keep it aligned with the public writing type.
UPDATE entries SET writing_type = 'story'
WHERE kind = 'story' AND writing_type != 'story';

UPDATE entries SET writing_type = 'creative'
WHERE kind = 'blog' AND writing_type = 'story';

CREATE TRIGGER entries_writing_type_insert
BEFORE INSERT ON entries
WHEN (NEW.kind = 'story') != (NEW.writing_type = 'story')
BEGIN
    SELECT RAISE(ABORT, 'kind and writing_type disagree');
END;

CREATE TRIGGER entries_writing_type_update
BEFORE UPDATE OF kind, writing_type ON entries
WHEN (NEW.kind = 'story') != (NEW.writing_type = 'story')
BEGIN
    SELECT RAISE(ABORT, 'kind and writing_type disagree');
END;
