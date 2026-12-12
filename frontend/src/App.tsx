import { lazy, Suspense, useCallback, useEffect, useMemo, useRef, useState } from "react";
import type { FormEvent } from "react";
import { fetchAirportFlights, fetchFlights, fetchOverview, fetchPipelineStatus, fetchStates, fetchTrack, inspectOperation, inspectUrl, operations } from "./api";
import type { AircraftState, FlightRecord, Overview, PipelineStatus, StatesResponse, TrackResponse } from "./types";
import Insights from "./Insights";
import { hasPosition } from "./types";

const AirspaceMap = lazy(() => import("./AirspaceMap"));
const pages = {
  explorer: "Airspace",
  analytics: "Traffic",
  history: "Aircraft history",
  airports: "Airports",
  monitoring: "Pipeline",
  inspector: "API inspector",
  about: "About",
};
type Page = keyof typeof pages;
const number = new Intl.NumberFormat("en", { maximumFractionDigits: 0 });
const utc = new Intl.DateTimeFormat("en-GB", { dateStyle: "medium", timeStyle: "short", timeZone: "UTC" });
const monthFormat = new Intl.DateTimeFormat("en", { month: "long", year: "numeric", timeZone: "UTC" });
const sourceNames: Record<string, string> = {
  "zenodo-historical": "Historical archive",
  synthetic: "Synthetic demo",
  opensky: "OpenSky live",
};

function showTime(value?: number | null) {
  return value == null ? "—" : utc.format(value * 1000);
}

function showNumber(value?: number | null, unit = "") {
  return value == null ? "—" : `${number.format(value)}${unit}`;
}

function errorMessage(error: unknown) {
  return error instanceof Error ? error.message : "The request failed";
}

function status(record: AircraftState) {
  return record.on_ground === true ? "On ground" : record.on_ground === false ? "Airborne" : "Unknown";
}

function App() {
  const [page, setPage] = useState<Page>("explorer");
  const [states, setStates] = useState<StatesResponse | null>(null);
  const [overview, setOverview] = useState<Overview | null>(null);
  const [selected, setSelected] = useState<AircraftState | null>(null);
  const [request, setRequest] = useState({ callsign: "", ground: "" });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [airport, setAirport] = useState("LFPG");
  const [historyId, setHistoryId] = useState("");
  const exampleId = selected?.icao24 || historyId || states?.states[0]?.icao24 || "";
  const heading = page === "explorer" ? "Airspace explorer" : pages[page];

  function navigate(next: Page) {
    setPage(next);
    window.scrollTo(0, 0);
  }

  useEffect(() => {
    const controller = new AbortController();
    const timeout = window.setTimeout(() => controller.abort(new DOMException("The API request timed out", "TimeoutError")), 45_000);
    setLoading(true);
    setError(null);
    const filters: Record<string, string> = {};
    if (request.callsign) filters.callsign = request.callsign;
    if (request.ground) filters.on_ground = request.ground;
    void Promise.allSettled([
      fetchStates(filters, controller.signal),
      fetchOverview(controller.signal),
    ]).then(([nextStates, nextOverview]) => {
      if (controller.signal.aborted && controller.signal.reason?.name !== "TimeoutError") return;
      if (nextStates.status === "fulfilled") {
        setStates(nextStates.value);
        setSelected(null);
      }
      if (nextOverview.status === "fulfilled") setOverview(nextOverview.value);
      if (nextStates.status === "rejected") setError(errorMessage(nextStates.reason));
      else if (nextOverview.status === "rejected") {
        setOverview(null);
        setError(`Traffic summary unavailable. ${errorMessage(nextOverview.reason)}`);
      }
      setLoading(false);
    }).finally(() => window.clearTimeout(timeout));
    return () => { controller.abort(); window.clearTimeout(timeout); };
  }, [request]);

  const historical = states?.source === "zenodo-historical";
  const month = overview?.archive_month;
  const monthLabel = month ? monthFormat.format(new Date(`${month.slice(0, 4)}-${month.slice(4, 6)}-01T00:00:00Z`)) : null;
  return <>
    <a className="skip" href="#main">Skip to content</a>
    <header className="masthead">
      <div className="masthead-inner">
        <button className="wordmark" onClick={() => navigate("explorer")} aria-label="FlightPulse home">
          <span className="fix-mark" aria-hidden="true" />FlightPulse
        </button>
        <nav aria-label="Main navigation">
          {Object.entries(pages).map(([key, label]) => <button key={key}
            aria-current={page === key ? "page" : undefined} onClick={() => navigate(key as Page)}>{label}</button>)}
        </nav>
      </div>
    </header>
    <main id="main" className="workspace">
      <header className="page-heading">
        <div>
          <div className="source-line">
            <span className="fix-mark" aria-hidden="true" />
            {states ? sourceNames[states.source] ?? states.source : loading ? "Connecting to API" : "Source unavailable"}
            {historical && monthLabel && <span>· {monthLabel}</span>}
            {states?.source === "opensky" && states.observation_time != null && <span> · {showTime(states.observation_time)} UTC</span>}
          </div>
          <h1>{heading}</h1>
          {page === "explorer" && <p>{historical ? "First airborne reports from the OpenSky archive." : "Explore reported aircraft positions and inspect individual observations."}</p>}
        </div>
        {(page === "explorer" || page === "analytics") && <button className="button" disabled={loading} onClick={() => setRequest({ ...request })}>{loading ? "Loading…" : "Refresh data"}</button>}
      </header>
      {error && (page === "explorer" || page === "analytics") && <p className="notice" role="alert">{error}{states && !error.startsWith("Traffic summary") ? " Showing the last loaded observations." : ""}</p>}
      {page === "explorer" && <Dashboard initialFilters={request}
        states={states} loading={loading} selected={selected} onSelect={setSelected} overview={overview}
        apply={(callsign, ground) => setRequest({ callsign, ground })}
        openHistory={(id) => { setHistoryId(id); navigate("history"); }}
      />}
      {page === "analytics" && (overview?.gold
        ? <Insights report={overview.gold} openAirport={(code) => { setAirport(code); navigate("airports"); }} />
        : <Analytics overview={overview} historical={historical} />)}
      {page === "history" && <History initialId={exampleId} historical={historical} />}
      {page === "airports" && <Airports initialCode={airport} historical={historical} />}
      {page === "monitoring" && <Monitoring />}
      {page === "inspector" && <Inspector exampleId={exampleId} />}
      {page === "about" && <About />}
      <footer className="site-footer">
        <span>FlightPulse</span>
        {historical && <a href="https://doi.org/10.5281/zenodo.5378074">OpenSky archive · Olive, Strohmeier and Lübbe · CC BY 4.0 ↗</a>}
      </footer>
    </main>
  </>;
}

