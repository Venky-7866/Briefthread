(() => {
  const gate = document.getElementById("authGate");
  const signIn = document.getElementById("clerkSignIn");
  const userButton = document.getElementById("clerkUserButton");
  const protectedSections = [...document.querySelectorAll("[data-auth-required]")];

  const showMessage = (message) => {
    const target = document.getElementById("authError");
    if (target) target.textContent = message;
  };

  function loadClerkFallback() {
    if (window.Clerk) return Promise.resolve();
    return new Promise((resolve, reject) => {
      const script = document.createElement("script");
      script.src = "https://unpkg.com/@clerk/clerk-js@5/dist/clerk.browser.js";
      script.crossOrigin = "anonymous";
      script.async = true;
      script.onload = () => window.Clerk ? resolve() : reject(new Error("Clerk SDK loaded but did not initialize."));
      script.onerror = () => reject(new Error("Could not load Clerk from the primary or backup CDN. Check the browser network connection or CDN access."));
      document.head.appendChild(script);
    });
  }

  async function start() {
    try {
      const configResponse = await fetch("/api/config", {cache:"no-store"});
      if (!configResponse.ok) throw new Error("Could not load sign-in configuration.");
      const config = await configResponse.json();
      if (!config.clerk_publishable_key) throw new Error("Clerk is not configured on the server yet.");
      if (!window.Clerk) await loadClerkFallback();
      if (!window.Clerk) throw new Error("The sign-in service did not load. Refresh the page to try again.");

      await window.Clerk.load({publishableKey: config.clerk_publishable_key});
      window.BriefThreadAuth = {
        getToken: async () => {
          const token = await window.Clerk.session?.getToken();
          if (!token) throw new Error("Please sign in again to continue.");
          return token;
        },
      };

      let signInMounted = false;
      let userButtonMounted = false;
      const update = ({user}) => {
        const signedIn = Boolean(user);
        gate.classList.toggle("hidden", signedIn);
        protectedSections.forEach(section => {
          section.classList.toggle("hidden", !signedIn);
        });

        if (signedIn) {
          if (!userButtonMounted) {
            window.Clerk.mountUserButton(userButton);
            userButtonMounted = true;
          }
          if (signInMounted) {
            window.Clerk.unmountSignIn(signIn);
            signInMounted = false;
          }
        } else {
          if (userButtonMounted) {
            window.Clerk.unmountUserButton(userButton);
            userButtonMounted = false;
          }
          if (!signInMounted) {
            window.Clerk.mountSignIn(signIn, {
              routing: "hash",
              signUpUrl: "#/sign-up",
            });
            signInMounted = true;
          }
        }
      };

      window.Clerk.addListener(update);
      update({user: window.Clerk.user});
    } catch (error) {
      showMessage(error.message || "Sign-in could not be initialized.");
    }
  }

  start();
})();
