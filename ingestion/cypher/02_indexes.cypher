// Indexes for traversal performance.
// Idempotent.

CREATE INDEX spec_series IF NOT EXISTS
    FOR (s:Specification) ON (s.series);

CREATE INDEX spec_release IF NOT EXISTS
    FOR (s:Specification) ON (s.release);

CREATE INDEX section_spec_id IF NOT EXISTS
    FOR (s:Section) ON (s.specId);

CREATE INDEX section_level IF NOT EXISTS
    FOR (s:Section) ON (s.level);

CREATE INDEX req_spec_id IF NOT EXISTS
    FOR (r:Requirement) ON (r.specId);

CREATE INDEX req_section_num IF NOT EXISTS
    FOR (r:Requirement) ON (r.sectionNum);

CREATE INDEX req_mandatory IF NOT EXISTS
    FOR (r:Requirement) ON (r.isMandatory);

CREATE INDEX req_subject IF NOT EXISTS
    FOR (r:Requirement) ON (r.subject);

CREATE INDEX proc_spec_id IF NOT EXISTS
    FOR (p:Procedure) ON (p.specId);

CREATE INDEX concept_spec_id IF NOT EXISTS
    FOR (c:Concept) ON (c.specId);

CREATE INDEX crossref_from IF NOT EXISTS
    FOR (x:CrossReference) ON (x.fromSpecId, x.fromSection);

CREATE INDEX crossref_to IF NOT EXISTS
    FOR (x:CrossReference) ON (x.toSpecId, x.toSection);
