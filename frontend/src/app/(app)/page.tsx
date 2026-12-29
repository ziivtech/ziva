import { HudScreen } from "@/components/home/hud-screen";
import { SignedIn } from "@/lib/session";

/** Home is the command centre, full screen, outside the shell's sidebar. */
export default function HomePage() {
  return (
    <SignedIn>
      <HudScreen />
    </SignedIn>
  );
}
