import { useMemo, useState } from 'react';
import {
  ArrowUpRight,
  Calendar,
  Clock,
  Filter,
  MapPin,
  Plus,
  Search,
  Terminal,
  Trophy,
  Users,
} from 'lucide-react';
import rawHackathons from '../../data/hackathons.json';
import type { Hackathon, ModeType, PlatformType } from './types';

const SUBMIT_ISSUE_URL =
  'https://github.com/justcooking/trackathon/issues/new?template=submit_hackathon.yml';

const SOUTH_INDIA_STATES = new Set([
  'kerala',
  'tamil nadu',
  'karnataka',
  'telangana',
  'andhra pradesh',
  'puducherry',
]);

const PLATFORMS: { value: PlatformType | 'all'; label: string }[] = [
  { value: 'all', label: 'ALL PLATFORMS' },
  { value: 'devfolio', label: 'DEVFOLIO' },
  { value: 'unstop', label: 'UNSTOP' },
  { value: 'hack2skill', label: 'HACK2SKILL' },
  { value: 'luma', label: 'LUMA' },
  { value: 'campus', label: 'CAMPUS' },
  { value: 'other', label: 'OTHER' },
];

const MODES: { value: ModeType | 'all'; label: string }[] = [
  { value: 'all', label: 'ALL' },
  { value: 'online', label: 'ONLINE' },
  { value: 'offline', label: 'OFFLINE' },
  { value: 'hybrid', label: 'HYBRID' },
];

function daysUntil(isoDate: string): number {
  const now = new Date();
  const todayUtc = Date.UTC(now.getFullYear(), now.getMonth(), now.getDate());
  const [y, m, d] = isoDate.split('-').map(Number);
  const targetUtc = Date.UTC(y, m - 1, d);
  return Math.ceil((targetUtc - todayUtc) / 86_400_000);
}

function formatInr(amount: number | null): string {
  if (amount === null || amount === undefined) return 'TBA';
  if (amount === 0) return '₹0';
  return `₹${amount.toLocaleString('en-IN')}`;
}

function formatDateRange(start: string, end: string): string {
  const opts: Intl.DateTimeFormatOptions = { day: '2-digit', month: 'short' };
  const s = new Date(`${start}T00:00:00`).toLocaleDateString('en-IN', opts);
  if (start === end) return s;
  const e = new Date(`${end}T00:00:00`).toLocaleDateString('en-IN', opts);
  return `${s} – ${e}`;
}

