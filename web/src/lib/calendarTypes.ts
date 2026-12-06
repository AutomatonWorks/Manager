/* The calendar API's shapes (server/routes/Calendar.py, CalendarBodies.py, eventcalendar/Rendering.py), camelCase as
   the server sends them. Field names are converted, values never are: editedFields and serverFields hold the
   store's own snake_case names ("start_time"). */

export type GameKey = 'genshin' | 'zzz' | 'hsr';
export type Category = 'notice' | 'challenge' | 'event' | 'reminder';
export type Region = 'america' | 'europe' | 'asia' | 'tw_hk_mo';
/** where an item came from: "api" is Ennead (Ultra's value, kept for imported items) */
export type Origin = 'api' | 'automatonworks' | 'user';
export type Level = 'normal' | 'done' | 'warn' | 'urgent';

/** What a source said about an item when it was last fetched; an edited item can be reverted to it. */
export interface UpstreamFields {
  category: Category;
  name: string;
  startTime: number;
  endTime: number;
  multiplier: number;
}

/** One stored item, as calendar_items.json keeps it, with one account's done, snooze and reminder state on top. */
export interface StoredItem {
  key: string;
  game: GameKey;
  origin: Origin;
  category: Category;
  name: string;
  startTime: number;
  endTime: number;
  done: boolean;
  doneOccurrence: number | null;
  redH: number | null;
  amberH: number | null;
  leadH: number | null;
  repeatDays: number;
  repeatMonthlyDay: number;
  daysPerWeek: number;
  doneCount: number;
  doneWeek: number | null;
  remindAt: number | null;
  reminderDueAt: number | null;
  snoozedUntil: number | null;
  /** "prefix:name", "emoji:<code points>" or "" */
  icon: string;
  userEdited: boolean;
  multiplier: number;
  upstream: UpstreamFields | null;
  serverFields: string[];
  supersededBy: string | null;
  /** a user item for one account only; null for every account the game tracks */
  forAccount: string | null;
}

/** One row of GET /api/calendar: an item's current occurrence, or a read-only preview of the next one, for one
    tracked account. Rows of different accounts share the item's key. */
export interface CalendarRow extends StoredItem {
  /** the tracked account whose state the row carries; "" is the calendar's one account with no HoYoLAB login */
  account: string;
  /** the stored key; a preview's own key ends in ":next" and does not exist in the store */
  fileKey: string;
  /** the stored window; startTime/endTime are the occurrence's */
  baseStart: number;
  baseEnd: number;
  level: Level;
  /** close enough to its start (lead_h) to show on the compact card */
  soon: boolean;
  preview: boolean;
  pending: boolean;
  snoozed: boolean;
  /** the latest a snooze may run to */
  snoozeMax: number;
  recurring: boolean;
  reminderDue: boolean;
  /** store field names ("start_time") that no longer match the source */
  editedFields: string[];
  revertable: boolean;
  /** a HIDE filter rule catches it: listed only while hidden items are shown */
  hidden: boolean;
  /** a MUTE filter rule catches it: shown, never notifies */
  muted: boolean;
  /** the other source's item this one stands in for (matched by title, or linked by hand) */
  twin: TwinInfo | null;
}

export interface TwinInfo {
  key: string;
  name: string;
  origin: Origin;
  /** linked by hand with Same as...; false when matched by title */
  linked: boolean;
}

/** A game's calendar thresholds: percentages of an item's own window, and hours before its start. */
export interface EventThresholds {
  urgentPct: number;
  warnPct: number;
  leadH: number;
}

export interface GameInfo {
  key: GameKey;
  label: string;
  shortLabel: string;
  order: number;
  region: Region;
  /** only enabled games show; every game starts enabled */
  enabled: boolean;
  resetUtcOffsetHours: number;
  enneadFetched: number;
  awFetched: number;
  /** the AutomatonWorks API's last document, as published */
  awDocument: unknown;
  /** Ennead challenge type -> days between two windows */
  challengeCadenceDays: Record<string, number>;
  defaultChallengeCadenceDays: number;
  eventThresholds: EventThresholds;
}

export interface RegionInfo {
  key: Region;
  label: string;
  utcOffsetHours: number;
}

export interface BannerCharacter {
  name: string;
  element: string;
}

export interface SpecialBanner {
  name: string;
  endTime: number | null;
  characters: BannerCharacter[];
  weapons: string[];
}

export interface BannerSpan {
  name: string;
  startTime: number;
  endTime: number;
}

/** The banners running now in one game (eventcalendar/sources/EnneadBanners.py) with the game's thresholds. */
export interface GameBanners {
  version: string;
  endTime: number | null;
  characters: { five: BannerCharacter[]; four: string[] };
  weapons: { five: string[] };
  special: SpecialBanner | null;
  calendar: BannerSpan[];
  redH: number;
  amberH: number;
}