function Summary({ overview, historical }: { overview: Overview; historical: boolean }) {
  const metrics = historical
    ? [["Archived flights", overview.archive_flights], ["Aircraft in archive", overview.archive_aircraft]] as const
    : [["Observations", overview.observations], ["Unique aircraft", overview.unique_aircraft], ["Airborne", overview.airborne], ["On ground", overview.ground]] as const;
  return <dl className="summary">
    {metrics.map(([label, count]) => <div key={label}><dt>{label}</dt><dd>{showNumber(count)}</dd></div>)}
  </dl>;
}

const pageSize = 10;

function Dashboard({ states, overview, loading, selected, onSelect, apply, openHistory, initialFilters }: {
  initialFilters: { callsign: string; ground: string };
  states: StatesResponse | null;
  overview: Overview | null;
  loading: boolean;
  selected: AircraftState | null;
  onSelect: (state: AircraftState) => void;
  apply: (callsign: string, ground: string) => void;
  openHistory: (id: string) => void;
}) {
  const [callsign, setCallsign] = useState(initialFilters.callsign);
  const [ground, setGround] = useState(initialFilters.ground);
  const [offset, setOffset] = useState(0);
  const detailHeading = useRef<HTMLHeadingElement>(null);
  const historical = states?.source === "zenodo-historical";
  const plotted = useMemo(() => (states?.states ?? []).filter(hasPosition), [states]);
  const count = states?.states.length ?? 0;
  const start = Math.min(offset, Math.max(0, Math.ceil(count / pageSize) - 1) * pageSize);

  const selectObservation = useCallback((record: AircraftState) => {
    onSelect(record);
    detailHeading.current?.focus({ preventScroll: true });
    detailHeading.current?.scrollIntoView({ block: "nearest" });
  }, [onSelect]);

  function submit(event: FormEvent) {
    event.preventDefault();
    setOffset(0);
    apply(callsign.trim(), historical ? "" : ground);
  }

  return <>
    <div className="map-toolbar">
      <form className="filter-form" onSubmit={submit}>
        <label>Callsign<input placeholder="e.g. AFR" value={callsign} maxLength={8} onChange={(event) => setCallsign(event.target.value)} /></label>
        {!historical && <label>Flight status<select value={ground} onChange={(event) => setGround(event.target.value)}>
          <option value="">All statuses</option><option value="false">Airborne</option><option value="true">On ground</option>
        </select></label>}
        <button className="button primary" disabled={loading}>Apply filters</button>
        {(initialFilters.callsign || initialFilters.ground) && <button className="button" type="button" disabled={loading}
          onClick={() => { setCallsign(""); setGround(""); setOffset(0); apply("", ""); }}>Clear filters</button>}
      </form>
      {overview && <Summary overview={overview} historical={historical} />}
    </div>
    <section aria-label="Airspace map" className="map-section">
      <Suspense fallback={<div className="map loading-map">Loading map…</div>}>
        <AirspaceMap records={plotted} selected={selected} onSelect={selectObservation} />
      </Suspense>
      <div className="map-caption">
        <span role="status">{loading ? "Loading observations…" : states ? `${showNumber(plotted.length)} plotted · ${showNumber(count)} returned` : "No data loaded"}</span>
        <span className="legend"><i /> {historical ? "First airborne report" : "Airborne"}{!historical && <> <i className="ground" /> On ground <i className="unknown" /> Unknown</>}</span>
      </div>
    </section>
    <div className="observation-grid">
      <section aria-labelledby="observations">
        <div className="section-title"><h2 id="observations">Observation log</h2>{historical && <span>Archive sample · up to 5,000 records</span>}</div>
        {count > 0 ? <>
          <div className="table-scroll">
            <table>
              <thead><tr><th scope="col">Callsign / ID</th><th scope="col">Observed (UTC)</th><th scope="col" className="numeric">Altitude</th></tr></thead>
              <tbody>{states?.states.slice(start, start + pageSize).map((record, index) => {
                const active = selected === record;
                return <tr className={active ? "selected" : undefined} key={start + index}>
                  <td><button className="record-button" aria-pressed={active} onClick={() => selectObservation(record)}>{record.callsign || record.icao24}</button></td>
                  <td>{showTime(record.observation_time)}</td><td className="numeric">{showNumber(record.baro_altitude, " m")}</td>
                </tr>;
              })}</tbody>
            </table>
          </div>
          {count > pageSize && <div className="pagination">
            <span>{showNumber(start + 1)}–{showNumber(Math.min(start + pageSize, count))} of {showNumber(count)}</span>
            <button className="button" disabled={!start} onClick={() => setOffset(start - pageSize)}>Previous</button>
            <button className="button" disabled={start + pageSize >= count} onClick={() => setOffset(start + pageSize)}>Next</button>
          </div>}
        </> : <p>{loading ? "Loading observation log…" : states ? "No observations match the filters." : "The log will appear once the data loads."}</p>}
      </section>
      <section className="record-detail" aria-labelledby="record-heading">
        <div className="section-title"><h2 id="record-heading" ref={detailHeading} tabIndex={-1}>Selected observation</h2></div>
        {selected ? <>
          <p className="record-name">{selected.callsign || "Callsign unavailable"}</p>
          <dl className="facts">
            <div><dt>Aircraft ID</dt><dd>{selected.icao24}</dd></div>
            <div><dt>Observed (UTC)</dt><dd>{showTime(selected.observation_time)}</dd></div>
            <div><dt>Coordinates</dt><dd>{selected.latitude != null && selected.longitude != null ? `${selected.latitude.toFixed(3)}, ${selected.longitude.toFixed(3)}` : "—"}</dd></div>
            <div><dt>Altitude</dt><dd>{showNumber(selected.baro_altitude, " m")}</dd></div>
            <div><dt>Ground speed</dt><dd>{showNumber(selected.velocity == null ? null : selected.velocity * 3.6, " km/h")}</dd></div>
            <div><dt>Status</dt><dd>{status(selected)}</dd></div>
          </dl>
          <button className="button" onClick={() => openHistory(selected.icao24)}>Open aircraft history →</button>
        </> : <p>Select a point on the map or a row in the log to see its recorded position and timestamp.</p>}
      </section>
    </div>
  </>;
}