export default function App() {
  const hackathons = useMemo(
    () =>
      (rawHackathons as Hackathon[]).filter(
        (h) => h.is_verified_buildathon && !h.archived
      ),
    []
  );

  const [query, setQuery] = useState('');
  const [mode, setMode] = useState<ModeType | 'all'>('all');
  const [platform, setPlatform] = useState<PlatformType | 'all'>('all');
  const [selectedState, setSelectedState] = useState<string>('all');
  const [southIndiaOnly, setSouthIndiaOnly] = useState(false);
  const [campusOnly, setCampusOnly] = useState(false);
  const [freeOnly, setFreeOnly] = useState(true);
  const [closingSoon, setClosingSoon] = useState(false);

  const availableStates = useMemo(() => {
    const set = new Set<string>();
    for (const h of hackathons) {
      if (h.state) set.add(h.state);
    }
    return Array.from(set).sort();
  }, [hackathons]);

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    return hackathons
      .filter((h) => {
        if (mode !== 'all' && h.mode !== mode) return false;
        if (platform !== 'all' && h.platform !== platform) return false;
        if (freeOnly && h.entry_fee_inr > 0) return false;
        if (campusOnly && !h.is_campus_circuit) return false;
        if (southIndiaOnly) {
          const st = (h.state || '').trim().toLowerCase();
          if (!SOUTH_INDIA_STATES.has(st)) return false;
        }
        if (selectedState !== 'all' && h.state !== selectedState) return false;
        if (closingSoon) {
          const left = daysUntil(h.registration_deadline);
          if (left < 0 || left > 7) return false;
        }
        if (q) {
          const haystack = [
            h.title,
            h.organizer,
            h.city || '',
            h.state || '',
            h.platform,
            ...h.tags,
          ]
            .join(' ')
            .toLowerCase();
          if (!haystack.includes(q)) return false;
        }
        return true;
      })
      .sort((a, b) => a.registration_deadline.localeCompare(b.registration_deadline));
  }, [
    hackathons,
    query,
    mode,
    platform,
    selectedState,
    southIndiaOnly,
    campusOnly,
    freeOnly,
    closingSoon,
  ]);

  const resetFilters = () => {
    setQuery('');
    setMode('all');
    setPlatform('all');
    setSelectedState('all');
    setSouthIndiaOnly(false);
    setCampusOnly(false);
    setFreeOnly(true);
    setClosingSoon(false);
  };

  return (
    <div className="min-h-screen bg-black text-white flex flex-col">
      <header className="border-b border-border bg-black sticky top-0 z-20">
        <div className="max-w-6xl mx-auto px-4 sm:px-6 h-16 flex items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <div className="w-8 h-8 border border-white flex items-center justify-center">
              <Terminal className="w-4 h-4 text-white" />
            </div>
            <div>
              <div className="flex items-center gap-2">
                <h1 className="font-mono text-sm sm:text-base font-semibold tracking-wider">
                  TRACKATHON
                </h1>
                <span className="font-mono text-[10px] px-1.5 py-0.5 border border-border text-muted">
                  IN // BUILDATHONS
                </span>
              </div>
              <p className="text-[11px] text-muted hidden sm:block">
                Verified engineering buildathons only. Zero quizzes, webinars, or paid traps.
              </p>
            </div>
          </div>

          <a
            href={SUBMIT_ISSUE_URL}
            target="_blank"
            rel="noopener noreferrer"
            className="inline-flex items-center gap-1.5 px-3 py-2 bg-white text-black font-mono text-xs font-semibold hover:bg-neutral-200 transition-colors shrink-0"
          >
            <Plus className="w-3.5 h-3.5" />
            <span>SUBMIT CAMPUS HACKATHON</span>
          </a>
        </div>
      </header>

      <main className="max-w-6xl w-full mx-auto px-4 sm:px-6 py-8 flex-1">
        <section className="border border-border bg-surface p-4 mb-6 space-y-4">
          <div className="flex flex-col md:flex-row gap-3">
            <div className="relative flex-1">
              <Search className="w-4 h-4 text-muted absolute left-3 top-1/2 -translate-y-1/2" />
              <input
                type="text"
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                placeholder="Search title, organizer, city, or tag (e.g. Kerala, AI, NIT, IEEE)..."
                className="w-full bg-black border border-border pl-9 pr-3 py-2 text-sm text-white placeholder:text-muted focus:outline-none focus:border-white font-mono"
              />
            </div>

            <div className="flex flex-wrap gap-2">
              <select
                aria-label="Filter by platform"
                value={platform}
                onChange={(e) => setPlatform(e.target.value as PlatformType | 'all')}
                className="bg-black border border-border px-3 py-2 text-xs font-mono text-white focus:outline-none focus:border-white"
              >
                {PLATFORMS.map((p) => (
                  <option key={p.value} value={p.value}>
                    {p.label}
                  </option>
                ))}
              </select>

              <select
                aria-label="Filter by state"
                value={selectedState}
                onChange={(e) => setSelectedState(e.target.value)}
                className="bg-black border border-border px-3 py-2 text-xs font-mono text-white focus:outline-none focus:border-white"
              >
                <option value="all">ALL STATES</option>
                {availableStates.map((st) => (
                  <option key={st} value={st}>
                    {st.toUpperCase()}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div className="flex flex-wrap items-center justify-between gap-3 pt-2 border-t border-border">
            <div className="flex flex-wrap items-center gap-1.5">
              <span className="font-mono text-[11px] text-muted mr-1 inline-flex items-center gap-1">
                <Filter className="w-3 h-3" /> MODE:
              </span>
              {MODES.map((m) => (
                <button
                  key={m.value}
                  type="button"
                  onClick={() => setMode(m.value)}
                  className={`px-2.5 py-1 font-mono text-[11px] border transition-colors ${
                    mode === m.value
                      ? 'bg-white text-black border-white font-semibold'
                      : 'bg-black text-muted border-border hover:text-white hover:border-neutral-600'
                  }`}
                >
                  {m.label}
                </button>
              ))}
            </div>

            <div className="flex flex-wrap items-center gap-2">
              <ToggleChip
                active={freeOnly}
                onClick={() => setFreeOnly((v) => !v)}
                label="FREE ONLY"
              />
              <ToggleChip
                active={closingSoon}
                onClick={() => setClosingSoon((v) => !v)}
                label="CLOSING < 7D"
              />
              <ToggleChip
                active={southIndiaOnly}
                onClick={() => setSouthIndiaOnly((v) => !v)}
                label="SOUTH INDIA"
              />
              <ToggleChip
                active={campusOnly}
                onClick={() => setCampusOnly((v) => !v)}
                label="CAMPUS CIRCUIT"
              />
            </div>
          </div>
        </section>

        <div className="flex items-center justify-between mb-4 font-mono text-xs text-muted">
          <span>
            SHOWING <strong className="text-white">{filtered.length}</strong> OF{' '}
            {hackathons.length} VERIFIED BUILDATHON{hackathons.length === 1 ? '' : 'S'}
          </span>
          {(query ||
            mode !== 'all' ||
            platform !== 'all' ||
            selectedState !== 'all' ||
            southIndiaOnly ||
            campusOnly ||
            !freeOnly ||
            closingSoon) && (
            <button
              type="button"
              onClick={resetFilters}
              className="text-white underline underline-offset-4 hover:text-neutral-300"
            >
              RESET FILTERS
            </button>
          )}
        </div>

        {filtered.length === 0 ? (
          <div className="border border-border bg-surface p-10 text-center space-y-4">
            <p className="font-mono text-sm text-white">
              {hackathons.length === 0
                ? 'NO VERIFIED BUILDATHONS SYNCED YET'
                : 'NO BUILDATHONS MATCH YOUR CURRENT FILTERS'}
            </p>
            <p className="text-xs text-muted max-w-md mx-auto leading-relaxed">
              {hackathons.length === 0
                ? 'data/hackathons.json is cleanly seeded as []. Run scripts/fetch_raw.py via the daily automation runbook or crowdsource a campus event below.'
                : 'Try relaxing the South India, Campus Circuit, or Closing Soon filters.'}
            </p>
            <div className="flex items-center justify-center gap-3 pt-2">
              {hackathons.length > 0 && (
                <button
                  type="button"
                  onClick={resetFilters}
                  className="px-4 py-2 border border-border font-mono text-xs hover:border-white"
                >
                  CLEAR FILTERS
                </button>
              )}
              <a
                href={SUBMIT_ISSUE_URL}
                target="_blank"
                rel="noopener noreferrer"
                className="px-4 py-2 bg-white text-black font-mono text-xs font-semibold hover:bg-neutral-200"
              >
                SUBMIT A CAMPUS HACKATHON
              </a>
            </div>
          </div>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {filtered.map((item) => (
              <HackathonCard key={item.id} item={item} />
            ))}
          </div>
        )}
      </main>

      <footer className="border-t border-border py-5 mt-12">
        <div className="max-w-6xl mx-auto px-4 sm:px-6 flex flex-col sm:flex-row items-center justify-between gap-2 font-mono text-[11px] text-muted">
          <span>GIT-BACKED STATE // ZERO PAID APIS // STRICT PYDANTIC QUALITY GATE</span>
          <a
            href="https://github.com/justcooking/trackathon"
            target="_blank"
            rel="noopener noreferrer"
            className="text-white hover:underline underline-offset-4"
          >
            GITHUB.COM/JUSTCOOKING/TRACKATHON
          </a>
        </div>
      </footer>
    </div>
  );
}

function ToggleChip({
  active,
  onClick,
  label,
}: {
  active: boolean;
  onClick: () => void;
  label: string;
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      className={`px-2.5 py-1 font-mono text-[11px] border transition-colors ${
        active
          ? 'bg-white text-black border-white font-semibold'
          : 'bg-black text-muted border-border hover:text-white hover:border-neutral-600'
      }`}
    >
      {active ? '● ' : '○ '}
      {label}
    </button>
  );
}

function HackathonCard({ item }: { item: Hackathon }) {
  const left = daysUntil(item.registration_deadline);
  const urgent = left >= 0 && left <= 7;
  const countdownText =
    left < 0 ? 'CLOSED' : left === 0 ? 'CLOSES TODAY' : `${left}D LEFT`;

  const locationLabel =
    item.mode === 'online'
      ? 'Online'
      : [item.city, item.state].filter(Boolean).join(', ') || item.mode.toUpperCase();

  const teamLabel =
    item.team_size.min === item.team_size.max
      ? `${item.team_size.min}`
      : `${item.team_size.min}–${item.team_size.max}`;

  return (
    <article className="border border-border bg-surface p-5 flex flex-col justify-between gap-4 hover:border-neutral-500 transition-colors">
      <div className="space-y-3">
        <div className="flex items-start justify-between gap-3">
          <div className="flex flex-wrap items-center gap-1.5 font-mono text-[10px]">
            <span className="px-1.5 py-0.5 border border-border text-neutral-300 uppercase">
              {item.platform}
            </span>
            <span className="px-1.5 py-0.5 border border-border text-neutral-300 uppercase">
              {item.mode}
            </span>
            {item.is_campus_circuit && (
              <span className="px-1.5 py-0.5 border border-white text-white uppercase">
                CAMPUS
              </span>
            )}
            <span className="px-1.5 py-0.5 border border-border text-neutral-300">
              {item.entry_fee_inr === 0 ? 'FREE' : `₹${item.entry_fee_inr}`}
            </span>
          </div>

          <span
            className={`font-mono text-[10px] px-2 py-0.5 border shrink-0 inline-flex items-center gap-1 ${
              urgent
                ? 'border-signal text-signal font-semibold'
                : 'border-border text-neutral-300'
            }`}
          >
            <Clock className="w-3 h-3" />
            {countdownText}
          </span>
        </div>

        <div>
          <h2 className="text-base font-semibold text-white leading-snug">{item.title}</h2>
          <p className="text-xs text-muted mt-0.5">{item.organizer}</p>
        </div>

        <div className="grid grid-cols-2 gap-y-2 gap-x-4 pt-2 border-t border-border font-mono text-xs">
          <div className="flex items-center gap-1.5 text-neutral-300">
            <Trophy className="w-3.5 h-3.5 text-muted shrink-0" />
            <span>{formatInr(item.prize_pool_inr)}</span>
          </div>
          <div className="flex items-center gap-1.5 text-neutral-300">
            <Users className="w-3.5 h-3.5 text-muted shrink-0" />
            <span>TEAM {teamLabel}</span>
          </div>
          <div className="flex items-center gap-1.5 text-neutral-300 truncate">
            <MapPin className="w-3.5 h-3.5 text-muted shrink-0" />
            <span className="truncate">{locationLabel}</span>
          </div>
          <div className="flex items-center gap-1.5 text-neutral-300">
            <Calendar className="w-3.5 h-3.5 text-muted shrink-0" />
            <span>{formatDateRange(item.event_dates.start_date, item.event_dates.end_date)}</span>
          </div>
        </div>

        {item.tags.length > 0 && (
          <div className="flex flex-wrap gap-1.5 pt-1">
            {item.tags.slice(0, 6).map((tag) => (
              <span
                key={tag}
                className="font-mono text-[10px] text-muted px-1.5 py-0.5 bg-black border border-border"
              >
                #{tag}
              </span>
            ))}
          </div>
        )}
      </div>

      <div className="flex items-center justify-between pt-3 border-t border-border">
        <span className="font-mono text-[10px] text-muted">
          REG BY {item.registration_deadline}
        </span>
        <a
          href={item.registration_url}
          target="_blank"
          rel="noopener noreferrer"
          className="inline-flex items-center gap-1 px-3 py-1.5 bg-white text-black font-mono text-xs font-semibold hover:bg-neutral-200 transition-colors"
        >
          <span>APPLY</span>
          <ArrowUpRight className="w-3.5 h-3.5" />
        </a>
      </div>
    </article>
  );
}
