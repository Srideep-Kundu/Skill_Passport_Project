import { useState } from "react";
import { SocialFeedView } from "./SocialFeedView";
import { SocialMessagesView } from "./SocialMessagesView";
import { SocialNetworkView } from "./SocialNetworkView";
import { SocialProfileViewerModal } from "./SocialProfileViewerModal";

interface SocialWorkspaceProps {
  section: "feed" | "network" | "messages";
  token: string;
  currentUserId: string;
  onNavigateRoute: (routeId: "social_feed" | "social_network" | "social_messages") => void;
}

export function SocialWorkspace({
  section,
  token,
  currentUserId,
  onNavigateRoute,
}: SocialWorkspaceProps) {
  const [inspectProfileId, setInspectProfileId] = useState<string | null>(null);
  const [pendingChatPeerId, setPendingChatPeerId] = useState<string | null>(null);

  function handleMessageUser(studentId: string) {
    setPendingChatPeerId(studentId);
    onNavigateRoute("social_messages");
  }

  return (
    <div className="space-y-6">
      {section === "feed" && (
        <SocialFeedView
          token={token}
          currentUserId={currentUserId}
          onOpenProfile={(id) => setInspectProfileId(id)}
          onMessageUser={handleMessageUser}
        />
      )}

      {section === "network" && (
        <SocialNetworkView
          token={token}
          onOpenProfile={(id) => setInspectProfileId(id)}
          onMessageUser={handleMessageUser}
        />
      )}

      {section === "messages" && (
        <SocialMessagesView
          token={token}
          currentUserId={currentUserId}
          initialPeerId={pendingChatPeerId}
          onClearInitialPeer={() => setPendingChatPeerId(null)}
          onOpenProfile={(id) => setInspectProfileId(id)}
        />
      )}

      <SocialProfileViewerModal
        studentId={inspectProfileId}
        token={token}
        onClose={() => setInspectProfileId(null)}
        onMessageUser={handleMessageUser}
      />
    </div>
  );
}
