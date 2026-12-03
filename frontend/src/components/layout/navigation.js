import { House, SquarePen, Fingerprint, BookOpen, CalendarDays, Library, ChartNoAxesCombined, Settings2 } from "lucide-react";

export const navigation = [
  { path: "/", label: "Overview", icon: House, color: "overview", description: "A clear view of your personal brand, all in one place.", detail: "Capture an idea, explore your workspace and resume your current Studio draft." },
  { path: "/studio", label: "AI Studio", icon: SquarePen, color: "studio" },
  { path: "/brand-dna", label: "Brand DNA", icon: Fingerprint, color: "brand", description: "Make every post sound more like you.", detail: "Your voice, experience and professional point of view will shape a reusable brand profile. This feature is planned." },
  { path: "/knowledge", label: "Knowledge Base", icon: BookOpen, color: "knowledge", description: "Give your ideas a source of truth.", detail: "A space for the knowledge and experience behind your writing. Document collection and retrieval are planned." },
  { path: "/planner", label: "Content Planner", icon: CalendarDays, color: "planner", description: "Find a rhythm for sharing what you know.", detail: "Plan topics and organize your publishing calendar. Scheduling and publishing are not available yet." },
  { path: "/library", label: "Content Library", icon: Library, color: "library", description: "Build a body of work worth returning to.", detail: "A home for saved drafts and published work is planned. Current Studio drafts stay in this tab until you refresh or start fresh." },
  { path: "/analytics", label: "Analytics", icon: ChartNoAxesCombined, color: "analytics", description: "Understand what connects with your audience.", detail: "Performance insights are planned. No social account is connected and no engagement data is being collected." },
  { path: "/settings", label: "Settings", icon: Settings2, color: "overview", description: "A workspace that works your way.", detail: "Choose Midnight Steel or Warm Obsidian in Appearance. Account and other workspace settings remain planned." },
];
