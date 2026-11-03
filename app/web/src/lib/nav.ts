import { Activity, BookOpenText, Bot, Brain, BrainCircuit, Cable, CalendarCheck, Columns3, FlaskConical, FolderKanban, FolderLock, FlaskRound, Gavel, Library, MessageSquare, Microscope, Repeat, Smartphone, Users, Warehouse } from "lucide-react";
import type { LucideIcon } from "lucide-react";

/** The dashboard's screens, grouped by what they're for (M62). Memory & trust sits second: it's what KBOS is for.
 *  Lab starts folded away. Each item is tied to the brain region it lives in (hover shows it; the region lights up). */
export interface NavItem {
  to: string; label: string; icon: LucideIcon; region: string;
  personal?: boolean; badge?: boolean; boardBadge?: boolean; jobs?: boolean;
  addon?: string;                   // KBOS Slim Core (M68): shown only when this add-on is on ([features] addons)
}
export interface NavSection { key: string; label: string; short: string; folded?: boolean; items: NavItem[] }

export const SECTIONS: NavSection[] = [
  { key: "ask", label: "Ask", short: "Ask", items: [
    { to: "/", label: "Assistant", icon: MessageSquare, region: "broca" },
    { to: "/today", label: "Today", icon: CalendarCheck, region: "prefrontal", personal: true },
  ] },
  { key: "trust", label: "Memory & trust", short: "Trust", items: [
    { to: "/memory", label: "Memory: review, still true?, where it came from", icon: Brain, region: "hippocampus", personal: true },
    { to: "/evals", label: "Proof: evals, approved answers, time saved", icon: FlaskRound, region: "cingulate", personal: true },
  ] },
  { key: "knowledge", label: "Knowledge", short: "Know", items: [
    { to: "/knowledge", label: "Knowledge", icon: Library, region: "temporal", personal: true },
    { to: "/files", label: "Files", icon: FolderLock, region: "hippocampus", personal: true },
    { to: "/wiki", label: "Wiki", icon: BookOpenText, region: "temporal", personal: true, addon: "wiki" },
    { to: "/connections", label: "Connections", icon: Cable, region: "thalamus", personal: true },
  ] },
  { key: "agents", label: "Agents", short: "Agents", items: [
    { to: "/research", label: "Research", icon: FlaskConical, region: "prefrontal", addon: "crew" },
    { to: "/board", label: "Board", icon: FolderKanban, region: "prefrontal", personal: true, boardBadge: true, addon: "board" },
    { to: "/workers", label: "Workers", icon: Users, region: "cerebellum", personal: true, badge: true, addon: "crew" },
    { to: "/council", label: "Council", icon: Gavel, region: "prefrontal", personal: true, addon: "council" },
    { to: "/loop", label: "Loop", icon: Repeat, region: "cingulate", personal: true, addon: "loop" },
    { to: "/agents", label: "Agents", icon: Bot, region: "motor", personal: true, addon: "crew" },
    { to: "/jobs", label: "Jobs", icon: Activity, region: "occipital", personal: true, jobs: true },
  ] },
  { key: "lab", label: "Lab", short: "Lab", folded: true, items: [
    { to: "/brain", label: "Look inside the brain", icon: BrainCircuit, region: "thalamus", personal: true, addon: "brain" },
    { to: "/compare", label: "Compare models", icon: Columns3, region: "brainstem" },
    { to: "/contextlab", label: "Context Lab", icon: Microscope, region: "cingulate", personal: true, addon: "contextlab" },
    { to: "/station", label: "Station", icon: Warehouse, region: "cerebellum", personal: true, addon: "loop" },
    { to: "/pocket", label: "Pocket", icon: Smartphone, region: "cerebellum", personal: true },
  ] },
];

/** Is this screen part of the install? Core screens always are; an add-on's only when it is turned on (M68). */
export function included(n: NavItem, addons: string[] | undefined): boolean {
  return !n.addon || (addons || []).includes(n.addon) || (addons || []).includes("all");
}

/** Every screen, flat (for anything that only needs the list). */
export const NAV: NavItem[] = SECTIONS.flatMap((s) => s.items);
