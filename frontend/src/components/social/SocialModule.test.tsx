import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { api } from "../../api/service";
import type {
  SocialDiscoveryPanel,
  SocialFeedPage,
  SocialNetworkOverview,
  SocialNotificationsList,
  SocialPost,
  SocialPrivacyPreferences,
} from "../../api/types";
import { SocialFeedView } from "./SocialFeedView";
import { SocialMessagesView } from "./SocialMessagesView";
import { SocialNetworkView } from "./SocialNetworkView";
import { SocialNotificationsBell } from "./SocialNotificationsBell";
import { SocialPrivacySettingsPanel } from "./SocialPrivacySettingsPanel";

const MOCK_POST: SocialPost = {
  id: "post-1",
  author: {
    id: "student-2",
    full_name: "Priya Nair",
    university: "IIT Madras",
    graduation_year: 2026,
    headline: "Aspiring ML Engineer",
    verified_skills_count: 4,
    is_online: true,
  },
  post_type: "project_showcase",
  title: "Distributed Vector Index",
  content: "Built a pgvector similarity indexer #PostgreSQL #FastAPI",
  visibility: "public",
  is_draft: false,
  hashtags: ["postgresql", "fastapi"],
  mentions: [],
  metadata_json: {
    project_name: "Distributed Vector Index",
    tech_stack: ["Python", "FastAPI", "pgvector"],
    completion_status: "Live v1.0",
    github_url: "https://github.com/priya/vector-index",
  },
  media: [],
  evidence_items: [
    {
      id: "ev-card-1",
      source_kind: "github",
      source_id: "ev-1",
      verification_tier: "verified",
      snapshot_json: {
        title: "vector-index repository",
        subtitle: "GitHub Evidence",
      },
    },
  ],
  poll_options: [],
  collaboration: null,
  skill_exchange: null,
  feedback_request: null,
  repost_of: null,
  reaction_counts: { appreciate: 2 },
  total_reactions: 2,
  my_reaction: null,
  comments_count: 1,
  reposts_count: 0,
  is_bookmarked: false,
  is_following_discussion: false,
  created_at: "2026-12-26T00:00:00Z",
  updated_at: "2026-12-26T00:00:00Z",
};

