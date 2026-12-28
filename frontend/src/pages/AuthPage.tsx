import { AuthPageLight } from "./AuthPageLight";

type Mode = "login" | "register" | "forgot_password" | "reset_password";
type RegistrationRole = "student" | "recruiter" | "academician" | "institution";

export interface AuthPageProps {
  isModal?: boolean;
  initialMode?: Mode;
  initialRole?: RegistrationRole;
  initialResetToken?: string;
  onClose?: () => void;
  onBusyChange?: (busy: boolean) => void;
}

/**
 * Single unified authentication interface shared across both Light and Dark themes.
 * Theme switching preserves form state, selected role, active pane, and popup state.
 */
export function AuthPage({
  isModal = false,
  initialMode = "login",
  initialRole = "student",
  initialResetToken = "",
  onClose,
  onBusyChange,
}: AuthPageProps) {
  return (
    <AuthPageLight
      isModal={isModal}
      initialMode={initialMode}
      initialRole={initialRole}
      initialResetToken={initialResetToken}
      onClose={onClose}
      onBusyChange={onBusyChange}
    />
  );
}
