import { useEffect } from "react";
import { Command } from "cmdk";
import {
  LayoutDashboard,
  FileText,
  Award,
  User,
  Briefcase,
  Compass,
  ListTodo,
  Activity,
  Search,
  BadgeCheck,
  Target,
  Users2,
  TrendingUp,
  Layers,
  BarChart3,
} from "lucide-react";
import type { StudentTab, RecruiterTab } from "../App";

interface CommandPaletteProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  role: "student" | "recruiter";
  onSelectStudentTab: (tab: StudentTab) => void;
  onSelectRecruiterTab: (tab: RecruiterTab) => void;
}

export function CommandPalette({
  open,
  onOpenChange,
  role,
  onSelectStudentTab,
  onSelectRecruiterTab,
}: CommandPaletteProps) {
  useEffect(() => {
    const down = (e: KeyboardEvent) => {
      if (e.key === "k" && (e.metaKey || e.ctrlKey)) {
        e.preventDefault();
        onOpenChange(!open);
      }
    };
    document.addEventListener("keydown", down);
    return () => document.removeEventListener("keydown", down);
  }, [onOpenChange, open]);

  if (!open) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-start justify-center pt-20 px-4 bg-[#0F172A]/40 backdrop-blur-xs transition-all font-sans">
      <div
        className="fixed inset-0"
        onClick={() => onOpenChange(false)}
        aria-hidden="true"
      />
      <div className="lumina-elevated relative w-full max-w-lg overflow-hidden rounded-[12px] border border-[var(--border)] bg-[var(--surface-elevated)] z-10 text-[var(--text-primary)]" role="dialog" aria-modal="true" aria-label="Command palette">
        <Command className="w-full">
          <div className="flex items-center border-b border-[#E5E1D8] px-4 py-3.5">
            <Search className="h-4 w-4 shrink-0 text-[#64748B] mr-2.5" />
            <Command.Input
              placeholder="Type a command or jump to page... (Esc to close)"
              className="w-full bg-transparent text-xs placeholder:text-[#64748B] focus:outline-none text-[#111827] font-sans"
            />
          </div>

          <Command.List className="max-h-72 overflow-y-auto p-2 space-y-1">
            <Command.Empty className="py-6 text-center text-xs text-[#64748B] font-mono">
              No matching pages or actions found.
            </Command.Empty>

            <Command.Group heading="Navigation Pages" className="font-mono text-[10px] uppercase tracking-wider text-[#64748B] font-semibold px-2 py-1">
              {role === "student" ? (
                <>
                  <Command.Item
                    onSelect={() => {
                      onSelectStudentTab("overview");
                      onOpenChange(false);
                    }}
                    className="flex items-center gap-2.5 rounded-lg px-3 py-2 text-xs text-[#475569] hover:text-[#111827] hover:bg-[#F7F5F0] cursor-pointer transition-colors"
                  >
                    <LayoutDashboard className="h-3.5 w-3.5 text-[#B08D57]" />
                    <span>Overview</span>
                  </Command.Item>

                  <Command.Item
                    onSelect={() => {
                      onSelectStudentTab("profile_evidence");
                      onOpenChange(false);
                    }}
                    className="flex items-center gap-2.5 rounded-lg px-3 py-2 text-xs text-[#475569] hover:text-[#111827] hover:bg-[#F7F5F0] cursor-pointer transition-colors"
                  >
                    <FileText className="h-3.5 w-3.5 text-[#B08D57]" />
                    <span>Evidence</span>
                  </Command.Item>

                  <Command.Item
                    onSelect={() => {
                      onSelectStudentTab("upskill_gaps");
                      onOpenChange(false);
                    }}
                    className="flex items-center gap-2.5 rounded-lg px-3 py-2 text-xs text-[#475569] hover:text-[#111827] hover:bg-[#F7F5F0] cursor-pointer transition-colors"
                  >
                    <Activity className="h-3.5 w-3.5 text-[#B08D57]" />
                    <span>Skill Gaps & Goals</span>
                  </Command.Item>

                  <Command.Item
                    onSelect={() => {
                      onSelectStudentTab("placements_internships");
                      onOpenChange(false);
                    }}
                    className="flex items-center gap-2.5 rounded-lg px-3 py-2 text-xs text-[#475569] hover:text-[#111827] hover:bg-[#F7F5F0] cursor-pointer transition-colors"
                  >
                    <Briefcase className="h-3.5 w-3.5 text-[#B08D57]" />
                    <span>Internships</span>
                  </Command.Item>

                  <Command.Item
                    onSelect={() => {
                      onSelectStudentTab("placements_jobs");
                      onOpenChange(false);
                    }}
                    className="flex items-center gap-2.5 rounded-lg px-3 py-2 text-xs text-[#475569] hover:text-[#111827] hover:bg-[#F7F5F0] cursor-pointer transition-colors"
                  >
                    <Compass className="h-3.5 w-3.5 text-[#B08D57]" />
                    <span>Job Opportunities</span>
                  </Command.Item>

                  <Command.Item
                    onSelect={() => {
                      onSelectStudentTab("upskill_assessment");
                      onOpenChange(false);
                    }}
                    className="flex items-center gap-2.5 rounded-lg px-3 py-2 text-xs text-[#475569] hover:text-[#111827] hover:bg-[#F7F5F0] cursor-pointer transition-colors"
                  >
                    <Award className="h-3.5 w-3.5 text-[#B08D57]" />
                    <span>Skill Assessment</span>
                  </Command.Item>

                  <Command.Item
                    onSelect={() => {
                      onSelectStudentTab("upskill_learning");
                      onOpenChange(false);
                    }}
                    className="flex items-center gap-2.5 rounded-lg px-3 py-2 text-xs text-[#475569] hover:text-[#111827] hover:bg-[#F7F5F0] cursor-pointer transition-colors"
                  >
                    <ListTodo className="h-3.5 w-3.5 text-[#B08D57]" />
                    <span>Learning Hub</span>
                  </Command.Item>

                  <Command.Item
                    onSelect={() => {
                      onSelectStudentTab("placements_campus");
                      onOpenChange(false);
                    }}
                    className="flex items-center gap-2.5 rounded-lg px-3 py-2 text-xs text-[#475569] hover:text-[#111827] hover:bg-[#F7F5F0] cursor-pointer transition-colors"
                  >
                    <Briefcase className="h-3.5 w-3.5 text-[#B08D57]" />
                    <span>Campus Placements</span>
                  </Command.Item>

                  <Command.Item
                    onSelect={() => {
                      onSelectStudentTab("events_mentorship");
                      onOpenChange(false);
                    }}
                    className="flex items-center gap-2.5 rounded-lg px-3 py-2 text-xs text-[#475569] hover:text-[#111827] hover:bg-[#F7F5F0] cursor-pointer transition-colors"
                  >
                    <User className="h-3.5 w-3.5 text-[#B08D57]" />
                    <span>Mentorship</span>
                  </Command.Item>

                  <Command.Item
                    onSelect={() => {
                      onSelectStudentTab("events_hackathons");
                      onOpenChange(false);
                    }}
                    className="flex items-center gap-2.5 rounded-lg px-3 py-2 text-xs text-[#475569] hover:text-[#111827] hover:bg-[#F7F5F0] cursor-pointer transition-colors"
                  >
                    <Award className="h-3.5 w-3.5 text-[#B08D57]" />
                    <span>Hackathons</span>
                  </Command.Item>

                  <Command.Item
                    onSelect={() => {
                      onSelectStudentTab("events_team_formation");
                      onOpenChange(false);
                    }}
                    className="flex items-center gap-2.5 rounded-lg px-3 py-2 text-xs text-[#475569] hover:text-[#111827] hover:bg-[#F7F5F0] cursor-pointer transition-colors"
                  >
                    <User className="h-3.5 w-3.5 text-[#B08D57]" />
                    <span>Team Formation</span>
                  </Command.Item>
                </>
              ) : (
                <>
                  <Command.Item
                    onSelect={() => {
                      onSelectRecruiterTab("overview");
                      onOpenChange(false);
                    }}
                    className="flex items-center gap-2.5 rounded-lg px-3 py-2 text-xs text-[#475569] hover:text-[#111827] hover:bg-[#F7F5F0] cursor-pointer transition-colors"
                  >
                    <LayoutDashboard className="h-3.5 w-3.5 text-[#B08D57]" />
                    <span>Overview</span>
                  </Command.Item>

                  <Command.Item
                    onSelect={() => {
                      onSelectRecruiterTab("evidence_graph");
                      onOpenChange(false);
                    }}
                    className="flex items-center gap-2.5 rounded-lg px-3 py-2 text-xs text-[#475569] hover:text-[#111827] hover:bg-[#F7F5F0] cursor-pointer transition-colors"
                  >
                    <BadgeCheck className="h-3.5 w-3.5 text-[#B08D57]" />
                    <span>Evidence Graph</span>
                  </Command.Item>

                  <Command.Item
                    onSelect={() => {
                      onSelectRecruiterTab("discovery");
                      onOpenChange(false);
                    }}
                    className="flex items-center gap-2.5 rounded-lg px-3 py-2 text-xs text-[#475569] hover:text-[#111827] hover:bg-[#F7F5F0] cursor-pointer transition-colors"
                  >
                    <Compass className="h-3.5 w-3.5 text-[#B08D57]" />
                    <span>Talent Discovery</span>
                  </Command.Item>

                  <Command.Item
                    onSelect={() => {
                      onSelectRecruiterTab("matches");
                      onOpenChange(false);
                    }}
                    className="flex items-center gap-2.5 rounded-lg px-3 py-2 text-xs text-[#475569] hover:text-[#111827] hover:bg-[#F7F5F0] cursor-pointer transition-colors"
                  >
                    <Target className="h-3.5 w-3.5 text-[#B08D57]" />
                    <span>Explainable Matches</span>
                  </Command.Item>

                  <Command.Item
                    onSelect={() => {
                      onSelectRecruiterTab("comparison");
                      onOpenChange(false);
                    }}
                    className="flex items-center gap-2.5 rounded-lg px-3 py-2 text-xs text-[#475569] hover:text-[#111827] hover:bg-[#F7F5F0] cursor-pointer transition-colors"
                  >
                    <Users2 className="h-3.5 w-3.5 text-[#B08D57]" />
                    <span>Candidate Comparison</span>
                  </Command.Item>

                  <Command.Item
                    onSelect={() => {
                      onSelectRecruiterTab("skills");
                      onOpenChange(false);
                    }}
                    className="flex items-center gap-2.5 rounded-lg px-3 py-2 text-xs text-[#475569] hover:text-[#111827] hover:bg-[#F7F5F0] cursor-pointer transition-colors"
                  >
                    <TrendingUp className="h-3.5 w-3.5 text-[#B08D57]" />
                    <span>Skill Intelligence</span>
                  </Command.Item>

                  <Command.Item
                    onSelect={() => {
                      onSelectRecruiterTab("pipeline");
                      onOpenChange(false);
                    }}
                    className="flex items-center gap-2.5 rounded-lg px-3 py-2 text-xs text-[#475569] hover:text-[#111827] hover:bg-[#F7F5F0] cursor-pointer transition-colors"
                  >
                    <Layers className="h-3.5 w-3.5 text-[#B08D57]" />
                    <span>Talent Pipeline</span>
                  </Command.Item>

                  <Command.Item
                    onSelect={() => {
                      onSelectRecruiterTab("internships");
                      onOpenChange(false);
                    }}
                    className="flex items-center gap-2.5 rounded-lg px-3 py-2 text-xs text-[#475569] hover:text-[#111827] hover:bg-[#F7F5F0] cursor-pointer transition-colors"
                  >
                    <Briefcase className="h-3.5 w-3.5 text-[#B08D57]" />
                    <span>Internship Management</span>
                  </Command.Item>

                  <Command.Item
                    onSelect={() => {
                      onSelectRecruiterTab("applications");
                      onOpenChange(false);
                    }}
                    className="flex items-center gap-2.5 rounded-lg px-3 py-2 text-xs text-[#475569] hover:text-[#111827] hover:bg-[#F7F5F0] cursor-pointer transition-colors"
                  >
                    <FileText className="h-3.5 w-3.5 text-[#B08D57]" />
                    <span>Candidate Applications</span>
                  </Command.Item>

                  <Command.Item
                    onSelect={() => {
                      onSelectRecruiterTab("analytics");
                      onOpenChange(false);
                    }}
                    className="flex items-center gap-2.5 rounded-lg px-3 py-2 text-xs text-[#475569] hover:text-[#111827] hover:bg-[#F7F5F0] cursor-pointer transition-colors"
                  >
                    <BarChart3 className="h-3.5 w-3.5 text-[#B08D57]" />
                    <span>Analytics & Insights</span>
                  </Command.Item>
                </>
              )}
            </Command.Group>
          </Command.List>

          <div className="flex items-center justify-between border-t border-[#E5E1D8] bg-[#F7F5F0] px-4 py-2.5 font-mono text-[10px] text-[#64748B]">
            <span>Use ↑↓ keys to navigate, Enter to select</span>
            <kbd className="rounded-sm border border-[#E5E1D8] bg-[#FFFFFF] px-1.5 py-0.5 text-[#475569]">
              ESC
            </kbd>
          </div>
        </Command>
      </div>
    </div>
  );
}
