import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { GoogleOAuthProvider } from "@react-oauth/google";
import "./styles.css";
import "./styles/light-teal-theme.css";
import "./styles/light-teal-reference.css";
import "./styles/profile-modal-light.css";
import "./styles/night-petrol-dark.css";
import { App } from "./App";
import { AuthProvider } from "./auth/AuthContext";
import "./localization/i18n";
import { LocalizationProvider } from "./localization/LocalizationProvider";
import { ThemeProvider } from "./theme/ThemeContext";

const googleClientId = import.meta.env.VITE_GOOGLE_CLIENT_ID || "";

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <GoogleOAuthProvider clientId={googleClientId}>
      <ThemeProvider>
        <AuthProvider>
          <LocalizationProvider>
            <App />
          </LocalizationProvider>
        </AuthProvider>
      </ThemeProvider>
    </GoogleOAuthProvider>
  </StrictMode>
);
