
import { useEffect, useState } from "react";
import "./App.css";
import AuthDialog from "./components/AuthDialog";
import ChatContainer from "./ChatContainer";
import {
  ApiError,
  getCurrentUser,
  logout,
  type AuthUser,
} from "./service/api";

function App() {
  const [user, setUser] = useState<AuthUser | null>(null);
  const [isGuest, setIsGuest] = useState(false);
  const [isCheckingSession, setIsCheckingSession] = useState(true);
  const [authError, setAuthError] = useState("");

  const checkSession = async () => {
    setAuthError("");
    setIsCheckingSession(true);
    try {
      setUser(await getCurrentUser());
    } catch (error) {
      if (error instanceof ApiError && error.status === 401) {
        setUser(null);
      } else {
        setAuthError(
          error instanceof Error ? error.message : "Unable to connect to the API.",
        );
      }
    } finally {
      setIsCheckingSession(false);
    }
  };

  useEffect(() => {
    let isMounted = true;

    getCurrentUser()
      .then((authenticatedUser) => {
        if (isMounted) setUser(authenticatedUser);
      })
      .catch((error: unknown) => {
        if (!isMounted) return;
        if (error instanceof ApiError && error.status === 401) {
          setUser(null);
        } else {
          setAuthError(
            error instanceof Error
              ? error.message
              : "Unable to connect to the API.",
          );
        }
      })
      .finally(() => {
        if (isMounted) setIsCheckingSession(false);
      });

    return () => {
      isMounted = false;
    };
  }, []);

  const handleLogout = async () => {
    try {
      await logout();
      setUser(null);
      setIsGuest(false);
      setAuthError("");
    } catch (error) {
      setAuthError(
        error instanceof Error ? error.message : "Unable to sign out.",
      );
    }
  };

  const handleAuthenticated = (authenticatedUser: AuthUser) => {
    setUser(authenticatedUser);
    setIsGuest(false);
    setAuthError("");
  };

  if (isCheckingSession) {
    return (
      <div className="flex h-dvh items-center justify-center bg-[#fafafa] text-sm text-zinc-500 dark:bg-[#09090b]">
        Checking your session...
      </div>
    );
  }

  if (authError && !user) {
    return (
      <div className="flex h-dvh flex-col items-center justify-center gap-4 bg-[#fafafa] px-4 text-center dark:bg-[#09090b]">
        <p role="alert" className="text-sm text-red-600 dark:text-red-400">
          {authError}
        </p>
        <button
          onClick={() => void checkSession()}
          className="rounded-xl bg-zinc-900 px-4 py-2.5 text-sm font-medium text-white dark:bg-white dark:text-zinc-900"
        >
          Try again
        </button>
      </div>
    );
  }

  return (
    <>
      {user || isGuest ? (
        <ChatContainer
          user={user}
          isGuest={isGuest}
          onLogout={user ? handleLogout : undefined}
          onExitGuest={() => setIsGuest(false)}
        />
      ) : (
        <AuthDialog
          onAuthenticated={handleAuthenticated}
          onContinueAsGuest={() => setIsGuest(true)}
        />
      )}
      {authError && user && (
        <div
          role="alert"
          className="fixed bottom-4 right-4 z-[110] rounded-xl bg-red-600 px-4 py-3 text-sm text-white shadow-lg"
        >
          {authError}
        </div>
      )}
    </>
  );
}

export default App