/** A HoYoLAB account a game's card tracks (eventcalendar/CalendarAccounts.py): an opaque id, never a token. */
export interface TrackedAccount {
  id: string;
  /** "" only for the account of a game no HoYoLAB login allows yet */
  name: string;
  nickname: string;
}

export interface CalendarPayload {
  now: number;
  games: GameInfo[];
  regions: RegionInfo[];
  categories: Category[];
  categoryLabels: Record<Category, string>;
  items: Partial<Record<GameKey, CalendarRow[]>>;
  /** null, not missing, for a game with nothing running */
  banners: Partial<Record<GameKey, GameBanners | null>>;
  /** each card's tracked accounts, in account order: one section each */
  accounts: Partial<Record<GameKey, TrackedAccount[]>>;
  /** the Tracking filter: one account's id, "" for every account */
  tracking: string;
  /** a shown game has more than one HoYoLAB account; three accounts with one game each are, in practice, one: until
      a game has two, the account filters, the cards' Manage, the account headings and the tour stay out of sight */
  multiAccount: boolean;
}

/** The editable fields of an item, as POST and PUT /api/calendar/items take them. */
export interface ItemFields {
  category?: Category;
  name: string;
  startTime: number;
  endTime: number;
  redH?: number | null;
  amberH?: number | null;
  leadH?: number | null;
  repeatDays?: number;
  /** 1-31: that day of each month; 0 is off */
  repeatMonthlyDay?: number;
  /** 0 one-shot, 7 every day, 1-6 a weekly cap */
  daysPerWeek?: number;
  icon?: string;
  multiplier?: number;
}

export interface CreateItemBody extends ItemFields {
  game: GameKey;
  /** chosen by the client so a retried create does not add a second item */
  key?: string;
  /** ties the item to one tracked account; null or missing is every account */
  forAccount?: string | null;
}

export interface EditItemBody extends ItemFields {
  key: string;
  /** user items only; missing leaves it as it is */
  forAccount?: string | null;
}

export interface DoneBody {
  key: string;
  account: string;
  done: boolean;
  /** the occurrence's start, for a recurring item */
  occurrence?: number | null;
  /** repeatable items: days used within doneWeek (the Monday reset it belongs to); both or neither */
  doneCount?: number | null;
  doneWeek?: number | null;
}

export interface CreatedItem {
  key: string;
  created: boolean;
}

export interface EditedItem {
  key: string;
  changed: boolean;
}

export interface DeletedItem {
  /** a user item is removed; any other is only marked done, since its source would bring it back */
  action: 'deleted' | 'done';
}

export interface ItemBrief {
  key: string;
  name: string;
  startTime: number;
  endTime: number;
}

export interface GameDiscrepancies {
  checkedAt: number;
  matched: number;
  differentDates: { ennead: ItemBrief; api: ItemBrief }[];
  onlyEnnead: ItemBrief[];
  onlyApi: ItemBrief[];
}

/** null for a game whose two sources have not both been fetched yet */
export type Discrepancies = Partial<Record<GameKey, GameDiscrepancies | null>>;

/** a calendar source, as the switches and the rules name it */
export type SourceName = 'ennead' | 'automatonworks';

/** One calendar source across every game: one switch applies to all of them. */
export interface SourceStatus {
  enabled: boolean;
  /** items it has on the calendar now in every game (not a twin, not hidden by a rule) */
  shown: number;
  /** unix time of the latest successful fetch of any game; null for never */
  okAt: number | null;
  /** the games whose last fetch failed, and why */
  errors: { game: GameKey; error: string }[];
}

export type SourceReport = Partial<Record<SourceName, SourceStatus>>;

/** One account a client allows for a game, as Manage lists it (server/routes/CalendarTracking.py). */
export interface AllowedAccount {
  id: string;
  name: string;
  nickname: string | null;
  level: number | null;
  /** what the account's section of the card shows now */
  open: number;
  tracked: boolean;
}

export interface AccountsGame {
  key: GameKey;
  label: string;
  accounts: AllowedAccount[];
}

export interface AccountsReport {
  games: AccountsGame[];
  tracking: string;
}

export type RuleAction = 'hide' | 'mute';
export type RuleMatch = 'contains' | 'regex';

/** A filter rule (eventcalendar/CalendarRules.py). */
export interface FilterRule {
  id: string;
  game: GameKey | 'any';
  source: SourceName | 'user' | 'any';
  category: Category | 'any';
  match: RuleMatch;
  text: string;
  action: RuleAction;
}
