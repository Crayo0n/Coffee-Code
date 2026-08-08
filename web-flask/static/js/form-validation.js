document.addEventListener('DOMContentLoaded', () => {
  const controls = 'input, select, textarea';

  const validationMessage = (field) => {
    if (field.validity.customError) return field.validationMessage;
    if (field.validity.valueMissing) {
      if (field.tagName === 'SELECT') return 'Selecciona una opción para continuar.';
      if (field.type === 'email') return 'Escribe tu correo electrónico.';
      if (field.type === 'password') return 'Escribe la contraseña para continuar.';
      return 'Este dato es necesario para guardar.';
    }
    if (field.validity.typeMismatch && field.type === 'email') return 'Usa un correo válido, por ejemplo nombre@correo.com.';
    if (field.validity.tooShort) return `Usa al menos ${field.minLength} caracteres.`;
    if (field.validity.rangeUnderflow) return `El valor mínimo permitido es ${field.min}.`;
    if (field.validity.rangeOverflow) return `El valor máximo permitido es ${field.max}.`;
    if (field.validity.badInput) return 'Escribe un valor válido.';
    return 'Revisa este dato antes de continuar.';
  };

  const markInvalid = (field) => {
    if (!field?.matches?.(controls)) return;
    field.classList.add('is-invalid');
    field.setAttribute('aria-invalid', 'true');
    let message = field.parentElement?.querySelector(':scope > .field-error');
    if (!message && field.parentElement) {
      message = document.createElement('small');
      message.className = 'field-error';
      field.insertAdjacentElement('afterend', message);
    }
    if (message) message.textContent = validationMessage(field);
  };

  const clearInvalid = (field) => {
    if (!field?.matches?.(controls) || !field.validity.valid) return;
    field.classList.remove('is-invalid');
    field.removeAttribute('aria-invalid');
    field.parentElement?.querySelector(':scope > .field-error')?.remove();
  };

  document.querySelectorAll('form').forEach(form => {
    form.setAttribute('novalidate', 'novalidate');
    form.addEventListener('submit', event => {
      if (form.checkValidity()) return;
      event.preventDefault();
      event.stopImmediatePropagation();
      form.querySelectorAll(':invalid').forEach(markInvalid);
      const firstInvalid = form.querySelector(':invalid');
      firstInvalid?.focus({ preventScroll: true });
      firstInvalid?.scrollIntoView({ behavior: 'smooth', block: 'center' });
      if (typeof showToast === 'function') showToast('Revisa los campos marcados en rojo.', 'error');
    }, true);
  });

  document.addEventListener('invalid', event => {
    event.preventDefault();
    markInvalid(event.target);
  }, true);
  document.addEventListener('input', event => clearInvalid(event.target));
  document.addEventListener('change', event => clearInvalid(event.target));
});
