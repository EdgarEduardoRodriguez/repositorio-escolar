// Mensajes inmediatos del formulario. Flask vuelve a validar la solicitud.
export function validateField(field, value, password, registration, emailInvalid = false) {
  if (!value.trim()) return "Completa este campo.";
  if (field === "email" && emailInvalid) return "Escribe un correo electrónico válido.";
  const limit = field === "email" ? 254 : ["first-name", "last-name"].includes(field) ? 80 : 0;
  if (limit && value.length > limit) return `Usa un máximo de ${limit} caracteres.`;
  if (registration && field === "password" && value.length < 8) return "Usa al menos 8 caracteres.";
  if (field === "confirm-password" && value !== password) return "Las contraseñas no coinciden.";
  return "";
}