function Analytics({ overview, historical }: { overview: Overview | null; historical: boolean }) {
  if (!overview) return <p>Traffic summary is unavailable until observations load.</p>;
  const counts = [["Airborne", overview.airborne], ["On ground", overview.ground], ["Status unknown", overview.unknown ?? 0]] as const;
  return <div className="tool-page">
    <Summary overview={overview} historical={historical} />
    {historical && <p className="notice">Silver totals only. Rebuild Gold with the historical ETL and restart the API to unlock network insights.</p>}
    <h2>{historical ? "Daily archive traffic" : "Observation status"}</h2>
    {historical ? <ArchiveTraffic days={overview.daily_traffic ?? []} />
      : counts.map(([label, count]) => <div className="bar-row" key={label}>
        <span>{label}</span><meter aria-label={label} max={Math.max(1, overview.observations)} value={count} /><strong>{showNumber(count)}</strong>
      </div>)}
  </div>;
}

function ArchiveTraffic({ days }: { days: NonNullable<Overview["daily_traffic"]> }) {
  if (!days.length) return <p>Daily totals are unavailable for this archive.</p>;
  const maximum = Math.max(...days.map(({ flights }) => flights), 1);
  return <>
    <p>Flights grouped by the UTC date of their last recorded airborne report.</p>
    <div className="daily-traffic" aria-hidden="true">
      {days.map(({ date, flights }) => <div key={date} title={`${date} · ${showNumber(flights)} flights`}>
        <span style={{ height: `${flights / maximum * 100}%` }} />
      </div>)}
    </div>
    <div className="daily-axis" aria-hidden="true"><span>{days[0].date}</span><span>{days[days.length - 1].date}</span></div>
    <details>
      <summary>View daily flight counts</summary>
      <table>
        <thead><tr><th scope="col">Date (UTC)</th><th scope="col" className="numeric">Flights</th></tr></thead>
        <tbody>{days.map(({ date, flights }) => <tr key={date}><td>{date}</td><td className="numeric">{showNumber(flights)}</td></tr>)}</tbody>
      </table>
    </details>
  </>;
}

