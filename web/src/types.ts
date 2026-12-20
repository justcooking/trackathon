export type PlatformType = 'devfolio' | 'unstop' | 'hack2skill' | 'luma' | 'campus' | 'other';
export type ModeType = 'online' | 'offline' | 'hybrid';

export interface Hackathon {
  id: string;
  title: string;
  organizer: string;
  platform: PlatformType;
  mode: ModeType;
  city: string | null;
  state: string | null;
  is_campus_circuit: boolean;
  is_official_flagship_campus?: boolean;
  archived?: boolean;
  registration_deadline: string;
  event_dates: {
    start_date: string;
    end_date: string;
  };
  team_size: {
    min: number;
    max: number;
  };
  prize_pool_inr: number | null;
  entry_fee_inr: number;
  is_verified_buildathon: boolean;
  registration_url: string;
  tags: string[];
  raw_snippet?: string | null;
  last_verified_at: string;
}
