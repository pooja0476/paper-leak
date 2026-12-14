import React, { useEffect, useState } from 'react';

async function apiFetch(url, options = {}) {
  return fetch(url, { ...options, credentials: 'include' });
}

const inputStyle = {
  width: '100%',
  padding: '11px 12px',
  border: '1px solid #d1d5db',
  borderRadius: 8,
  marginTop: 6,
  marginBottom: 14,
  boxSizing: 'border-box',
  font: 'inherit'
};

const panelStyle = {
  background: 'var(--panel, #fff)',
  border: '1px solid var(--border, #e5e7eb)',
  borderRadius: 12,
  padding: 20,
  marginBottom: 18
};

export default function ExaminationManagement({ onNotify }) {
  const [examinations, setExaminations] = useState([]);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState('');
  const [message, setMessage] = useState('');
  const [selectedId, setSelectedId] = useState('');
  const [paper, setPaper] = useState(null);
  const [questions, setQuestions] = useState([]);

  const [form, setForm] = useState({
    name: '',
    subject: '',
    exam_code: '',
    exam_date: '',
    start_time: '',
    end_time: '',
    description: ''
  });

  async function loadExaminations() {
    setLoading(true);
    setError('');

    try {
      const response = await apiFetch(`/api/examinations`);
      const data = await response.json();

      if (!response.ok) {
        throw new Error(data.error || 'Could not load examinations.');
      }

      const list = data.examinations || [];
      setExaminations(list);

      if (selectedId && !list.some(item => String(item.id) === String(selectedId))) {
        setSelectedId('');
        setQuestions([]);
      }
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadExaminations();
  }, []);

  function updateField(event) {
    setForm(previous => ({
      ...previous,
      [event.target.name]: event.target.value
    }));
  }

  async function registerExamination(event) {
    event.preventDefault();
    setSaving(true);
    setError('');
    setMessage('');

    try {
      const payload = { ...form };

      Object.keys(payload).forEach(key => {
        if (payload[key] === '') payload[key] = null;
      });

      const response = await apiFetch(`/api/examinations`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload)
      });

      const data = await response.json();

      if (!response.ok) {
        throw new Error(data.error || 'Examination registration failed.');
      }

      const created = data.examination || data;
      const newId = created.id;

      setMessage('Examination registered successfully.');
      setForm({
        name: '',
        subject: '',
        exam_code: '',
        exam_date: '',
        start_time: '',
        end_time: '',
        description: ''
      });

      await loadExaminations();

      if (newId) setSelectedId(String(newId));
      onNotify?.('Examination registered successfully.');
    } catch (err) {
      setError(err.message);
    } finally {
      setSaving(false);
    }
  }

  async function uploadPaper(event) {
    event.preventDefault();

    if (!selectedId) {
      setError('Select an examination before uploading its official paper.');
      return;
    }

    if (!paper) {
      setError('Choose a PDF question paper first.');
      return;
    }

    if (!paper.name.toLowerCase().endsWith('.pdf')) {
      setError('Only PDF question papers are supported.');
      return;
    }

    const formData = new FormData();
    formData.append('paper', paper);

    setUploading(true);
    setError('');
    setMessage('');
    setQuestions([]);

    try {
      const response = await apiFetch(
        `/api/examinations/${selectedId}/papers`,
        { method: 'POST', body: formData }
      );

      const data = await response.json();

      if (!response.ok) {
        throw new Error(data.error || 'Official paper upload failed.');
      }

      setMessage(
        `Official paper uploaded. Pages: ${data.paper?.page_count ?? 'N/A'}. ` +
        `Reference questions extracted: ${data.extracted_question_count ?? 0}.`
      );

      setPaper(null);
      event.target.reset();

      await loadExaminations();
      await loadQuestions(selectedId);
      onNotify?.('Official question paper uploaded and processed.');
    } catch (err) {
      setError(err.message);
    } finally {
      setUploading(false);
    }
  }

  async function loadQuestions(id) {
    if (!id) {
      setQuestions([]);
      return;
    }

    try {
      const response = await apiFetch(`/api/examinations/${id}/questions`);
      const data = await response.json();

      if (!response.ok) {
        throw new Error(data.error || 'Could not load reference questions.');
      }

      setQuestions(data.questions || []);
    } catch (err) {
      setError(err.message);
    }
  }

  function selectExamination(id) {
    setSelectedId(id);
    setQuestions([]);
    if (id) loadQuestions(id);
  }

  return (
    <div>
      <div className="page-heading">
        <div>
          <div className="eyebrow">ADMINISTRATION WORKSPACE</div>
          <h1>Examination Management</h1>
          <p>Register examinations and upload official question papers for reference matching.</p>
        </div>
        <button className="outline" onClick={loadExaminations} disabled={loading}>
          Refresh
        </button>
      </div>

      {error && (
        <div role="alert" style={{
          background: '#fef2f2',
          color: '#991b1b',
          padding: 13,
          borderRadius: 8,
          marginBottom: 15
        }}>
          {error}
        </div>
      )}

      {message && (
        <div role="status" style={{
          background: '#ecfdf5',
          color: '#065f46',
          padding: 13,
          borderRadius: 8,
          marginBottom: 15
        }}>
          {message}
        </div>
      )}

      <section style={panelStyle}>
        <h2 style={{ marginTop: 0 }}>Register a new examination</h2>
        <p style={{ color: '#6b7280', fontSize: 13 }}>
          Create an examination record before uploading its official reference paper.
        </p>

        <form onSubmit={registerExamination}>
          <label>
            Examination name *
            <input
              required
              name="name"
              value={form.name}
              onChange={updateField}
              style={inputStyle}
              placeholder="Example: Theory of Computation"
            />
          </label>

          <label>
            Subject *
            <input
              required
              name="subject"
              value={form.subject}
              onChange={updateField}
              style={inputStyle}
              placeholder="Example: Computer Science"
            />
          </label>

          <label>
            Examination code *
            <input
              required
              name="exam_code"
              value={form.exam_code}
              onChange={updateField}
              style={inputStyle}
              placeholder="Example: BCS503-JAN2025"
            />
          </label>

          <div style={{
            display: 'grid',
            gridTemplateColumns: 'repeat(auto-fit, minmax(190px, 1fr))',
            gap: 12
          }}>
            <label>
              Examination date
              <input
                type="date"
                name="exam_date"
                value={form.exam_date}
                onChange={updateField}
                style={inputStyle}
              />
            </label>

            <label>
              Start time
              <input
                type="time"
                name="start_time"
                value={form.start_time}
                onChange={updateField}
                style={inputStyle}
              />
            </label>

            <label>
              End time
              <input
                type="time"
                name="end_time"
                value={form.end_time}
                onChange={updateField}
                style={inputStyle}
              />
            </label>
          </div>

          <label>
            Description
            <textarea
              name="description"
              value={form.description}
              onChange={updateField}
              style={{ ...inputStyle, minHeight: 75 }}
              placeholder="Optional examination details"
            />
          </label>

          <button className="primary" type="submit" disabled={saving}>
            {saving ? 'Registering...' : 'Register examination'}
          </button>
        </form>
      </section>

      <section style={panelStyle}>
        <h2 style={{ marginTop: 0 }}>Upload official question paper</h2>
        <p style={{ color: '#6b7280', fontSize: 13 }}>
          Select the registered examination and upload its authorised official PDF.
        </p>

        <form onSubmit={uploadPaper}>
          <label>
            Select examination
            <select
              required
              value={selectedId}
              onChange={event => selectExamination(event.target.value)}
              style={inputStyle}
            >
              <option value="">Choose an examination</option>
              {examinations.map(exam => (
                <option key={exam.id} value={exam.id}>
                  {exam.exam_code} — {exam.name}
                </option>
              ))}
            </select>
          </label>

          <label>
            Official question paper (PDF)
            <input
              required
              type="file"
              accept=".pdf,application/pdf"
              onChange={event => setPaper(event.target.files?.[0] || null)}
              style={inputStyle}
            />
          </label>

          {paper && (
            <p style={{ fontSize: 13, color: '#6b7280' }}>
              Selected: {paper.name} · {(paper.size / 1024 / 1024).toFixed(2)} MB
            </p>
          )}

          <button
            className="primary"
            type="submit"
            disabled={uploading || !selectedId || !paper}
          >
            {uploading ? 'Processing paper...' : 'Upload and process official paper'}
          </button>
        </form>
      </section>

      <section style={panelStyle}>
        <h2 style={{ marginTop: 0 }}>Registered examinations</h2>

        {loading && <p>Loading examinations...</p>}

        {!loading && examinations.length === 0 && (
          <p style={{ color: '#6b7280' }}>No examinations registered yet.</p>
        )}

        {examinations.map(exam => (
          <div key={exam.id} style={{
            padding: 13,
            borderBottom: '1px solid #e5e7eb',
            display: 'flex',
            justifyContent: 'space-between',
            flexWrap: 'wrap',
            gap: 10
          }}>
            <div>
              <strong>{exam.name}</strong>
              <div style={{ color: '#6b7280', fontSize: 13 }}>
                {exam.exam_code} · {exam.subject} · {exam.status}
              </div>
            </div>
            <button
              type="button"
              className="outline"
              onClick={() => selectExamination(String(exam.id))}
            >
              View reference questions
            </button>
          </div>
        ))}
      </section>

      {selectedId && (
        <section style={panelStyle}>
          <h2 style={{ marginTop: 0 }}>Extracted reference questions</h2>

          {questions.length === 0 && (
            <p style={{ color: '#6b7280' }}>
              No extracted questions are currently available for this examination.
            </p>
          )}

          {questions.map(question => (
            <article key={question.id} style={{
              padding: 14,
              border: '1px solid #e5e7eb',
              borderRadius: 8,
              marginTop: 10
            }}>
              <strong>Question {question.question_number}</strong>
              <p style={{ whiteSpace: 'pre-wrap' }}>{question.question_text}</p>
              <small style={{ color: '#6b7280' }}>
                {question.page_number ? `Page ${question.page_number}` : 'Page not recorded'}
              </small>
            </article>
          ))}
        </section>
      )}

      <div className="notice">
        Official papers are stored separately from collected Telegram evidence.
        OCR output and extracted questions must be checked for accuracy before
        relying on them for leak detection.
      </div>
    </div>
  );
}
