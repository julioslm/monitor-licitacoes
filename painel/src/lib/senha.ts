export const SENHA_MIN = 8;

/** Devolve a mensagem de erro, ou "" se a senha serve. */
export function validarSenha(s1: string, s2: string): string {
  if (s1.length < SENHA_MIN) return `A senha precisa de pelo menos ${SENHA_MIN} caracteres.`;
  if (s1 !== s2) return "As duas senhas não são iguais.";
  return "";
}

export function emailValido(email: string): boolean {
  return /^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email.trim());
}
