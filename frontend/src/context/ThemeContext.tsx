import { createContext, ReactNode, useContext, useEffect } from "react";

type Theme = "light";
interface ThemeCtx {
  theme: Theme;
  toggle: () => void;
}
const Ctx = createContext<ThemeCtx>({ theme: "light", toggle: () => {} });

export function ThemeProvider({ children }: { children: ReactNode }) {
  useEffect(() => {
    document.documentElement.classList.remove("dark");
    localStorage.setItem("pv-theme", "light");
  }, []);

  return (
    <Ctx.Provider value={{ theme: "light", toggle: () => {} }}>
      {children}
    </Ctx.Provider>
  );
}

export const useTheme = () => useContext(Ctx);