function FlightTable({ flights }: { flights: FlightRecord[] }) {
  if (!flights.length) return <p>No flight records match this search.</p>;
  return <div className="table-scroll"><table>
    <thead><tr><th scope="col">Callsign</th><th scope="col">Departure</th><th scope="col">Arrival</th><th scope="col">First seen (UTC)</th><th scope="col">Last seen (UTC)</th></tr></thead>
    <tbody>{flights.map((flight, index) => <tr key={index}><td>{flight.callsign || "—"}</td><td>{flight.est_departure_airport || "—"}</td>
      <td>{flight.est_arrival_airport || "—"}</td><td>{showTime(flight.first_seen)}</td><td>{showTime(flight.last_seen)}</td></tr>)}</tbody>
  </table></div>;
}

function useRequest<T>() {
  const [result, setResult] = useState<T | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [pending, setPending] = useState(false);
  async function run(load: () => Promise<T>) {
    setPending(true);
    setError(null);
    setResult(null);
    try { setResult(await load()); }
    catch (failure) { setError(errorMessage(failure)); }
    finally { setPending(false); }
  }
  function clear() { setError(null); setResult(null); }
  return { result, error, pending, run, clear };
}

function History({ initialId, historical }: { initialId: string; historical: boolean }) {
  const [id, setId] = useState(initialId);
  const { result, error, pending, run } = useRequest<{ flights: FlightRecord[]; track: TrackResponse }>();
  return <div className="tool-page">
    <form className="filter-form" onSubmit={(event) => {
      event.preventDefault();
      void run(async () => {
        const [flights, track] = await Promise.all([fetchFlights(id.trim()), fetchTrack(id.trim())]);
        return { flights, track };
      });
    }}>
      <label>{historical ? "Historical aircraft UUID" : "Aircraft identifier"}<input required maxLength={36} value={id} onChange={(event) => setId(event.target.value)} /></label>
      <button className="button primary" disabled={pending}>{pending ? "Loading…" : "Load history"}</button>
    </form>
    {error && <p className="notice" role="alert">{error}</p>}
    {result && <>
      <h2>{showNumber(result.flights.length)} flight records</h2>
      <FlightTable flights={result.flights} />
      <h2>{historical ? "Recorded track endpoints" : "Track points"}</h2>
      <p>{showNumber(result.track.path.length)} positions returned{historical ? " from first and last reports" : ""}.</p>
      {result.track.path.length > 0 && <details><summary>View position data</summary><pre>{JSON.stringify(result.track.path, null, 2)}</pre></details>}
    </>}
  </div>;
}

