import React, { useEffect, useState } from 'react';
import { createRoot } from 'react-dom/client';
import { request } from './api';
import './styles.css';

const pageSize = 20;
const labels = { total: 'Total assets', available: 'Available', assigned: 'Assigned', maintenance: 'In maintenance' };
const events = {
  'asset.assigned': 'Asset assigned', 'asset.returned': 'Asset returned',
  'asset.created': 'Asset created', 'asset.updated': 'Asset updated', 'asset.archived': 'Asset archived',
  'maintenance.started': 'Maintenance started', 'maintenance.completed': 'Maintenance completed',
  'inventory.reconciled': 'Inventory reconciled',
};

function Brand() {
  return <div className="brand"><span className="brand-mark" aria-hidden="true">▦</span> IT Asset Management</div>;
}

function ErrorMessage({ message }) {
  return message && <p className="error" role="alert">{message}</p>;
}

function SignIn({ onSignIn }) {
  const [register, setRegister] = useState(false);
  const [message, setMessage] = useState('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);

  async function submit(event) {
    event.preventDefault();
    const data = Object.fromEntries(new FormData(event.currentTarget));
    if (!data.otp_code) delete data.otp_code;
    setBusy(true);
    setError('');
    setMessage('');
    try {
      if (register) {
        await request('/auth/register', { method: 'POST', data });
        setRegister(false);
        setMessage('Account created. Sign in to continue.');
      } else {
        const result = await request('/auth/login', { method: 'POST', data });
        const account = await request('/auth/me', { token: result.access_token });
        onSignIn(result.access_token, account);
      }
    } catch (failure) {
      setError(failure.message);
    } finally {
      setBusy(false);
    }
  }

  return <main className="auth-layout">
    <Brand />
    <section className="panel auth-panel">
      <h1>{register ? 'Create your account' : 'Sign in'}</h1>
      <form onSubmit={submit} key={String(register)} className="stack">
        {register && <label>Full name<input name="full_name" autoComplete="name" required maxLength="150" /></label>}
        <label>Email<input name="email" type="email" autoComplete="username" required /></label>
        <label>Password<input name="password" type="password" autoComplete={register ? 'new-password' : 'current-password'} minLength={register ? 15 : 1} maxLength="128" required /></label>
        {!register && <label>Authenticator code <span className="muted">(if enabled)</span>
          <input name="otp_code" inputMode="numeric" autoComplete="one-time-code" pattern="[0-9]{6}" />
        </label>}
        <ErrorMessage message={error} />
        {message && <p role="status">{message}</p>}
        <button disabled={busy}>{busy ? 'Please wait…' : register ? 'Create account' : 'Sign in'}</button>
      </form>
      <button className="text-button" onClick={() => {setRegister(!register); setError(''); setMessage('');}}>
        {register ? 'Back to sign in' : 'Create an account'}
      </button>
    </section>
  </main>;
}

function DataForm({ title, children, onSubmit, button = 'Save' }) {
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  return <form className="panel stack form-panel" onSubmit={async (event) => {
    event.preventDefault();
    const form = event.currentTarget;
    setBusy(true);
    setError('');
    try { await onSubmit(Object.fromEntries(new FormData(form))); form.reset(); }
    catch (failure) { setError(failure.message); }
    finally { setBusy(false); }
  }}>
    <h2>{title}</h2>
    {children}
    <ErrorMessage message={error} />
    <button disabled={busy}>{busy ? 'Please wait…' : button}</button>
  </form>;
}

function Inventory({ call }) {
  const [assets, setAssets] = useState([]);
  const [summary, setSummary] = useState({});
  const [categories, setCategories] = useState([]);
  const [selected, setSelected] = useState(null);
  const [assignees, setAssignees] = useState([]);
  const [error, setError] = useState('');
  const [query, setQuery] = useState('');
  const [input, setInput] = useState('');
  const [offset, setOffset] = useState(0);
  const [version, setVersion] = useState(0);
  const [loading, setLoading] = useState(true);
  const [editor, setEditor] = useState(null);

  useEffect(() => {
    const controller = new AbortController();
    const search = new URLSearchParams({ limit: pageSize + 1, offset, search: query });
    setLoading(true);
    setError('');
    Promise.all(['/inventory/summary', '/categories', `/assets?${search}`].map((path) =>
      call(path, { signal: controller.signal }))).then(([totals, groups, rows]) => {
      setSummary(totals); setCategories(groups); setAssets(rows);
    }).catch((failure) => {
      if (!controller.signal.aborted) setError(failure.message);
    }).finally(() => {
      if (!controller.signal.aborted) setLoading(false);
    });
    return () => controller.abort();
  }, [call, query, offset, version]);

  function reload() { setVersion((value) => value + 1); }
  function closeEditor() { setEditor(null); setSelected(null); setAssignees([]); }
  async function action(path, data, method = 'POST') {
    await call(path, { method, data });
    closeEditor();
    reload();
  }
  async function assetAction(path) {
    setError('');
    try { await action(path); }
    catch (failure) { setError(failure.message); }
  }

  return <>
    <div className="heading"><div><h1>Inventory</h1><p>Track, assign, and maintain your IT assets.</p></div>
      <button onClick={() => { closeEditor(); setEditor('asset'); }}>Add asset</button>
    </div>
    <div className="metrics" aria-label="Inventory totals">
      {Object.entries(labels).map(([key, text]) => <div key={key} className={`metric ${key}`}><span>{text}</span>
        <strong>{summary[key] ?? '—'}</strong></div>)}
    </div>
    <ErrorMessage message={error} />
    {editor && <div className="editor">
      <button className="secondary" onClick={closeEditor}>Close form</button>
      {(editor === 'asset' || editor === 'edit') && <DataForm title={selected ? 'Edit asset' : 'Add asset'} key={selected?.id ?? 'new'} onSubmit={(data) => {
        const payload = { ...data, location: data.location || null };
        if (!selected) return action('/assets', payload);
        return action(`/assets/${selected.id}`, payload, 'PATCH');
      }}>
        {!selected && <label>Asset tag<input name="asset_tag" required maxLength="50" /></label>}
        <label>Name<input name="name" defaultValue={selected?.name} required maxLength="150" /></label>
        <label>Category<select name="category_id" defaultValue={selected?.category_id ?? ''} required>
          <option value="" disabled>Select category</option>
          {categories.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}
        </select></label>
        <label>Location<input name="location" defaultValue={selected?.location ?? ''} maxLength="150" /></label>
      </DataForm>}
      {editor === 'category' && <DataForm title="Add category" onSubmit={(data) => action('/categories', data)}>
        <label>Name<input name="name" required maxLength="100" /></label>
      </DataForm>}
      {editor === 'assign' && <>
        <DataForm title={`Find an assignee for ${selected.asset_tag}`} button="Find people" onSubmit={async ({ email }) => {
          const people = await call(`/inventory/assignees?search=${encodeURIComponent(email)}`);
          setAssignees(people);
          if (!people.length) throw new Error('No active account matches that email.');
        }}><label>Email search<input name="email" required minLength="2" /></label></DataForm>
        {assignees.length > 0 && <div className="panel assignees">{assignees.map((person) =>
          <button key={person.id} className="secondary" onClick={async () => {
            try { await action(`/assets/${selected.id}/assignments`, { assignee_id: person.id }); }
            catch (failure) { setError(failure.message); }
          }}>Assign to {person.full_name} ({person.email})</button>)}</div>}
      </>}
      {editor === 'maintenance' && <DataForm title={`Start maintenance for ${selected.asset_tag}`}
        onSubmit={(data) => action(`/assets/${selected.id}/maintenance`, data)}>
        <label>Description<textarea name="description" required maxLength="2000" /></label>
      </DataForm>}
      {editor === 'archive' && <DataForm title={`Archive ${selected.asset_tag}?`} button="Archive asset"
        onSubmit={() => action(`/assets/${selected.id}`, undefined, 'DELETE')} />}
    </div>}
    <section className="panel">
      <div className="table-head"><h2>Assets</h2>
        <form className="search" onSubmit={(event) => { event.preventDefault(); setOffset(0); setQuery(input.trim()); }}>
          <input aria-label="Search assets" placeholder="Search by tag, name, or serial" value={input}
            onChange={(event) => setInput(event.target.value)} maxLength="150" />
          <button className="secondary">Search</button>
        </form>
        <button className="secondary" onClick={() => { closeEditor(); setEditor('category'); }}>Add category</button>
      </div>
      <div className="table-scroll"><table><thead><tr>
        <th>Asset</th><th>Category</th><th>Location</th><th>Status</th><th>Actions</th>
      </tr></thead><tbody>
        {loading && <tr><td colSpan="5" role="status">Loading assets…</td></tr>}
        {!loading && !assets.length && <tr><td colSpan="5">No assets found.</td></tr>}
        {!loading && assets.slice(0, pageSize).map((asset) => <tr key={asset.id}>
          <td><strong>{asset.name}</strong><span className="asset-tag">{asset.asset_tag}</span></td>
          <td>{categories.find((item) => item.id === asset.category_id)?.name ?? '—'}</td>
          <td>{asset.location || '—'}</td>
          <td><span className={`badge ${asset.status}`}>{labels[asset.status] ?? asset.status}</span></td>
          <td><select aria-label={`Actions for ${asset.asset_tag}`} value="" onChange={(event) => {
            const choice = event.target.value;
            setError('');
            if (choice === 'return') return assetAction(`/assets/${asset.id}/return`);
            if (choice === 'finish') return assetAction(`/assets/${asset.id}/maintenance/complete`);
            setAssignees([]); setSelected(asset); setEditor(choice);
          }}>
            <option value="" disabled>Choose action</option><option value="edit">Edit</option>
            {asset.status === 'available' && <><option value="assign">Assign</option>
              <option value="maintenance">Start maintenance</option><option value="archive">Archive</option></>}
            {asset.status === 'assigned' && <option value="return">Return to inventory</option>}
            {asset.status === 'maintenance' && <option value="finish">Complete maintenance</option>}
          </select></td>
        </tr>)}
      </tbody></table></div>
      <div className="pagination">
        <button className="secondary" disabled={!offset || loading} onClick={() => setOffset(offset - pageSize)}>Previous</button>
        <span>Page {offset / pageSize + 1}</span>
        <button className="secondary" disabled={loading || assets.length <= pageSize} onClick={() => setOffset(offset + pageSize)}>Next</button>
      </div>
    </section>
  </>;
}

function Reconciliation({ call }) {
  const [result, setResult] = useState(null);
  return <><div className="heading"><h1>Reconciliation</h1></div>
    <DataForm title="Compare scanned inventory" button="Reconcile" onSubmit={async ({ location, tags }) => {
      setResult(await call('/inventory/reconciliations', {
        method: 'POST', data: { location, observed_tags: tags.split(/[\n,]/).map((tag) => tag.trim()).filter(Boolean) },
      }));
    }}>
      <label>Location<input name="location" required maxLength="150" /></label>
      <label>Scanned asset tags<textarea name="tags" placeholder="Enter one asset tag per line" rows="6" /></label>
    </DataForm>
    {result && <div className="metrics reconcile-results" aria-live="polite">
      {['matched', 'missing', 'unexpected'].map((key) => <section className="metric" key={key}>
        <h2>{key[0].toUpperCase() + key.slice(1)} ({result[key].length})</h2><p>{result[key].join(', ') || 'None'}</p>
      </section>)}
    </div>}
  </>;
}

function Records({ call, page }) {
  const configs = {
    Assignments: ['/assignments/me', ['Asset', 'Assigned', 'Status'], (row) =>
      [row.asset_id, new Date(row.assigned_at).toLocaleString(), row.returned_at ? 'Returned' : 'Active']],
    Notifications: ['/notifications', ['Event', 'Asset', 'Delivered'], (row) =>
      [events[row.kind] ?? row.kind, row.asset_id, new Date(row.delivered_at).toLocaleString()]],
    Audit: ['/audit-events', ['Event', 'Resource', 'Actor', 'Time'], (row) =>
      [events[row.action] ?? row.action, row.resource_id, row.actor_id, new Date(row.created_at).toLocaleString()]],
  };
  const [path, columns, cells] = configs[page];
  const [records, setRecords] = useState([]);
  const [offset, setOffset] = useState(0);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(true);
  useEffect(() => {
    const controller = new AbortController();
    setLoading(true);
    setError('');
    call(`${path}?offset=${offset}`, { signal: controller.signal }).then(setRecords)
      .catch((failure) => { if (!controller.signal.aborted) setError(failure.message); })
      .finally(() => { if (!controller.signal.aborted) setLoading(false); });
    return () => controller.abort();
  }, [call, path, offset]);
  return <><div className="heading"><h1>{page}</h1></div><ErrorMessage message={error} />
    <section className="panel"><div className="table-scroll"><table>
      <thead><tr>{columns.map((column) => <th key={column}>{column}</th>)}</tr></thead>
      <tbody>{loading
        ? <tr><td colSpan={columns.length} role="status">Loading…</td></tr>
        : records.length ? records.map((row) => <tr key={row.id}>{cells(row).map((cell, index) => <td key={index}>{cell}</td>)}</tr>)
          : <tr><td colSpan={columns.length}>No records found.</td></tr>}</tbody>
    </table></div><div className="pagination">
      <button className="secondary" disabled={!offset || loading} onClick={() => setOffset(offset - 100)}>Previous</button>
      <span>Page {offset / 100 + 1}</span>
      <button className="secondary" disabled={loading || records.length < 100} onClick={() => setOffset(offset + 100)}>Next</button>
    </div></section>
  </>;
}

function Security({ call, signOut, account }) {
  const [setup, setSetup] = useState(null);
  return <><div className="heading"><h1>Account security</h1></div>
    <section className="panel identity"><strong>{account.full_name}</strong><p>{account.email} · {account.role}</p></section>
    {!setup && <DataForm title="Enroll an authenticator" button="Start enrollment" onSubmit={async (data) =>
      setSetup(await call('/auth/mfa/setup', { method: 'POST', data }))}>
      <label>Confirm password<input name="password" type="password" autoComplete="current-password" required /></label>
    </DataForm>}
    {setup && <DataForm title="Verify authenticator" button="Enable MFA" onSubmit={async (data) => {
      await call('/auth/mfa/confirm', { method: 'POST', data }); signOut();
    }}>
      <p>Import this setup URI into your authenticator, then enter its current code.</p>
      <label>Setup URI<input readOnly value={setup.provisioning_uri} onFocus={(event) => event.target.select()} /></label>
      <label>Authenticator code<input name="otp_code" inputMode="numeric" pattern="[0-9]{6}" required /></label>
    </DataForm>}
  </>;
}

function Workspace({ token, account, signOut }) {
  const canManage = account.role !== 'employee';
  const pages = [...(canManage ? ['Inventory', 'Reconciliation'] : []), 'Assignments', 'Notifications',
    ...(account.role === 'admin' ? ['Audit'] : []), 'Account'];
  const [page, setPage] = useState(pages[0]);
  const call = React.useCallback(async (path, options) => {
    try { return await request(path, { ...options, token }); }
    catch (failure) {
      if (failure.status === 401 && !path.startsWith('/auth/mfa')) signOut();
      throw failure;
    }
  }, [token, signOut]);

  return <div className="shell">
    <aside><Brand /><nav aria-label="Workspace">{pages.map((name) =>
      <button key={name} aria-current={page === name ? 'page' : undefined} onClick={() => setPage(name)}>{name}</button>
    )}</nav><div className="account"><strong>{account.full_name}</strong><span>{account.role}</span>
      <button className="sign-out" onClick={signOut}>Sign out</button></div></aside>
    <main className="workspace">
      {page === 'Inventory' && <Inventory call={call} />}
      {page === 'Reconciliation' && <Reconciliation call={call} />}
      {page === 'Account' && <Security call={call} account={account} signOut={signOut} />}
      {['Assignments', 'Notifications', 'Audit'].includes(page) && <Records key={page} call={call} page={page} />}
    </main>
  </div>;
}

function App() {
  const [session, setSession] = useState(null);
  const signOut = React.useCallback(() => setSession(null), []);
  return session ? <Workspace {...session} signOut={signOut} />
    : <SignIn onSignIn={(token, account) => setSession({ token, account })} />;
}

createRoot(document.getElementById('root')).render(<App />);
