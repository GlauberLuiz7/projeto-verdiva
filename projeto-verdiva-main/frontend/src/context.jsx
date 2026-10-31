import { createContext, useContext } from 'react';

export const NavigationContext = createContext(() => {});
export const AuthContext = createContext({
  user: null,
  onLogout: () => {},
  onAuthenticated: () => {},
  refreshUser: async () => {},
  foto: null,
  setFoto: () => {},
});

export function useNavigation() {
  return useContext(NavigationContext);
}

export function useAuth() {
  return useContext(AuthContext);
}

export function Link({ to, children, className = '', ...props }) {
  const navigate = useNavigation();

  return (
    <a
      href={to}
      className={className}
      onClick={(event) => {
        if (event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
        event.preventDefault();
        navigate(to);
      }}
      {...props}
    >
      {children}
    </a>
  );
}
