import { usePrivateAvatar } from "../../hooks/usePrivateAvatar";
import { getStudentInitials } from "../../navigation/studentNavigation";

interface PrivateSocialAvatarProps {
  accountId: string;
  avatarReference?: string | null;
  fullName: string;
  token: string;
}

export function PrivateSocialAvatar({
  accountId,
  avatarReference,
  fullName,
  token,
}: PrivateSocialAvatarProps) {
  const url = usePrivateAvatar(
    accountId ? avatarReference : null,
    token,
    accountId,
  );

  return url ? (
    <img
      src={url}
      alt={fullName}
      className="h-full w-full object-cover"
    />
  ) : (
    <span aria-hidden="true">
      {getStudentInitials(fullName)}
    </span>
  );
}
