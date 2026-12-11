(() => {
  const gate = document.getElementById("authGate");
  const signInContainer = document.getElementById("clerkSignIn");
  const userButton = document.getElementById("clerkUserButton");
  const authCardEyebrow = document.getElementById("authCardEyebrow");
  const authCardTitle = document.getElementById("authCardTitle");
  const authCardDescription = document.getElementById("authCardDescription");
  const authSwitchPrompt = document.getElementById("authSwitchPrompt");
  const authSwitchLink = document.getElementById("authSwitchLink");
  const protectedSections = [...document.querySelectorAll("[data-auth-required]")];

  const showMessage = (message) => {
    const target = document.getElementById("authError");
    if (target) target.textContent = message;
  };

  function clerkFrontendDomain(publishableKey) {
    const parts = publishableKey.split("_");
    if (parts.length < 3 || !["pk_test", "pk_live"].includes(parts.slice(0, 2).join("_"))) {
      throw new Error("The Clerk publishable key has an invalid format.");
    }
    const encoded = parts[2].replace(/-/g, "+").replace(/_/g, "/");
    let domain;
    try {
      domain = atob(encoded).replace(/\$$/, "");
    } catch {
      throw new Error("The Clerk publishable key could not be decoded.");
    }
    if (!/^[a-z0-9.-]+$/i.test(domain) || !domain.includes(".")) {
      throw new Error("The Clerk publishable key contains an invalid Frontend API domain.");
    }
    return domain;
  }

  function loadScript(src, attributes = {}) {
    return new Promise((resolve, reject) => {
      const script = document.createElement("script");
      script.src = src;
      script.async = true;
      script.crossOrigin = "anonymous";
      Object.entries(attributes).forEach(([name, value]) => script.setAttribute(name, value));
      script.onload = () => resolve();
      script.onerror = () => reject(new Error("Clerk could not load a required script from its Frontend API."));
      document.head.appendChild(script);
    });
  }

  const clerkAppearance = {
    theme: "simple",
    elements: {
      formButtonPrimary: "briefthread-clerk-primary",
    },
    variables: {
      colorPrimary: "#4b63e6",
      colorForeground: "#172235",
      colorBackground: "#ffffff",
      colorInput: "#fbfcff",
      colorInputForeground: "#172235",
      colorBorder: "#e5eaf2",
      colorMutedForeground: "#68758a",
      borderRadius: "12px",
      fontFamily: "DM Sans, system-ui, sans-serif",
      fontFamilyButtons: "DM Sans, system-ui, sans-serif",
    },
    options: {
      elevation: "flush",
      unsafe_disableDevelopmentModeWarnings: true,
    },
  };

  async function loadClerk(publishableKey) {
    const domain = clerkFrontendDomain(publishableKey);
    const base = `https://${domain}/npm`;

    await loadScript(`${base}/@clerk/ui@1/dist/ui.browser.js`);
    await loadScript(`${base}/@clerk/clerk-js@6/dist/clerk.browser.js`, {
      "data-clerk-publishable-key": publishableKey,
    });

    if (!window.Clerk) {
      throw new Error("Clerk's SDK script loaded but did not create the Clerk instance. Check the Frontend API domain and publishable key.");
    }
    if (!window.__internal_ClerkUICtor) {
      throw new Error("Clerk's UI bundle loaded but did not register its UI components.");
    }

    await window.Clerk.load({
      ui: { ClerkUI: window.__internal_ClerkUICtor },
      appearance: clerkAppearance,
    });
  }

  let mountedAuthMode = null;
  let pendingAuthMode = null;
  let authMountToken = 0;
  let userButtonMounted = false;

  function unmountAuthComponent() {
    if (!window.Clerk || !mountedAuthMode) return;
    if (mountedAuthMode === "sign-in") {
      window.Clerk.unmountSignIn(signInContainer);
    } else if (mountedAuthMode === "sign-up") {
      window.Clerk.unmountSignUp(signInContainer);
    }
    mountedAuthMode = null;
  }

  function currentAuthMode() {
    return /^#\\/sign-up(?:[/?]|$)/.test(window.location.hash) ? "sign-up" : "sign-in";
  }

  function renderAuthComponent() {
    const mode = currentAuthMode();
    authSwitchPrompt.textContent = mode === "sign-up" ? "Already have an account?" : "New to BriefThread?";
    authSwitchLink.textContent = mode === "sign-up" ? "Sign in" : "Create an account";
    authSwitchLink.href = mode === "sign-up" ? "#/sign-in" : "#/sign-up";
    if (mountedAuthMode === mode || pendingAuthMode === mode) return;

    const token = ++authMountToken;
    pendingAuthMode = mode;
    unmountAuthComponent();
    signInContainer.replaceChildren();

    // Mount on the next paint after Clerk has fully removed the previous form.
    // The app-owned switch handles navigation, so Clerk's hosted-page URLs are not needed.
    window.requestAnimationFrame(() => {
      if (token !== authMountToken || currentAuthMode() !== mode) {
        if (pendingAuthMode === mode) pendingAuthMode = null;
        return;
      }
      try {
        if (mode === "sign-up") {
          authCardEyebrow.textContent = "GET STARTED";
          authCardTitle.textContent = "Create your account";
          authCardDescription.textContent = "Set up your BriefThread workspace and keep every project decision clear.";
          window.Clerk.mountSignUp(signInContainer, { routing: "hash", appearance: clerkAppearance });
        } else {
          authCardEyebrow.textContent = "YOUR WORKSPACE";
          authCardTitle.textContent = "Welcome back";
          authCardDescription.textContent = "Sign in to manage your projects and review client decisions.";
          window.Clerk.mountSignIn(signInContainer, { routing: "hash", appearance: clerkAppearance });
        }
        mountedAuthMode = mode;
      } catch (error) {
        console.error("BriefThread auth form failed to mount:", error);
        showMessage(error.message || "The account form could not be displayed. Please refresh and try again.");
      } finally {
        if (pendingAuthMode === mode) pendingAuthMode = null;
      }
    });
  }

  async function start() {
    try {
      const configResponse = await fetch("/api/config", {cache:"no-store"});
      if (!configResponse.ok) throw new Error("Could not load sign-in configuration.");
      const config = await configResponse.json();
      if (!config.clerk_publishable_key) throw new Error("Clerk is not configured on the server yet.");

      await loadClerk(config.clerk_publishable_key);

      window.BriefThreadAuth = {
        getToken: async () => {
          const token = await window.Clerk.session?.getToken();
          if (!token) throw new Error("Please sign in again to continue.");
          return token;
        },
      };

      const update = ({user}) => {
        const signedIn = Boolean(user);
        gate.classList.toggle("hidden", signedIn);
        protectedSections.forEach(section => {
          section.classList.toggle("hidden", !signedIn);
        });

        if (signedIn) {
          unmountAuthComponent();
          if (!userButtonMounted) {
            window.Clerk.mountUserButton(userButton);
            userButtonMounted = true;
          }
        } else {
          if (userButtonMounted) {
            window.Clerk.unmountUserButton(userButton);
            userButtonMounted = false;
          }
          renderAuthComponent();
        }
      };

      window.Clerk.addListener(update);
      window.addEventListener("hashchange", () => {
        if (!window.Clerk.user) renderAuthComponent();
      });
      authSwitchLink.addEventListener("click", (event) => {
        event.preventDefault();
        const nextHash = currentAuthMode() === "sign-up" ? "#/sign-in" : "#/sign-up";
        if (window.location.hash === nextHash) renderAuthComponent();
        else window.location.hash = nextHash;
      });
      update({user: window.Clerk.user});
    } catch (error) {
      console.error("BriefThread Clerk initialization failed:", error);
      showMessage(error.message || "Sign-in could not be initialized.");
    }
  }

  start();
})();
