import { Palette, Sparkles } from "lucide-react";
import {
  useTheme,
  type LightBgPreset,
  type LightButtonStyle,
} from "../theme/ThemeContext";

const BG_PRESETS: readonly { id: LightBgPreset; label: string; description: string; swatch: string }[] = [
  {
    id: "mist",
    label: "Sea Glass Mist",
    description: "Airy default canvas with soft sea-glass sheen.",
    swatch:
      "radial-gradient(ellipse at 90% 10%, #D8F2ED, transparent 65%), linear-gradient(135deg, #F8FCFA, #E8F5F0)",
  },
  {
    id: "flow",
    label: "Lagoon Flow",
    description: "Richer diagonal lagoon gradients with deeper teal edges.",
    swatch:
      "radial-gradient(ellipse at 92% 10%, #73D9CF, transparent 62%), radial-gradient(ellipse at 8% 92%, #2DA69A66, transparent 60%), linear-gradient(135deg, #FEFEFC, #E0F1EB)",
  },
  {
    id: "horizon",
    label: "Deepwater Horizon",
    description: "Crisp top-left porcelain brightening into bottom sea glass.",
    swatch:
      "radial-gradient(ellipse at 90% 92%, #73D9CFBB, transparent 60%), linear-gradient(145deg, #F8FCFA, #D8F2ED)",
  },
];

const BUTTON_STYLES: readonly {
  id: LightButtonStyle;
  label: string;
  description: string;
  previewBg: string;
  previewText: string;
}[] = [
  {
    id: "liquid",
    label: "Liquid Teal",
    description: "Animated ocean-teal gradient with crisp white label.",
    previewBg:
      "linear-gradient(105deg, #77DAD0, #4EBEB3 34%, #3BB0A5 44%, #33AB9F 58%, #4DBDB2 71%, #59C6BB 86%, #036873)",
    previewText: "#FFFFFF",
  },
  {
    id: "satin",
    label: "Sea Glass Satin",
    description: "Soft luminous sea-glass gradient with deep slate ink.",
    previewBg: "linear-gradient(110deg, #B5E9E3, #D8F2ED, #EEF8F4, #BDEBE5)",
    previewText: "#173437",
  },
];

export function LightAppearanceSettings() {
  const {
    isDarkMode,
    lightBgPreset,
    setLightBgPreset,
    lightButtonStyle,
    setLightButtonStyle,
  } = useTheme();

  return (
    <div className="space-y-4 pt-3 border-t border-[var(--border)]">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2 text-sm font-medium text-[var(--text-primary)]">
          <Palette className="h-4 w-4 text-[var(--accent)]" aria-hidden="true" />
          Light Mode Appearance
        </div>
        {isDarkMode && (
          <span className="text-[11px] font-mono text-[var(--text-secondary)]">
            Applies when Light Mode is active (Dark Mode unchanged)
          </span>
        )}
      </div>

      {/* Background Presets */}
      <div className="space-y-2">
        <div className="text-xs font-medium text-[var(--text-secondary)]">Canvas Background</div>
        <div role="radiogroup" aria-label="Light mode background preset" className="grid grid-cols-1 sm:grid-cols-3 gap-2.5">
          {BG_PRESETS.map((preset) => {
            const active = lightBgPreset === preset.id;
            return (
              <button
                key={preset.id}
                type="button"
                role="radio"
                aria-checked={active}
                onClick={() => setLightBgPreset(preset.id)}
                className={`rounded-xl border p-2.5 text-left transition cursor-pointer ${
                  active
                    ? "border-[var(--accent)] ring-1 ring-[var(--accent)]"
                    : "border-[var(--border)] hover:border-[var(--accent)]/60"
                }`}
              >
                <div
                  className="h-10 w-full rounded-lg border border-[var(--border)]/70 mb-2"
                  style={{ background: preset.swatch }}
                  aria-hidden="true"
                />
                <div className="text-xs font-semibold text-[var(--text-primary)]">{preset.label}</div>
                <div className="text-[10px] text-[var(--text-secondary)] leading-snug mt-0.5">
                  {preset.description}
                </div>
              </button>
            );
          })}
        </div>
      </div>

      {/* Button Styles */}
      <div className="space-y-2">
        <div className="flex items-center gap-1.5 text-xs font-medium text-[var(--text-secondary)]">
          <Sparkles className="h-3.5 w-3.5 text-[var(--accent)]" aria-hidden="true" />
          Primary Button Style
        </div>
        <div role="radiogroup" aria-label="Light mode button style" className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
          {BUTTON_STYLES.map((style) => {
            const active = lightButtonStyle === style.id;
            return (
              <button
                key={style.id}
                type="button"
                role="radio"
                aria-checked={active}
                onClick={() => setLightButtonStyle(style.id)}
                className={`rounded-xl border p-3 text-left transition cursor-pointer ${
                  active
                    ? "border-[var(--accent)] ring-1 ring-[var(--accent)]"
                    : "border-[var(--border)] hover:border-[var(--accent)]/60"
                }`}
              >
                <div
                  className="inline-flex items-center justify-center rounded-full px-3.5 py-1 text-[11px] font-semibold mb-2"
                  style={{ background: style.previewBg, color: style.previewText }}
                >
                  {style.label}
                </div>
                <div className="text-[10px] text-[var(--text-secondary)] leading-snug">
                  {style.description}
                </div>
              </button>
            );
          })}
        </div>
      </div>
    </div>
  );
}
