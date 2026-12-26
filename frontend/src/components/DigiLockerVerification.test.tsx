import { render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { DigiLockerVerification } from "./DigiLockerVerification";

const mockGetStatus = vi.fn();
const mockGetDocuments = vi.fn();

vi.mock("../api/service", () => ({
  api: {
    getDigiLockerStatus: (...args: unknown[]) => mockGetStatus(...args),
    getDigiLockerDocuments: (...args: unknown[]) => mockGetDocuments(...args),
    generateAadhaarOtp: vi.fn(),
    verifyAadhaarOtp: vi.fn(),
    unlinkDigiLocker: vi.fn(),
    importDigiLockerCredential: vi.fn(),
  },
}));

describe("DigiLockerVerification", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("does not display unverified linked account as live Aadhaar verified", async () => {
    mockGetStatus.mockResolvedValue({
      is_linked: true,
      available_documents_count: 0,
      imported_credentials_count: 0,
      is_simulated: false,
      provider_verified: false,
    });
    mockGetDocuments.mockResolvedValue([]);

    render(<DigiLockerVerification token="tok" />);

    await waitFor(() => {
      expect(
        screen.getByText(/Linked \(Unverified — Not Provider-Verified\)/i)
      ).toBeInTheDocument();
    });
    expect(screen.queryByText(/Live Aadhaar Verified/i)).not.toBeInTheDocument();
    expect(screen.queryByText(/XXXX-XXXX-3821/i)).not.toBeInTheDocument();
  });

  it("labels simulated demo linkage and credentials as unverified", async () => {
    mockGetStatus.mockResolvedValue({
      is_linked: true,
      available_documents_count: 1,
      imported_credentials_count: 0,
      is_simulated: true,
      provider_verified: false,
    });
    mockGetDocuments.mockResolvedValue([
      {
        doc_id: "SIM-1",
        issuer_id: "in.gov.digilocker.swayam.nptel",
        issuer_name: "NPTEL / IIT Madras",
        doc_type: "CERTIFICATE",
        title: "Demo Certificate",
        issued_date: "2025-11-20",
        sample_preview: "Preview text",
        verifiable_skills: ["Python"],
        metadata: {
          issuer_id: "in.gov.digilocker.swayam.nptel",
          issuer_name: "NPTEL / IIT Madras",
          doc_type: "NPTEL_CERTIFICATE",
          doc_id: "SIM-1",
          doc_name: "Demo Certificate",
          issued_date: "2025-11-20",
          signature_verified: false,
          cert_sha256: "a".repeat(64),
          simulated: true,
          verification_source: "simulated_demo",
        },
      },
    ]);

    render(<DigiLockerVerification token="tok" />);

    await waitFor(() => {
      expect(
        screen.getByText(/Linked \(Simulated Demo — Unverified\)/i)
      ).toBeInTheDocument();
    });
    expect(screen.getByText(/Simulated Demo \(Unverified\)/i)).toBeInTheDocument();
    expect(screen.queryByText(/1\.00× Verified Multiplier/i)).not.toBeInTheDocument();
    expect(
      screen.getByText(/does not verify DigiLocker credentials/i)
    ).toBeInTheDocument();
    expect(
      screen.queryByText(/guaranteed 1\.00× Verification Multiplier/i)
    ).not.toBeInTheDocument();
    expect(
      screen.queryByText(/Confidence Multiplier: 1\.00×/i)
    ).not.toBeInTheDocument();
  });
});