function Airports({ initialCode, historical }: { initialCode: string; historical: boolean }) {
  const [icao, setIcao] = useState(initialCode);
  const [direction, setDirection] = useState<"arrivals" | "departures">("arrivals");
  const { result, error, pending, run } = useRequest<FlightRecord[]>();
  return <div className="tool-page">
    <form className="filter-form" onSubmit={(event) => { event.preventDefault(); void run(() => fetchAirportFlights(icao, direction)); }}>
      <label>Airport code<input required pattern={historical ? "[A-Z0-9]{4}" : "[A-Z]{4}"} title={historical ? "Four-character archive airport code" : "Four-letter ICAO airport code"} maxLength={4} value={icao} onChange={(event) => setIcao(event.target.value.toUpperCase())} /></label>
      <label>Direction<select value={direction} onChange={(event) => setDirection(event.target.value as typeof direction)}>
        <option value="arrivals">Arrivals</option><option value="departures">Departures</option>
      </select></label>
      <button className="button primary" disabled={pending}>{pending ? "Searching…" : "Search airport"}</button>
    </form>
    {error && <p className="notice" role="alert">{error}</p>}
    {result && <><h2>{showNumber(result.length)} flight records</h2>
      {historical && result.length === 2000 && <p>Showing the first 2,000 records. See Traffic for full airport totals.</p>}<FlightTable flights={result} /></>}
  </div>;
}

function Monitoring() {
  const [status, setStatus] = useState<PipelineStatus | null>(null);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => {
    const controller = new AbortController();
    const timeout = window.setTimeout(() => controller.abort(new DOMException("The API request timed out", "TimeoutError")), 45_000);
    void fetchPipelineStatus(controller.signal).then(setStatus).catch((failure) => {
      if (!controller.signal.aborted || controller.signal.reason?.name === "TimeoutError") setError(errorMessage(failure));
    }).finally(() => window.clearTimeout(timeout));
    return () => { controller.abort(); window.clearTimeout(timeout); };
  }, []);
  return <div className="tool-page">
    {error ? <p className="notice" role="alert">{error}</p> : status
      ? <><h2>Data source</h2><p>{status.message}</p>
          {status.mode === "historical" && <p>{status.gold_ready
            ? "Gold · Verified monthly snapshot with daily traffic, airport activity and route rankings."
            : "Gold is missing or out of date. Run the historical ETL and restart the API."}</p>}<p>Configured mode: <code>{status.mode}</code></p></>
      : <p role="status">Loading pipeline status…</p>}
  </div>;
}

function Inspector({ exampleId }: { exampleId: string }) {
  const [operation, setOperation] = useState<keyof typeof operations>("states");
  const [parameters, setParameters] = useState("{}");
  const { result, error, pending, run, clear } = useRequest<{ url: string; data: unknown }>();
  const endpoint = operations[operation];
  return <div className="tool-page">
    <form className="inspector-form" onSubmit={(event) => {
      event.preventDefault();
      void run(async () => {
        const input: unknown = JSON.parse(parameters);
        const url = inspectUrl(operation, input);
        return { url, data: await inspectOperation(operation, input) };
      });
    }}>
      <label>Operation<select disabled={pending} value={operation} onChange={(event) => {
        const next = event.target.value as typeof operation;
        clear();
        setOperation(next);
        setParameters(next === "arrivals" || next === "departures" ? '{"icao":"LFPG"}'
          : next === "track" && exampleId ? JSON.stringify({ icao24: exampleId }) : "{}");
      }}>
        {Object.entries(operations).map(([key, item]) => <option value={key} key={key}>GET {item.path}</option>)}
      </select></label>
      <label>Query parameters (JSON)<textarea aria-describedby="parameters" rows={4} value={parameters} onChange={(event) => setParameters(event.target.value)} /></label>
      <p id="parameters">{endpoint.parameters}</p>
      <button className="button primary" disabled={pending}>{pending ? "Sending…" : "Send request"}</button>
    </form>
    {error && <p className="notice" role="alert">{error}</p>}
    {result && <><h2>Response</h2><code className="request-url">GET {result.url}</code><pre>{JSON.stringify(result.data, null, 2)}</pre></>}
  </div>;
}

function About() {
  return <div className="tool-page prose">
    <h2>Data and attribution</h2>
    <p>FlightPulse serves historical flight records from a monthly Silver export. Traffic uses the corresponding Gold snapshot for network KPIs and forecast comparisons when available. The archive marks the first and last airborne reports per flight. Airport fields are estimates derived from observed trajectories.</p>
    <p>Synthetic demo data is supplied by FlightPulse. The OpenSky live mode requires separate authorization and server-side credentials.</p>
    <p>Historical data by Xavier Olive, Martin Strohmeier and Jannis Lübbe from <a href="https://doi.org/10.5281/zenodo.5378074">The OpenSky Network 2020 archive</a>, licensed under <a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a>. FlightPulse normalizes the source records and plots their first reported positions.</p>
    <p>Original interface refinement by Unslop / @heydamir, CC BY 4.0.</p>
  </div>;
}

export default App;