describe("Social Networking Module UI", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it("renders Feed with project showcase, verified evidence badge, reactions, and discovery sidebar", async () => {
    const feedPage: SocialFeedPage = {
      items: [MOCK_POST],
      next_cursor: null,
      has_more: false,
    };
    const discoveryPanel: SocialDiscoveryPanel = {
      suggested_connections: [
        {
          id: "student-3",
          full_name: "Rohan Das",
          university: "NIT Surathkal",
          headline: "Aspiring Backend Engineer",
          target_roles: ["Backend Engineer"],
          top_skills: ["FastAPI", "Docker"],
          verified_skills_count: 3,
          mutual_connections_count: 1,
          recommendation_reasons: ["Both interested in Distributed Systems"],
          match_score: 0.85,
          connection_status: "none",
          is_following: false,
          is_follower: false,
          is_online: true,
        },
      ],
      collaboration_opportunities: [],
      compatible_skill_exchanges: [],
      trending_discussions: [],
    };

    vi.spyOn(api, "getSocialFeed").mockResolvedValue(feedPage);
    vi.spyOn(api, "getSocialDiscovery").mockResolvedValue(discoveryPanel);
    const reactSpy = vi.spyOn(api, "reactSocialPost").mockResolvedValue({
      post_id: "post-1",
      my_reaction: "celebrate",
      reaction_counts: { appreciate: 2, celebrate: 1 },
      total_reactions: 3,
    });

    render(
      <SocialFeedView
        token="tok"
        currentUserId="student-1"
        onOpenProfile={vi.fn()}
        onMessageUser={vi.fn()}
      />
    );

    await waitFor(() => {
      expect(screen.getAllByText("Distributed Vector Index").length).toBeGreaterThan(0);
    });
    expect(screen.getByText("vector-index repository")).toBeInTheDocument();
    expect(screen.getByText("verified")).toBeInTheDocument();
    expect(screen.getByText("Rohan Das")).toBeInTheDocument();
    expect(screen.getByText("Both interested in Distributed Systems")).toBeInTheDocument();

    fireEvent.click(screen.getByTitle("Celebrate"));
    await waitFor(() => {
      expect(reactSpy).toHaveBeenCalledWith("post-1", "celebrate", "tok");
    });
  });

  it("renders My Network views and supports sending personalized connection request", async () => {
    const overview: SocialNetworkOverview = {
      suggested: [
        {
          id: "student-4",
          full_name: "Ananya Iyer",
          university: "BITS Pilani",
          headline: "Aspiring Data Scientist",
          target_roles: ["Data Scientist"],
          top_skills: ["Python", "PyTorch"],
          verified_skills_count: 2,
          mutual_connections_count: 2,
          recommendation_reasons: ["Complementary Python expertise"],
          match_score: 0.78,
          connection_status: "none",
          is_following: false,
          is_follower: false,
          is_online: false,
        },
      ],
      connections: [],
      received_requests: [],
      sent_requests: [],
      followers: [],
      following: [],
    };
    vi.spyOn(api, "getSocialNetwork").mockResolvedValue(overview);
    const sendConnSpy = vi
      .spyOn(api, "sendSocialConnectionRequest")
      .mockResolvedValue({
        id: "conn-1",
        requester: overview.suggested[0],
        recipient: overview.suggested[0],
        status: "pending",
        message: "Hi Ananya!",
        created_at: "2026-12-26T00:00:00Z",
      });

    render(
      <SocialNetworkView
        token="tok"
        onOpenProfile={vi.fn()}
        onMessageUser={vi.fn()}
      />
    );

    await waitFor(() => {
      expect(screen.getByText("Ananya Iyer")).toBeInTheDocument();
    });
    fireEvent.click(screen.getByRole("button", { name: "Connect" }));
    const noteInput = screen.getByPlaceholderText(/Saw your verified skills/i);
    fireEvent.change(noteInput, { target: { value: "Hi Ananya!" } });
    fireEvent.click(screen.getByRole("button", { name: "Send Invitation" }));

    await waitFor(() => {
      expect(sendConnSpy).toHaveBeenCalledWith("student-4", "Hi Ananya!", "tok");
    });
  });

  it("renders Messages inbox, message history, and sends real messages", async () => {
    vi.spyOn(api, "getSocialConversations").mockResolvedValue([
      {
        id: "conv-1",
        peer: {
          id: "student-2",
          full_name: "Priya Nair",
          university: "IIT Madras",
          verified_skills_count: 4,
          is_online: true,
        },
        request_status: "accepted",
        initiated_by_id: "student-1",
        is_request_for_me: false,
        muted: false,
        archived: false,
        unread_count: 1,
        last_message: null,
        last_message_at: "2026-12-26T00:00:00Z",
        updated_at: "2026-12-26T00:00:00Z",
      },
    ]);
    vi.spyOn(api, "getSocialMessages").mockResolvedValue({
      conversation: {
        id: "conv-1",
        peer: {
          id: "student-2",
          full_name: "Priya Nair",
          university: "IIT Madras",
          verified_skills_count: 4,
          is_online: true,
        },
        request_status: "accepted",
        initiated_by_id: "student-1",
        is_request_for_me: false,
        muted: false,
        archived: false,
        unread_count: 0,
        last_message: null,
        last_message_at: "2026-12-26T00:00:00Z",
        updated_at: "2026-12-26T00:00:00Z",
      },
      messages: [
        {
          id: "msg-1",
          conversation_id: "conv-1",
          sender_id: "student-2",
          body: "Hey, loved your FastAPI post!",
          attachments: [],
          reactions: [],
          deleted_for_everyone: false,
          read_by_recipient: false,
          created_at: "2026-12-26T00:00:00Z",
        },
      ],
      has_more: false,
    });
    vi.spyOn(api, "markSocialConversationRead").mockResolvedValue({ read: true });
    const sendMsgSpy = vi.spyOn(api, "sendSocialMessage").mockResolvedValue({
      id: "msg-2",
      conversation_id: "conv-1",
      sender_id: "student-1",
      body: "Thanks Priya!",
      attachments: [],
      reactions: [],
      deleted_for_everyone: false,
      read_by_recipient: false,
      created_at: "2026-12-26T00:01:00Z",
    });

    render(
      <SocialMessagesView
        token="tok"
        currentUserId="student-1"
        onOpenProfile={vi.fn()}
      />
    );

    await waitFor(() => {
      expect(screen.getByText("Priya Nair")).toBeInTheDocument();
    });
    fireEvent.click(screen.getByText("Priya Nair"));
    await waitFor(() => {
      expect(screen.getByText("Hey, loved your FastAPI post!")).toBeInTheDocument();
    });

    const input = screen.getByPlaceholderText("Write a message...");
    fireEvent.change(input, { target: { value: "Thanks Priya!" } });
    fireEvent.click(screen.getByRole("button", { name: "Send message" }));

    await waitFor(() => {
      expect(sendMsgSpy).toHaveBeenCalled();
      expect(screen.getByText("Thanks Priya!")).toBeInTheDocument();
    });
  });

  it("renders SocialNotificationsBell and Privacy Settings / Blocked Users panel", async () => {
    const notifList: SocialNotificationsList = {
      items: [
        {
          id: "notif-1",
          notification_type: "connection_request",
          title: "New connection request",
          body: "Priya wants to connect",
          is_read: false,
          created_at: "2026-12-26T00:00:00Z",
        },
      ],
      unread_count: 1,
    };
    const prefs: SocialPrivacyPreferences = {
      student_id: "student-1",
      profile_visibility: "public",
      avatar_visibility: "private",
      default_post_visibility: "public",
      connection_request_policy: "everyone",
      message_policy: "message_requests",
      show_activity_status: true,
      show_read_receipts: true,
      discoverable: true,
      notification_preferences: {},
      updated_at: "2026-12-26T00:00:00Z",
    };

    vi.spyOn(api, "getSocialNotifications").mockResolvedValue(notifList);
    vi.spyOn(api, "getSocialPrivacy").mockResolvedValue(prefs);
    vi.spyOn(api, "getSocialBlockedUsers").mockResolvedValue([
      { student_id: "blk-1", full_name: "Blocked Student", blocked_at: "2026-12-26T00:00:00Z" },
    ]);
    const updatePrivacySpy = vi
      .spyOn(api, "updateSocialPrivacy")
      .mockResolvedValue({
        ...prefs,
        avatar_visibility: "connections",
      });
    const unblockSpy = vi.spyOn(api, "unblockSocialUser").mockResolvedValue(undefined);

    render(
      <div>
        <SocialNotificationsBell token="tok" isDarkMode={false} />
        <SocialPrivacySettingsPanel token="tok" />
      </div>
    );

    await waitFor(() => {
      expect(screen.getByText("Blocked Student")).toBeInTheDocument();
    });

    const avatarVisibility = screen.getByRole("combobox", {
      name: /Profile Picture Visibility/i,
    });

    expect(avatarVisibility).toHaveValue("private");

    fireEvent.change(avatarVisibility, {
      target: { value: "connections" },
    });

    await waitFor(() => {
      expect(updatePrivacySpy).toHaveBeenCalledWith(
        { avatar_visibility: "connections" },
        "tok",
      );
      expect(avatarVisibility).toHaveValue("connections");
    });

    fireEvent.click(screen.getByRole("button", { name: "Social notifications" }));
    expect(screen.getByText("New connection request")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Unblock" }));
    await waitFor(() => {
      expect(unblockSpy).toHaveBeenCalledWith("blk-1", "tok");
    });
  });
});
