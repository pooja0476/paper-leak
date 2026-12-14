import React, { useEffect, useState } from 'react';

async function apiFetch(url, options = {}) {
  return fetch(url, { ...options, credentials: 'include' });
}

const categories = [
  ['potential_exam_material', 'Potential examination material'],
  ['exam_related_information', 'Exam-related information'],
  ['unrelated_academic', 'Unrelated academic content'],
  ['unrelated_content', 'Unrelated content'],
  ['test_evidence', 'Test evidence'],
  ['uncertain', 'Uncertain – needs further review']
];

const panelStyle = {
  background: 'var(--panel, #fff)',
  border: '1px solid var(--border, #e5e7eb)',
  borderRadius: 12,
  padding: 20,
  marginBottom: 16
};

const fieldStyle = {
  width: '100%',
  padding: '10px 12px',
  border: '1px solid #d1d5db',
  borderRadius: 8,
  marginTop: 6,
  marginBottom: 12,
  font: 'inherit',
  boxSizing: 'border-box'
};

export default function EvidenceManagement({ onNotify }) {
  const [records, setRecords] = useState([]);
  const [archiveRecords, setArchiveRecords] = useState([]);
  const [examinations, setExaminations] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [reviewer, setReviewer] = useState('');
  const [busyId, setBusyId] = useState(null);
  const [decisions, setDecisions] = useState({});

  async function loadData() {
    setLoading(true);
    setError('');

    try {
      const [reviewResponse, examResponse, archiveResponse] = await Promise.all([
        apiFetch(`/api/evidence/review-queue`),
        apiFetch(`/api/examinations`),
        apiFetch(`/api/evidence`)
      ]);

      if (!reviewResponse.ok || !examResponse.ok || !archiveResponse.ok) {
        throw new Error('The backend could not load evidence or examinations.');
      }

      const reviewData = await reviewResponse.json();
      const examData = await examResponse.json();
      const archiveData = await archiveResponse.json();

      setRecords(reviewData.review_queue || []);
      setExaminations(examData.examinations || []);
      setArchiveRecords(archiveData.evidence || []);
    } catch (err) {
      setError(err.message || 'Unable to connect to the Flask API.');
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadData();
  }, []);

  function updateDecision(id, field, value) {
    setDecisions(previous => ({
      ...previous,
      [id]: {
        ...(previous[id] || {}),
        [field]: value
      }
    }));
  }

  async function submitReview(record) {
    const id = record.evidence_db_id ?? record.id;
    const decision = decisions[id] || {};
    const category = decision.category || record.automated_assessment?.category;

    if (!reviewer.trim()) {
      setError('Enter the investigator name before submitting a review.');
      return;
    }

    if (!category) {
      setError('Select a review category.');
      return;
    }

    setBusyId(id);
    setError('');

    try {
      const response = await apiFetch(`/api/evidence/${id}/review`, {
        method: 'PATCH',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          reviewed_category: category,
          reviewer: reviewer.trim(),
          review_notes: decision.notes || ''
        })
      });

      const result = await response.json();

      if (!response.ok) {
        throw new Error(result.error || 'Review submission failed.');
      }

      onNotify?.(`Evidence ${record.evidence_id} reviewed successfully.`);
      await loadData();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusyId(null);
    }
  }

  async function assignExamination(record) {
    const id = record.evidence_db_id;
    const examinationId = decisions[id]?.examinationId;

    if (!examinationId) {
      setError('Select an examination before assigning evidence.');
      return;
    }

    setBusyId(id);
    setError('');

    try {
      const response = await apiFetch(`/api/evidence/${id}/examination`, {
        method: 'PATCH',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          examination_id: Number(examinationId)
        })
      });

      const result = await response.json();

      if (!response.ok) {
        throw new Error(result.error || 'Examination assignment failed.');
      }

      onNotify?.(`Evidence associated with ${result.exam_code}.`);
      await loadData();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusyId(null);
    }
  }

  async function assignArchiveExamination(record) {
    const id = record.id;
    const examinationId = decisions[id]?.archiveExaminationId;

    if (!examinationId) {
      setError('Select an examination for this archived evidence.');
      return;
    }

    setBusyId(id);
    setError('');

    try {
      const response = await apiFetch(`/api/evidence/${id}/examination`, {
        method: 'PATCH',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          examination_id: Number(examinationId)
        })
      });

      const result = await response.json();

      if (!response.ok) {
        throw new Error(result.error || 'Examination association failed.');
      }

      onNotify?.(`Evidence ${record.evidence_id} associated with ${result.exam_code}.`);
      await loadData();
    } catch (err) {
      setError(err.message || 'Unable to associate this evidence.');
    } finally {
      setBusyId(null);
    }
  }

  return (
    <div>
      <div className="page-heading">
        <div>
          <div className="eyebrow">EVIDENCE WORKSPACE</div>
          <h1>Evidence Management</h1>
          <p>Review automated classifications and associate evidence with registered examinations.</p>
        </div>
        <button className="outline" onClick={loadData} disabled={loading}>
          {loading ? 'Loading...' : 'Refresh'}
        </button>
      </div>

      <div style={panelStyle}>
        <h2 style={{ marginTop: 0 }}>Investigator details</h2>
        <label>
          Investigator name
          <input
            style={{ ...fieldStyle, maxWidth: 420 }}
            value={reviewer}
            onChange={event => setReviewer(event.target.value)}
            placeholder="Enter investigator name"
          />
        </label>
        <p style={{ color: '#6b7280', fontSize: 13, marginBottom: 0 }}>
          Your authenticated account is used to access this evidence workspace. The reviewer name is recorded with each submitted review.
        </p>
      </div>

      <div style={panelStyle}>
        <h2 style={{ marginTop: 0 }}>Pending evidence review</h2>
        <p style={{ color: '#6b7280', fontSize: 13 }}>
          This queue contains records classified as uncertain and still awaiting
          investigator review. It is not the complete evidence archive.
        </p>

        {error && (
          <div role="alert" style={{
            background: '#fef2f2',
            color: '#991b1b',
            padding: 12,
            borderRadius: 8,
            marginBottom: 14
          }}>
            {error}
          </div>
        )}

        {loading && <p>Loading evidence from the Flask API...</p>}

        {!loading && records.length === 0 && (
          <div style={{
            padding: 24,
            textAlign: 'center',
            color: '#6b7280',
            background: '#f9fafb',
            borderRadius: 8
          }}>
            <strong>No pending uncertain evidence.</strong>
            <p style={{ marginBottom: 0 }}>
              This does not mean there are no collected evidence records.
            </p>
          </div>
        )}

        {!loading && records.map(record => {
          const id = record.evidence_db_id;
          const assessment = record.automated_assessment || {};
          const decision = decisions[id] || {};

          return (
            <article key={id} style={{
              border: '1px solid #e5e7eb',
              borderRadius: 10,
              padding: 16,
              marginTop: 14
            }}>
              <div style={{
                display: 'flex',
                justifyContent: 'space-between',
                gap: 12,
                flexWrap: 'wrap'
              }}>
                <div>
                  <h3 style={{ margin: '0 0 6px' }}>{record.evidence_id}</h3>
                  <div style={{ color: '#6b7280', fontSize: 13 }}>
                    Source: {record.source || 'Not specified'}
                  </div>
                </div>
                <span style={{
                  background: '#fef3c7',
                  color: '#92400e',
                  borderRadius: 20,
                  padding: '5px 10px',
                  height: 'fit-content',
                  fontSize: 12
                }}>
                  {record.review_status || 'pending'}
                </span>
              </div>

              <div style={{ marginTop: 14 }}>
                <strong>Message</strong>
                <p style={{ whiteSpace: 'pre-wrap', overflowWrap: 'anywhere' }}>
                  {record.message_text || 'No message text available.'}
                </p>

                <strong>Automated classification</strong>
                <p>
                  {assessment.category || 'Unknown'} · Score: {assessment.score ?? 'N/A'}
                </p>
                <p style={{ color: '#6b7280', fontSize: 13 }}>
                  {assessment.reason || 'No classification explanation available.'}
                </p>

                <strong>OCR processing</strong>
                <p>{record.processing_status || 'Not processed'}</p>

                {record.extracted_text && (
                  <details>
                    <summary>View extracted document text</summary>
                    <pre style={{
                      whiteSpace: 'pre-wrap',
                      overflowWrap: 'anywhere',
                      maxHeight: 260,
                      overflow: 'auto',
                      background: '#f9fafb',
                      padding: 12,
                      borderRadius: 8
                    }}>
                      {record.extracted_text}
                    </pre>
                  </details>
                )}

                {record.sha256_hash && (
                  <p style={{ fontSize: 12, overflowWrap: 'anywhere' }}>
                    <strong>SHA-256:</strong> {record.sha256_hash}
                  </p>
                )}

                {record.message_link?.startsWith("https://t.me/") && (
                  <p>
                    <a href={record.message_link} target="_blank" rel="noreferrer">
                      Open original source
                    </a>
                  </p>
                )}
              </div>

              <hr style={{ border: 0, borderTop: '1px solid #e5e7eb', margin: '18px 0' }} />

              <h3>Investigator review</h3>
              <label>
                Reviewed category
                <select
                  style={fieldStyle}
                  value={decision.category ?? assessment.category ?? 'uncertain'}
                  onChange={event => updateDecision(id, 'category', event.target.value)}
                >
                  {categories.map(([value, label]) => (
                    <option key={value} value={value}>{label}</option>
                  ))}
                </select>
              </label>

              <label>
                Review notes
                <textarea
                  style={{ ...fieldStyle, minHeight: 85 }}
                  value={decision.notes || ''}
                  onChange={event => updateDecision(id, 'notes', event.target.value)}
                  placeholder="Record why this classification was accepted or changed..."
                />
              </label>

              <button
                className="primary"
                disabled={busyId === id}
                onClick={() => submitReview(record)}
              >
                {busyId === id ? 'Submitting...' : 'Submit investigator review'}
              </button>

              <hr style={{ border: 0, borderTop: '1px solid #e5e7eb', margin: '18px 0' }} />

              <h3>Associate with an examination</h3>
              <label>
                Registered examination
                <select
                  style={fieldStyle}
                  value={decision.examinationId || ''}
                  onChange={event => updateDecision(id, 'examinationId', event.target.value)}
                >
                  <option value="">Select examination</option>
                  {examinations.map(exam => (
                    <option key={exam.id} value={exam.id}>
                      {exam.exam_code} — {exam.name} ({exam.subject})
                    </option>
                  ))}
                </select>
              </label>

              <button
                className="outline"
                disabled={busyId === id || examinations.length === 0}
                onClick={() => assignExamination(record)}
              >
                Associate examination
              </button>
            </article>
          );
        })}
      </div>

      <div style={panelStyle}>
        <div style={{
          display: 'flex',
          justifyContent: 'space-between',
          alignItems: 'center',
          flexWrap: 'wrap',
          gap: 12
        }}>
          <div>
            <h2 style={{ marginTop: 0, marginBottom: 5 }}>Complete Evidence Archive</h2>
            <p style={{ color: '#6b7280', fontSize: 13, marginTop: 0 }}>
              All collected evidence records, including reviewed and pending records.
            </p>
          </div>
          <strong>{archiveRecords.length} records</strong>
        </div>

        {archiveRecords.length === 0 && (
          <p style={{ color: '#6b7280' }}>
            No evidence records are currently available in the archive.
          </p>
        )}

        {archiveRecords.map(record => {
          const id = record.id;
          const decision = decisions[id] || {};

          return (
            <article key={id} style={{
              border: '1px solid #e5e7eb',
              borderRadius: 10,
              padding: 16,
              marginTop: 14
            }}>
              <div style={{
                display: 'flex',
                justifyContent: 'space-between',
                alignItems: 'center',
                flexWrap: 'wrap',
                gap: 10
              }}>
                <div>
                  <h3 style={{ margin: '0 0 5px' }}>{record.evidence_id}</h3>
                  <span style={{ color: '#6b7280', fontSize: 13 }}>
                    Database record #{record.id} ? {record.source_type || 'Unknown source'}
                  </span>
                </div>
                <span style={{
                  background: record.review_status === 'reviewed' ? '#dcfce7' : '#fef3c7',
                  color: record.review_status === 'reviewed' ? '#166534' : '#92400e',
                  borderRadius: 20,
                  padding: '5px 10px',
                  fontSize: 12
                }}>
                  {record.review_status || 'not reviewed'}
                </span>
              </div>

              <div style={{ marginTop: 12, lineHeight: 1.7 }}>
                <div><strong>Source:</strong> {record.source || 'Not specified'}</div>
                <div><strong>Automated category:</strong> {record.automated_assessment?.category || 'Not classified'}</div>
                <div><strong>Automated score:</strong> {record.automated_assessment?.score ?? 'N/A'}</div>
                <div><strong>Investigator category:</strong> {record.reviewed_category || 'Not reviewed'}</div>
                <div><strong>Reviewer:</strong> {record.reviewer || 'Not assigned'}</div>
                <div><strong>OCR status:</strong> {record.processing_status || 'Not processed'}</div>
                <div><strong>Collection status:</strong> {record.collection_status || 'Not specified'}</div>
                <div><strong>Associated examination:</strong> {record.exam_code || 'Not associated'}</div>
              </div>

              {record.review_notes && (
                <p style={{
                  background: '#f9fafb',
                  padding: 10,
                  borderRadius: 8,
                  fontSize: 13
                }}>
                  <strong>Investigator notes:</strong> {record.review_notes}
                </p>
              )}

              {record.message_text && (
                <details style={{ marginTop: 10 }}>
                  <summary>View collected message text</summary>
                  <p style={{ whiteSpace: 'pre-wrap', overflowWrap: 'anywhere' }}>
                    {record.message_text}
                  </p>
                </details>
              )}

              {record.extracted_text && (
                <details style={{ marginTop: 10 }}>
                  <summary>View extracted document text</summary>
                  <pre style={{
                    whiteSpace: 'pre-wrap',
                    overflowWrap: 'anywhere',
                    maxHeight: 220,
                    overflow: 'auto',
                    background: '#f9fafb',
                    padding: 12,
                    borderRadius: 8
                  }}>
                    {record.extracted_text}
                  </pre>
                </details>
              )}

              {record.sha256_hash && (
                <p style={{ fontSize: 12, overflowWrap: 'anywhere' }}>
                  <strong>SHA-256:</strong> {record.sha256_hash}
                </p>
              )}

              {record.message_link?.startsWith('https://t.me/') && (
                <p>
                  <a href={record.message_link} target="_blank" rel="noreferrer">
                    Open original source
                  </a>
                </p>
              )}

              {record.review_status !== 'reviewed' && (
                <>
                  <hr style={{
                    border: 0,
                    borderTop: '1px solid #e5e7eb',
                    margin: '16px 0'
                  }} />

                  <h4 style={{ margin: '0 0 8px' }}>Investigator review</h4>
                  <label>
                    Reviewed category
                    <select
                      style={fieldStyle}
                      value={decision.category ?? record.automated_assessment?.category ?? 'uncertain'}
                      onChange={event => updateDecision(id, 'category', event.target.value)}
                    >
                      {categories.map(([value, label]) => (
                        <option key={value} value={value}>{label}</option>
                      ))}
                    </select>
                  </label>

                  <label>
                    Review notes
                    <textarea
                      style={{ ...fieldStyle, minHeight: 85 }}
                      value={decision.notes ?? ''}
                      onChange={event => updateDecision(id, 'notes', event.target.value)}
                      placeholder="Explain why this classification was accepted or changed..."
                    />
                  </label>

                  <button
                    className="primary"
                    disabled={busyId === id}
                    onClick={() => submitReview(record)}
                  >
                    {busyId === id ? 'Submitting...' : 'Submit investigator review'}
                  </button>
                </>
              )}

              <hr style={{
                border: 0,
                borderTop: '1px solid #e5e7eb',
                margin: '16px 0'
              }} />

              <h4 style={{ margin: '0 0 8px' }}>Examination association</h4>
              <label>
                Registered examination
                <select
                  style={fieldStyle}
                  value={decision.archiveExaminationId || ''}
                  onChange={event => updateDecision(id, 'archiveExaminationId', event.target.value)}
                >
                  <option value="">Select examination</option>
                  {examinations.map(exam => (
                    <option key={exam.id} value={exam.id}>
                      {exam.exam_code} ? {exam.name} ({exam.subject})
                    </option>
                  ))}
                </select>
              </label>

              <button
                className="outline"
                disabled={busyId === id || examinations.length === 0}
                onClick={() => assignArchiveExamination(record)}
              >
                {busyId === id ? 'Saving...' : 'Associate with examination'}
              </button>
            </article>
          );
        })}
      </div>

      <div className="notice">
        Evidence similarity and automated classifications are investigative
        indicators, not proof of a paper leak. Human verification is required.
      </div>
    </div>
  );
}
