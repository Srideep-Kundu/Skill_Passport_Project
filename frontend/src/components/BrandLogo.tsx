import { useTheme } from "../theme/ThemeContext";

export const DARK_MODE_LOGO_SRC = "/branding/lumina-intel-dark.png";
export const LIGHT_MODE_LOGO_SRC = "/branding/lumina-intel-light.png";

export function getBrandLogoSrc(isDarkMode: boolean): string {
  return isDarkMode ? DARK_MODE_LOGO_SRC : LIGHT_MODE_LOGO_SRC;
}

interface BrandLogoProps {
  className?: string;
  alt?: string;
}

export function BrandLogo({ className = "", alt = "Lumina Intel" }: BrandLogoProps) {
  const { isDarkMode } = useTheme();
  return (
    <img
      src={getBrandLogoSrc(isDarkMode)}
      alt={alt}
      width={40}
      height={40}
      className={`h-10 w-10 shrink-0 object-contain bg-transparent ${className}`}
    />
  );
}
