# 0005: Frontend shell and sign-in page

- **Status:** accepted
- **Date:** 2026-12-29
- **Decided by:** CEO ("web first and mobile")

## Decision

- **Desktop first, fully usable on a phone.** From 768 px wide there is a fixed sidebar with the navigation, the signed-in email and Sign out. Below that, a compact top bar has a Menu button that opens the same navigation. Touch targets are at least 44 px high.
- **Client components call the backend under `/api`**, through `src/lib/api.ts`. Pages never talk to the backend server-side, so the session cookie stays between the browser and FastAPI.
- **Two layers of sign-in checking:**
  1. `src/proxy.ts` (Next.js 16's name for middleware) sends visitors with no session cookie straight to `/sign-in?next=…`. It only checks that the cookie exists.
  2. `SessionProvider` asks the backend `/api/auth/me`. If the session is not valid, it goes to sign-in, and the backend deletes the stale cookie, so the redirect cannot loop.
  3. The signed-in layout always renders the page (Next.js 16 must be able to render every segment, or it cannot check instant navigation). Each page wraps its content in `<SignedIn>`, which shows "Checking your session�" until the backend answers.
- Client code that reads the address (`usePathname`, `useParams`) sits inside `<Suspense>`, with a fallback that shows the same content without the address-dependent detail.
- **After sign-in, only in-app paths are followed** (`safeNextPath`), so a crafted link cannot send the CEO to another site.
- **Design tokens** live in `globals.css`: `background`, `panel`, `border`, `accent`, `text`, Montserrat. Components use these names, never raw colours. Shared pieces live in `src/components/ui.tsx`.
- Only screens that exist appear in the navigation. Approvals, Activity and Audit are added in their own build steps.

## Tests

- Vitest and Testing Library for components and helpers (`npm test`).
- Playwright for browser checks at desktop (1440×900) and phone (Pixel 7) size, against the running app (`npm run test:e2e`). They check redirects, layout per screen size and that nothing scrolls sideways. Login and session answers are faked inside the browser, so these tests never touch the real account or the audit log.

## Notes

- Node type definitions are pinned to Node 24, the version the app runs on.
- The Next.js development badge is hidden (`devIndicators: false`) because it covered the Sign out button. Errors still appear.
- In development the frontend runs on the host (`npm run dev`), not in Docker. On Windows, Docker Desktop does not reliably pass file changes into containers, and the Next.js docs (`guides/local-development.md`) recommend this. The Docker frontend service remains behind the `docker-frontend` profile.
