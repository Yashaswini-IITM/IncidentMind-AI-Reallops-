import { createContext, useCallback, useContext, useState } from "react";
import { CheckCircle2, AlertCircle, Info } from "lucide-react";

const Ctx = createContext(null);
export const useToast = () => useContext(Ctx);

export function ToastProvider({ children }) {
  const [items, setItems] = useState([]);
  const push = useCallback((type, message) => {
    const id = Math.random();
    setItems((s) => [...s, { id, type, message }]);
    setTimeout(() => setItems((s) => s.filter((t) => t.id !== id)), 4000);
  }, []);
  const api = { success: (m) => push("success", m), error: (m) => push("error", m), info: (m) => push("info", m) };
  const icon = { success: <CheckCircle2 size={16} className="text-success" />, error: <AlertCircle size={16} className="text-danger" />, info: <Info size={16} className="text-accent" /> };
  return (
    <Ctx.Provider value={api}>
      {children}
      <div className="fixed bottom-4 right-4 z-[100] flex flex-col gap-2" role="status" aria-live="polite">
        {items.map((t) => (
          <div key={t.id} className="card flex items-center gap-2 px-4 py-3 text-sm shadow-xl">{icon[t.type]}{t.message}</div>
        ))}
      </div>
    </Ctx.Provider>
  );
}
