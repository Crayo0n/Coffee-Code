document.addEventListener("DOMContentLoaded", () => {
  // Mostrar fecha actual formateada
  const dateOptions = { weekday: 'long', year: 'numeric', month: 'long', day: 'numeric' };
  const today = new Date();
  const dateElement = document.getElementById("currentDateStr");
  if (dateElement) {
    dateElement.innerText = today.toLocaleDateString('es-ES', dateOptions);
  }

  const sidebar = document.getElementById('appSidebar');
  const sidebarToggle = document.getElementById('sidebarToggle');
  const sidebarClose = document.getElementById('sidebarClose');
  const sidebarOverlay = document.getElementById('sidebarOverlay');
  const sidebarCollapse = document.getElementById('sidebarCollapse');
  const setSidebar = (open) => {
    if (!sidebar) return;
    sidebar.classList.toggle('is-open', open);
    sidebarOverlay?.classList.toggle('is-visible', open);
    document.body.classList.toggle('sidebar-open', open);
    sidebarToggle?.setAttribute('aria-expanded', String(open));
    sidebarOverlay?.setAttribute('aria-hidden', String(!open));
  };
  sidebarToggle?.addEventListener('click', () => setSidebar(!sidebar.classList.contains('is-open')));
  sidebarClose?.addEventListener('click', () => setSidebar(false));
  sidebarOverlay?.addEventListener('click', () => setSidebar(false));
  const setCollapsed = (collapsed) => {
    document.body.classList.toggle('sidebar-collapsed', collapsed);
    sidebarCollapse?.setAttribute('aria-pressed', String(collapsed));
    sidebarCollapse?.setAttribute('aria-label', collapsed ? 'Expandir menú' : 'Contraer menú');
  };
  const persistedCollapsed = document.body.classList.contains('sidebar-collapsed');
  setCollapsed(persistedCollapsed);
  sidebarCollapse?.addEventListener('click', () => {
    const collapsed = !document.body.classList.contains('sidebar-collapsed');
    setCollapsed(collapsed);
    document.cookie = `sidebar_collapsed=${collapsed ? '1' : '0'}; Path=/; Max-Age=31536000; SameSite=Lax`;
  });
  sidebar?.querySelectorAll('a').forEach(link => link.addEventListener('click', () => {
    if (window.innerWidth <= 1100) setSidebar(false);
  }));
  document.addEventListener('keydown', event => {
    if (event.key === 'Escape') setSidebar(false);
  });
  window.addEventListener('resize', () => {
    if (window.innerWidth <= 1100) setSidebar(false);
    else setCollapsed(document.cookie.split('; ').includes('sidebar_collapsed=1'));
  });

  initializeUsersTable();
  initializeCoffeeCalendars();
  initializeEnhancedSelects();
});


const coffeeCalendarState = {
  input: null,
  popover: null,
  viewDate: null,
};

function parseCoffeeDate(value) {
  const match = /^(\d{4})-(\d{2})-(\d{2})$/.exec(String(value || ''));
  if (!match) return null;
  const date = new Date(Number(match[1]), Number(match[2]) - 1, Number(match[3]), 12);
  if (
    date.getFullYear() !== Number(match[1])
    || date.getMonth() !== Number(match[2]) - 1
    || date.getDate() !== Number(match[3])
  ) return null;
  return date;
}

function formatCoffeeDate(date) {
  const year = date.getFullYear();
  const month = String(date.getMonth() + 1).padStart(2, '0');
  const day = String(date.getDate()).padStart(2, '0');
  return `${year}-${month}-${day}`;
}

function coffeeDateIsDisabled(date, input = coffeeCalendarState.input) {
  if (!input) return false;
  const minInput = input.dataset.minDateInput
    ? document.getElementById(input.dataset.minDateInput)
    : null;
  const maxInput = input.dataset.maxDateInput
    ? document.getElementById(input.dataset.maxDateInput)
    : null;
  const minDate = parseCoffeeDate(minInput?.value);
  const maxDate = parseCoffeeDate(maxInput?.value);
  return Boolean((minDate && date < minDate) || (maxDate && date > maxDate));
}

function setCoffeeCalendarValue(date) {
  const input = coffeeCalendarState.input;
  if (!input || (date && coffeeDateIsDisabled(date, input))) return false;
  input.value = date ? formatCoffeeDate(date) : '';
  input.dispatchEvent(new Event('input', { bubbles: true }));
  input.dispatchEvent(new Event('change', { bubbles: true }));
  closeCoffeeCalendar();
  return true;
}

function renderCoffeeCalendar() {
  const { popover, input } = coffeeCalendarState;
  if (!popover || !input || !coffeeCalendarState.viewDate) return;

  const view = coffeeCalendarState.viewDate;
  const year = view.getFullYear();
  const month = view.getMonth();
  const selectedIso = input.value;
  const todayIso = formatCoffeeDate(new Date());
  const firstDay = new Date(year, month, 1, 12);
  const mondayOffset = (firstDay.getDay() + 6) % 7;
  const gridStart = new Date(year, month, 1 - mondayOffset, 12);
  const monthTitle = view.toLocaleDateString('es-MX', { month: 'long', year: 'numeric' });

  popover.querySelector('.coffee-calendar-title').textContent = monthTitle;
  const grid = popover.querySelector('.coffee-calendar-grid');
  const days = [];
  for (let index = 0; index < 42; index += 1) {
    const date = new Date(gridStart);
    date.setDate(gridStart.getDate() + index);
    const iso = formatCoffeeDate(date);
    const outside = date.getMonth() !== month;
    const disabled = coffeeDateIsDisabled(date, input);
    const classes = [
      'coffee-calendar-day',
      outside ? 'is-outside' : '',
      iso === todayIso ? 'is-today' : '',
      iso === selectedIso ? 'is-selected' : '',
    ].filter(Boolean).join(' ');
    const label = date.toLocaleDateString('es-MX', {
      weekday: 'long',
      day: 'numeric',
      month: 'long',
      year: 'numeric',
    });
    days.push(`<button type="button" class="${classes}" data-calendar-date="${iso}" aria-label="${label}" aria-pressed="${iso === selectedIso}" ${disabled ? 'disabled' : ''}>${date.getDate()}</button>`);
  }
  grid.innerHTML = days.join('');
}

function positionCoffeeCalendar() {
  const { input, popover } = coffeeCalendarState;
  if (!input || !popover || popover.hidden) return;
  const inputRect = input.closest('.date-input-wrap')?.getBoundingClientRect() || input.getBoundingClientRect();
  const calendarRect = popover.getBoundingClientRect();
  const gap = 8;
  const viewportPadding = 12;
  const spaceBelow = window.innerHeight - inputRect.bottom - viewportPadding;
  const spaceAbove = inputRect.top - viewportPadding;
  const openAbove = spaceBelow < calendarRect.height && spaceAbove > spaceBelow;
  const top = openAbove
    ? Math.max(viewportPadding, inputRect.top - calendarRect.height - gap)
    : Math.min(window.innerHeight - calendarRect.height - viewportPadding, inputRect.bottom + gap);
  const left = Math.min(
    window.innerWidth - calendarRect.width - viewportPadding,
    Math.max(viewportPadding, inputRect.left),
  );
  popover.style.top = `${Math.max(viewportPadding, top)}px`;
  popover.style.left = `${left}px`;
  popover.style.transformOrigin = openAbove ? 'bottom center' : 'top center';
}

function openCoffeeCalendar(input) {
  const popover = coffeeCalendarState.popover;
  if (!popover) return;
  coffeeCalendarState.input?.setAttribute('aria-expanded', 'false');
  coffeeCalendarState.input = input;
  const selected = parseCoffeeDate(input.value);
  coffeeCalendarState.viewDate = selected || new Date();
  coffeeCalendarState.viewDate.setDate(1);
  renderCoffeeCalendar();
  popover.hidden = false;
  input.setAttribute('aria-expanded', 'true');
  positionCoffeeCalendar();
}

function closeCoffeeCalendar() {
  const { input, popover } = coffeeCalendarState;
  if (input) input.setAttribute('aria-expanded', 'false');
  if (popover) popover.hidden = true;
  coffeeCalendarState.input = null;
}

function initializeCoffeeCalendars() {
  const inputs = Array.from(document.querySelectorAll('[data-coffee-calendar]'));
  if (!inputs.length || coffeeCalendarState.popover) return;

  const popover = document.createElement('div');
  popover.className = 'coffee-calendar-popover';
  popover.id = 'coffeeCalendarPopover';
  popover.hidden = true;
  popover.setAttribute('role', 'dialog');
  popover.setAttribute('aria-label', 'Seleccionar fecha');
  popover.innerHTML = `
    <div class="coffee-calendar-brand">
      <span class="coffee-calendar-brand-icon"><i class="far fa-calendar-check" aria-hidden="true"></i></span>
      <span class="coffee-calendar-brand-copy"><strong>Selecciona una fecha</strong><small>Calendario Coffee-Code</small></span>
    </div>
    <div class="coffee-calendar-header">
      <button type="button" class="coffee-calendar-nav" data-calendar-action="previous" aria-label="Mes anterior"><i class="fas fa-chevron-left" aria-hidden="true"></i></button>
      <div class="coffee-calendar-title" aria-live="polite"></div>
      <button type="button" class="coffee-calendar-nav" data-calendar-action="next" aria-label="Mes siguiente"><i class="fas fa-chevron-right" aria-hidden="true"></i></button>
    </div>
    <div class="coffee-calendar-weekdays" aria-hidden="true"><span>Lun</span><span>Mar</span><span>Mié</span><span>Jue</span><span>Vie</span><span>Sáb</span><span>Dom</span></div>
    <div class="coffee-calendar-grid"></div>
    <div class="coffee-calendar-footer">
      <button type="button" class="coffee-calendar-action is-clear" data-calendar-action="clear"><i class="fas fa-eraser" aria-hidden="true"></i> Limpiar</button>
      <button type="button" class="coffee-calendar-action" data-calendar-action="today"><i class="far fa-calendar-check" aria-hidden="true"></i> Hoy</button>
    </div>`;
  document.body.appendChild(popover);
  coffeeCalendarState.popover = popover;

  inputs.forEach(input => {
    input.readOnly = true;
    input.autocomplete = 'off';
    input.setAttribute('aria-controls', popover.id);
    input.setAttribute('aria-expanded', 'false');
    input.addEventListener('click', () => openCoffeeCalendar(input));
    input.addEventListener('focus', () => openCoffeeCalendar(input));
    input.addEventListener('keydown', event => {
      if (['Enter', ' ', 'ArrowDown'].includes(event.key)) {
        event.preventDefault();
        openCoffeeCalendar(input);
      }
    });
  });

  popover.addEventListener('click', event => {
    const dayButton = event.target.closest('[data-calendar-date]');
    if (dayButton) {
      setCoffeeCalendarValue(parseCoffeeDate(dayButton.dataset.calendarDate));
      return;
    }
    const action = event.target.closest('[data-calendar-action]')?.dataset.calendarAction;
    if (!action) return;
    if (action === 'previous' || action === 'next') {
      coffeeCalendarState.viewDate.setMonth(
        coffeeCalendarState.viewDate.getMonth() + (action === 'next' ? 1 : -1),
      );
      renderCoffeeCalendar();
      return;
    }
    if (action === 'clear') setCoffeeCalendarValue(null);
    if (action === 'today') {
      const today = new Date();
      if (!setCoffeeCalendarValue(today)) {
        showToast('La fecha de hoy queda fuera del periodo permitido.', 'error');
      }
    }
  });

  document.addEventListener('pointerdown', event => {
    if (popover.hidden) return;
    if (popover.contains(event.target) || event.target.closest('[data-coffee-calendar]')) return;
    closeCoffeeCalendar();
  });
  document.addEventListener('keydown', event => {
    if (event.key === 'Escape' && !popover.hidden) closeCoffeeCalendar();
  });
  window.addEventListener('resize', positionCoffeeCalendar);
  window.addEventListener('scroll', event => {
    if (!popover.hidden && !popover.contains(event.target)) positionCoffeeCalendar();
  }, true);
}


function updateEnhancedSelectSpace(select, allowReposition = false) {
  if (!select) return;
  let rect = select.getBoundingClientRect();
  let availableBelow = window.innerHeight - rect.bottom - 16;
  if (allowReposition && availableBelow < 160) {
    select.scrollIntoView({ block: 'center', inline: 'nearest', behavior: 'auto' });
    rect = select.getBoundingClientRect();
    availableBelow = window.innerHeight - rect.bottom - 16;
  }
  const pickerHeight = Math.max(96, Math.min(340, availableBelow));
  select.style.setProperty('--select-picker-max-height', `${pickerHeight}px`);
}

function initializeEnhancedSelects() {
  const selects = Array.from(document.querySelectorAll('.admin-body select'));
  if (!selects.length) return;
  selects.forEach(select => {
    select.addEventListener('pointerdown', () => updateEnhancedSelectSpace(select, true));
    select.addEventListener('focus', () => updateEnhancedSelectSpace(select));
    select.addEventListener('keydown', event => {
      if (['Enter', ' ', 'ArrowDown'].includes(event.key)) {
        updateEnhancedSelectSpace(select, true);
      }
    });
  });
  window.addEventListener('resize', () => selects.forEach(select => updateEnhancedSelectSpace(select)));
  window.addEventListener('scroll', () => {
    if (!window.CSS?.supports?.('selector(select:open)')) return;
    document.querySelectorAll('.admin-body select:open').forEach(select => updateEnhancedSelectSpace(select));
  }, true);
}



// Filtros y paginación de colaboradores en personal.html.
const usersTableState = {
  role: 'ALL',
  page: 1,
  pageSize: 5,
  totalPages: 0,
};

function normalizeUserSearch(value) {
  return String(value || '')
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
    .toLowerCase()
    .trim();
}

function getUserTableRows() {
  return Array.from(document.querySelectorAll('#usersTableBody [data-user-row]'));
}

function initializeUsersTable() {
  const rows = getUserTableRows();
  if (!document.getElementById('usersTable')) return;

  const roleCounts = rows.reduce((counts, row) => {
    const role = row.dataset.role || '';
    counts[role] = (counts[role] || 0) + 1;
    return counts;
  }, {});
  document.querySelectorAll('[data-role-count]').forEach(counter => {
    const role = counter.dataset.roleCount;
    counter.textContent = role === 'ALL' ? rows.length : (roleCounts[role] || 0);
  });
  filterUsersTable(false);
}

function setUserRoleFilter(role) {
  usersTableState.role = role;
  usersTableState.page = 1;
  document.querySelectorAll('[data-role-filter]').forEach(button => {
    const active = button.dataset.roleFilter === role;
    button.classList.toggle('active', active);
    button.setAttribute('aria-pressed', String(active));
  });
  filterUsersTable(false);
}

function changeUsersPage(offset) {
  const nextPage = usersTableState.page + offset;
  if (nextPage < 1 || nextPage > usersTableState.totalPages) return;
  usersTableState.page = nextPage;
  filterUsersTable(false);
  document.getElementById('usersTable')?.scrollIntoView({ behavior: 'smooth', block: 'start' });
}

function getUserPaginationItems(currentPage, totalPages) {
  if (totalPages <= 5) return Array.from({ length: totalPages }, (_, index) => index + 1);
  const pages = new Set([1, totalPages, currentPage - 1, currentPage, currentPage + 1]);
  const validPages = Array.from(pages)
    .filter(page => page >= 1 && page <= totalPages)
    .sort((a, b) => a - b);
  const items = [];
  validPages.forEach((page, index) => {
    if (index && page - validPages[index - 1] > 1) items.push('ellipsis');
    items.push(page);
  });
  return items;
}

function renderUsersPagination(totalMatches) {
  const summary = document.getElementById('usersPaginationSummary');
  const pagesContainer = document.getElementById('usersPaginationPages');
  const previousButton = document.getElementById('usersPreviousPage');
  const nextButton = document.getElementById('usersNextPage');
  if (!summary || !pagesContainer || !previousButton || !nextButton) return;

  const first = totalMatches ? ((usersTableState.page - 1) * usersTableState.pageSize) + 1 : 0;
  const last = Math.min(usersTableState.page * usersTableState.pageSize, totalMatches);
  summary.textContent = totalMatches
    ? `Mostrando ${first}–${last} de ${totalMatches} colaboradores`
    : 'Mostrando 0 colaboradores';

  previousButton.disabled = usersTableState.page <= 1 || totalMatches === 0;
  nextButton.disabled = usersTableState.page >= usersTableState.totalPages || totalMatches === 0;
  pagesContainer.replaceChildren();

  getUserPaginationItems(usersTableState.page, usersTableState.totalPages).forEach(item => {
    if (item === 'ellipsis') {
      const ellipsis = document.createElement('span');
      ellipsis.className = 'personnel-pagination-ellipsis';
      ellipsis.textContent = '…';
      pagesContainer.appendChild(ellipsis);
      return;
    }
    const button = document.createElement('button');
    button.type = 'button';
    button.textContent = item;
    button.className = item === usersTableState.page ? 'active' : '';
    button.setAttribute('aria-label', `Ir a la página ${item}`);
    button.setAttribute('aria-current', item === usersTableState.page ? 'page' : 'false');
    button.addEventListener('click', () => {
      usersTableState.page = item;
      filterUsersTable(false);
    });
    pagesContainer.appendChild(button);
  });
}

function filterUsersTable(resetPage = false) {
  const rows = getUserTableRows();
  if (!rows.length && !document.getElementById('usersEmptyState')) return;
  if (resetPage) usersTableState.page = 1;

  const search = normalizeUserSearch(document.getElementById('userInputSearch')?.value);
  const matchingRows = rows.filter(row => {
    const name = normalizeUserSearch(row.dataset.name);
    const email = normalizeUserSearch(row.dataset.email);
    const roleMatches = usersTableState.role === 'ALL' || row.dataset.role === usersTableState.role;
    return roleMatches && (!search || name.includes(search) || email.includes(search));
  });

  usersTableState.totalPages = Math.ceil(matchingRows.length / usersTableState.pageSize);
  usersTableState.page = Math.min(
    Math.max(usersTableState.page, 1),
    Math.max(usersTableState.totalPages, 1),
  );

  rows.forEach(row => { row.hidden = true; });
  const start = (usersTableState.page - 1) * usersTableState.pageSize;
  matchingRows.slice(start, start + usersTableState.pageSize).forEach(row => {
    row.hidden = false;
  });

  const emptyState = document.getElementById('usersEmptyState');
  if (emptyState) emptyState.hidden = matchingRows.length !== 0;
  renderUsersPagination(matchingRows.length);
}

// Filtrar catálogo en inventario.html
function filterProductsTable() {
  const search = document.getElementById("productInputSearch")?.value.toLowerCase() || "";
  const categoryId = document.getElementById("productCategoryFilter")?.value || "ALL";
  
  const rows = document.querySelectorAll("#productsTable tbody tr");
  rows.forEach(row => {
    if (row.cells.length < 2) return;
    
    const nameText = row.cells[1]?.textContent.toLowerCase() || "";
    const categoryBadge = row.querySelector(".badge")?.textContent.trim() || "";
    
    // Obtener el ID de la categoría (asociado en los selectores de Flask)
    // Para simplificar, buscamos correspondencias parciales o mapeo en select
    const selectEl = document.getElementById("productCategoryFilter");
    const selectedText = selectEl ? selectEl.options[selectEl.selectedIndex].text : "Todas las Categorías";
    
    let show = true;
    if (search && !nameText.includes(search)) show = false;
    if (categoryId !== "ALL" && categoryBadge !== selectedText) show = false;
    
    row.style.display = show ? "" : "none";
  });
}

// Filtrar productos en estadisticas.html
function filterStatsProducts() {
  const search = document.getElementById("statsProductSearch")?.value.toLowerCase() || "";
  const rows = document.querySelectorAll("#statsProductsTable tbody tr");
  
  rows.forEach(row => {
    const name = row.dataset.name || "";
    const show = name.includes(search);
    row.style.display = show ? "" : "none";
  });
}


// Modal de Colaboradores
function setPrimaryAdminEditMode(isPrimaryAdmin) {
  const identitySection = document.getElementById('userIdentitySection');
  const assignmentFields = document.getElementById('userAssignmentFields');
  const accessSection = document.getElementById('userAccessSection');
  const roleGroup = document.getElementById('userRoleGroup');
  const shiftGroup = document.getElementById('userShiftGroup');
  const notice = document.getElementById('primaryAdminNotice');
  const protectedFieldIds = [
    'newUserName',
    'newUserEmail',
    'newUserRole',
    'newUserPhotoFile',
    'newUserPhotoData',
  ];

  if (identitySection) identitySection.hidden = isPrimaryAdmin;
  if (assignmentFields) {
    assignmentFields.hidden = false;
    assignmentFields.classList.toggle('primary-admin-shift-mode', isPrimaryAdmin);
  }
  if (roleGroup) roleGroup.hidden = isPrimaryAdmin;
  if (shiftGroup) shiftGroup.hidden = false;
  if (notice) notice.hidden = !isPrimaryAdmin;
  accessSection?.classList.toggle('primary-admin-security-mode', isPrimaryAdmin);
  protectedFieldIds.forEach(id => {
    const field = document.getElementById(id);
    if (field) field.disabled = isPrimaryAdmin;
  });
}

function syncUserPasswordConfirmation() {
  const form = document.getElementById('userRegisterForm');
  const passwordInput = document.getElementById('newUserPassword');
  const confirmationInput = document.getElementById('newUserPasswordConfirmation');
  if (!form || !passwordInput || !confirmationInput) return;

  const passwordIsRequired = form.dataset.passwordRequired === 'true';
  confirmationInput.required = passwordIsRequired || Boolean(passwordInput.value || confirmationInput.value);
  const mismatch = confirmationInput.required && passwordInput.value !== confirmationInput.value;
  confirmationInput.setCustomValidity(mismatch ? 'Las contraseñas no coinciden.' : '');
}

function openUserModal() {
  const overlay = document.getElementById('userModalOverlay');
  const form = document.getElementById('userRegisterForm');
  const passwordInput = document.getElementById('newUserPassword');
  const confirmationInput = document.getElementById('newUserPasswordConfirmation');
  if (!form) return;

  setPrimaryAdminEditMode(false);
  form.action = '/personal/crear';
  form.dataset.passwordRequired = 'true';
  form.reset();
  document.getElementById('editUserId').value = '';
  document.getElementById('modalUserTitleText').innerText = 'Agregar colaborador';
  document.getElementById('modalUserModeText').innerText = 'Nuevo colaborador';
  document.getElementById('modalUserDescription').innerText = 'Crea su identidad, puesto y acceso al sistema.';
  document.getElementById('userSubmitText').innerText = 'Guardar colaborador';
  document.getElementById('userPasswordLabel').innerText = 'Contraseña inicial';
  document.getElementById('userPasswordHelp').innerText = 'La usará para iniciar sesión; podrá cambiarla después desde su perfil.';
  document.getElementById('userPasswordConfirmationLabel').innerText = 'Confirmar contraseña';
  if (passwordInput) passwordInput.required = true;
  if (confirmationInput) confirmationInput.required = true;

  const preview = document.getElementById('userPhotoPreview');
  const placeholder = document.getElementById('userPhotoPlaceholder');
  if (preview) preview.style.backgroundImage = '';
  if (placeholder) {
    placeholder.style.display = '';
    placeholder.innerText = 'CC';
  }
  document.getElementById('newUserPhotoData').value = '';
  syncUserPasswordConfirmation();
  overlay?.classList.add('active');
}

function openEditUserModal(id, name, email, role, shift, photo, isPrimaryAdmin = false) {
  const overlay = document.getElementById('userModalOverlay');
  const form = document.getElementById('userRegisterForm');
  const passwordInput = document.getElementById('newUserPassword');
  const confirmationInput = document.getElementById('newUserPasswordConfirmation');
  if (!form) return;

  const primaryAdmin = Boolean(isPrimaryAdmin) || String(email).toLowerCase() === 'mau@coffeecode.com';
  setPrimaryAdminEditMode(primaryAdmin);
  form.action = `/personal/editar/${id}`;
  form.dataset.passwordRequired = 'false';
  document.getElementById('editUserId').value = id;
  document.getElementById('modalUserTitleText').innerText = primaryAdmin
    ? 'Editar administrador principal'
    : 'Editar colaborador';
  document.getElementById('modalUserModeText').innerText = primaryAdmin
    ? 'Cuenta protegida'
    : 'Edición de colaborador';
  document.getElementById('modalUserDescription').innerText = primaryAdmin
    ? 'Actualiza tu turno o cambia tu contraseña; los demás datos permanecen protegidos.'
    : `Actualiza la información y los permisos de ${name}.`;
  document.getElementById('userSubmitText').innerText = primaryAdmin
    ? 'Guardar cambios'
    : 'Actualizar colaborador';
  document.getElementById('userPasswordLabel').innerText = primaryAdmin
    ? 'Nueva contraseña'
    : 'Nueva contraseña (opcional)';
  document.getElementById('userPasswordHelp').innerText = primaryAdmin
    ? 'Déjala vacía si únicamente deseas cambiar tu turno.'
    : 'Déjala vacía para conservar la contraseña actual.';
  document.getElementById('userPasswordConfirmationLabel').innerText = primaryAdmin
    ? 'Confirmar nueva contraseña'
    : 'Confirmar nueva contraseña (opcional)';

  document.getElementById('newUserName').value = name;
  document.getElementById('newUserEmail').value = email;
  document.getElementById('newUserRole').value = role;
  document.getElementById('newUserShift').value = shift;
  if (passwordInput) {
    passwordInput.value = '';
    passwordInput.required = false;
  }
  if (confirmationInput) {
    confirmationInput.value = '';
    confirmationInput.required = false;
    confirmationInput.setCustomValidity('');
  }

  const preview = document.getElementById('userPhotoPreview');
  const placeholder = document.getElementById('userPhotoPlaceholder');
  const photoInput = document.getElementById('newUserPhotoData');
  if (photo && photo.trim() !== '') {
    if (preview) preview.style.backgroundImage = `url('${photo}')`;
    if (placeholder) placeholder.style.display = 'none';
    if (photoInput) photoInput.value = photo;
  } else {
    if (preview) preview.style.backgroundImage = '';
    if (placeholder) {
      placeholder.style.display = '';
      placeholder.innerText = name.substring(0, 2).toUpperCase();
    }
    if (photoInput) photoInput.value = '';
  }

  syncUserPasswordConfirmation();
  overlay?.classList.add('active');
}

function closeUserModal() {
  document.getElementById('userModalOverlay')?.classList.remove('active');
  const form = document.getElementById('userRegisterForm');
  form?.reset();
  setPrimaryAdminEditMode(false);
}

function previewUserPhoto(event) {
  const file = event.target.files?.[0];
  if (!file) return;

  const extension = file.name.toLowerCase().split('.').pop();
  const supportedTypes = ['image/jpeg', 'image/png', 'image/webp', 'image/gif'];
  const supportedExtensions = ['jpg', 'jpeg', 'png', 'webp', 'gif'];
  if (!supportedTypes.includes(file.type) && !supportedExtensions.includes(extension)) {
    showToast('Selecciona una imagen JPG, PNG, WebP o GIF válida.', 'error');
    event.target.value = '';
    return;
  }
  if (file.size > 4 * 1024 * 1024) {
    showToast('La foto o GIF no puede superar 4 MB.', 'error');
    event.target.value = '';
    return;
  }

  const MAX_SIZE = 300; 
  const QUALITY = 0.75;   

  const renderUserPhoto = dataUrl => {
    const preview = document.getElementById('userPhotoPreview');
    const placeholder = document.getElementById('userPhotoPlaceholder');
    const hiddenInput = document.getElementById('newUserPhotoData');
    if (preview) {
      preview.style.backgroundImage = `url('${dataUrl}')`;
      preview.style.backgroundSize = 'cover';
      preview.style.backgroundPosition = 'center';
    }
    if (placeholder) placeholder.style.display = 'none';
    if (hiddenInput) hiddenInput.value = dataUrl;
  };

  const reader = new FileReader();
  reader.onload = function(e) {
    if (file.type === 'image/gif' || extension === 'gif') {
      let dataUrl = e.target.result;
      if (!dataUrl.startsWith('data:image/gif;')) {
        dataUrl = dataUrl.replace(/^data:[^;]+;/, 'data:image/gif;');
      }
      renderUserPhoto(dataUrl);
      return;
    }
    const img = new Image();
    img.onload = function() {
      // Calculate scaled dimensions keeping aspect ratio
      let w = img.width, h = img.height;
      if (w > h && w > MAX_SIZE) { h = Math.round(h * MAX_SIZE / w); w = MAX_SIZE; }
      else if (h > MAX_SIZE) { w = Math.round(w * MAX_SIZE / h); h = MAX_SIZE; }

      const canvas = document.createElement("canvas");
      canvas.width = w;
      canvas.height = h;
      const ctx = canvas.getContext("2d");
      ctx.drawImage(img, 0, 0, w, h);

      const dataUrl = canvas.toDataURL("image/jpeg", QUALITY);

      renderUserPhoto(dataUrl);
    };
    img.onerror = () => showToast('No se pudo procesar la imagen.', 'error');
    img.src = e.target.result;
  };
  reader.readAsDataURL(file);
}


// Modal de Productos
function openProductModal() {
  const overlay = document.getElementById("productModalOverlay");
  const form = document.getElementById("productRegisterForm");
  const titleText = document.getElementById("modalProductTitleText");

  // Reset to CREATE mode
  form.action = "/inventario/crear";
  form.reset();
  document.getElementById("editProductId").value = "";
  if (titleText) titleText.innerText = "Agregar producto";
  const modeText = document.getElementById('modalProductModeText');
  const description = document.getElementById('modalProductDescription');
  const submitText = document.getElementById('productSubmitText');
  if (modeText) modeText.innerText = 'Nuevo registro';
  if (description) description.innerText = 'Añade un artículo al catálogo y define su disponibilidad.';
  if (submitText) submitText.innerText = 'Guardar producto';

  // Reset photo preview
  const preview = document.getElementById("productPhotoPreview");
  const placeholder = document.getElementById('productPhotoPlaceholder');
  if (preview) preview.style.backgroundImage = "";
  if (placeholder) placeholder.style.display = 'grid';
  document.getElementById("newProductPhotoData").value = "";

  if (overlay) overlay.classList.add("active");
}

function openEditProductModal(id, name, price, stock, categoryId, statusId, photo) {
  const overlay = document.getElementById("productModalOverlay");
  const form = document.getElementById("productRegisterForm");
  const titleText = document.getElementById("modalProductTitleText");

  // Switch to EDIT mode
  form.action = `/inventario/editar/${id}`;
  document.getElementById("editProductId").value = id;
  if (titleText) titleText.innerText = "Editar producto";
  const modeText = document.getElementById('modalProductModeText');
  const description = document.getElementById('modalProductDescription');
  const submitText = document.getElementById('productSubmitText');
  if (modeText) modeText.innerText = 'Edición de producto';
  if (description) description.innerText = `Actualiza precio, existencias y disponibilidad de ${name}.`;
  if (submitText) submitText.innerText = 'Actualizar producto';

  // Fill fields
  document.getElementById("newProductName").value = name;
  document.getElementById("newProductPrice").value = price;
  document.getElementById("newProductStock").value = stock;
  const catSelect = document.getElementById("newProductCategory");
  if (catSelect) catSelect.value = categoryId;
  const statusSelect = document.getElementById("newProductStatus");
  if (statusSelect) statusSelect.value = statusId;

  // Handle photo preview
  const preview = document.getElementById("productPhotoPreview");
  const placeholder = document.getElementById('productPhotoPlaceholder');
  const photoInput = document.getElementById("newProductPhotoData");
  if (photo && photo.trim() !== "") {
    if (preview) {
      preview.style.backgroundImage = `url('${photo}')`;
      preview.style.backgroundSize = "cover";
      preview.style.backgroundPosition = "center";
      if (placeholder) placeholder.style.display = 'none';
    }
    if (photoInput) photoInput.value = photo;
  } else {
    if (preview) preview.style.backgroundImage = "";
    if (placeholder) placeholder.style.display = 'grid';
    if (photoInput) photoInput.value = "";
  }

  if (overlay) overlay.classList.add("active");
}

function closeProductModal() {
  const overlay = document.getElementById("productModalOverlay");
  if (overlay) overlay.classList.remove("active");
  document.getElementById("productRegisterForm")?.reset();
}

function previewProductPhoto(event) {
  const file = event.target.files?.[0];
  if (!file) return;

  const extension = file.name.toLowerCase().split('.').pop();
  const supportedTypes = ['image/jpeg', 'image/png', 'image/webp', 'image/gif'];
  const supportedExtensions = ['jpg', 'jpeg', 'png', 'webp', 'gif'];
  if (!supportedTypes.includes(file.type) && !supportedExtensions.includes(extension)) {
    showToast('Selecciona una imagen JPG, PNG, WebP o GIF válida.', 'error');
    event.target.value = '';
    return;
  }
  if (file.size > 4 * 1024 * 1024) {
    showToast('La imagen o GIF no puede superar 4 MB.', 'error');
    event.target.value = '';
    return;
  }

  const MAX_SIZE = 400;
  const QUALITY = 0.80;

  const renderProductPhoto = dataUrl => {
    const preview = document.getElementById('productPhotoPreview');
    const hiddenInput = document.getElementById('newProductPhotoData');
    if (preview) {
      preview.style.backgroundImage = `url('${dataUrl}')`;
      preview.style.backgroundSize = 'cover';
      preview.style.backgroundPosition = 'center';
    }
    const placeholder = document.getElementById('productPhotoPlaceholder');
    if (placeholder) placeholder.style.display = 'none';
    if (hiddenInput) hiddenInput.value = dataUrl;
  };

  const reader = new FileReader();
  reader.onload = function(e) {
    if (file.type === 'image/gif' || extension === 'gif') {
      let dataUrl = e.target.result;
      if (!dataUrl.startsWith('data:image/gif;')) {
        dataUrl = dataUrl.replace(/^data:[^;]+;/, 'data:image/gif;');
      }
      renderProductPhoto(dataUrl);
      return;
    }
    const img = new Image();
    img.onload = function() {
      let w = img.width, h = img.height;
      if (w > h && w > MAX_SIZE) { h = Math.round(h * MAX_SIZE / w); w = MAX_SIZE; }
      else if (h > MAX_SIZE) { w = Math.round(w * MAX_SIZE / h); h = MAX_SIZE; }

      const canvas = document.createElement("canvas");
      canvas.width = w;
      canvas.height = h;
      canvas.getContext("2d").drawImage(img, 0, 0, w, h);

      const dataUrl = canvas.toDataURL("image/jpeg", QUALITY);

      renderProductPhoto(dataUrl);
    };
    img.onerror = () => showToast('No se pudo procesar la imagen.', 'error');
    img.src = e.target.result;
  };
  reader.readAsDataURL(file);
}


// Modal de Mi Perfil (Autoservicio)
function renderMyProfilePhoto(photo, markAsChanged = false) {
  const preview = document.getElementById('myProfilePhotoPreview');
  const placeholder = document.getElementById('myProfilePhotoPlaceholder');
  const hiddenInput = document.getElementById('myProfilePhotoData');
  if (hiddenInput) {
    hiddenInput.value = photo || '';
    if (markAsChanged) hiddenInput.dataset.photoDirty = 'true';
  }
  if (!preview) return;
  preview.style.backgroundImage = photo ? `url('${photo}')` : '';
  preview.style.backgroundSize = 'cover';
  preview.style.backgroundPosition = 'center';
  if (placeholder) placeholder.style.display = photo ? 'none' : '';
}

async function openMyProfileModal() {
  const overlay = document.getElementById("myProfileModalOverlay");
  if (overlay) overlay.classList.add("active");
  try {
    const response = await fetch('/api/my-profile');
    if (!response.ok) throw new Error('No se pudo cargar el perfil');
    const profile = await response.json();
    renderMyProfilePhoto(profile.photo || '');
    const hiddenInput = document.getElementById('myProfilePhotoData');
    if (hiddenInput) hiddenInput.dataset.photoDirty = 'false';
  } catch (error) {
    showToast(error.message, 'error');
  }
}
function closeMyProfileModal() {
  const overlay = document.getElementById("myProfileModalOverlay");
  if (overlay) overlay.classList.remove("active");
}

function togglePasswordVisibility(inputId, button) {
  const input = document.getElementById(inputId);
  if (!input || !button) return;
  const showPassword = input.type === 'password';
  input.type = showPassword ? 'text' : 'password';
  button.setAttribute('aria-pressed', String(showPassword));
  button.setAttribute('aria-label', showPassword ? 'Ocultar contraseña' : 'Mostrar contraseña');
  const icon = button.querySelector('i');
  if (icon) icon.className = showPassword ? 'far fa-eye-slash' : 'far fa-eye';
  input.focus({ preventScroll: true });
}

function previewMyProfilePhoto(event) {
  const file = event.target.files?.[0];
  if (!file) return;
  if (!file.type.startsWith('image/')) {
    showToast('Selecciona una imagen válida.', 'error');
    event.target.value = '';
    return;
  }
  if (file.size > 4 * 1024 * 1024) {
    showToast('La foto o GIF no puede superar 4 MB.', 'error');
    event.target.value = '';
    return;
  }

  const reader = new FileReader();
  reader.onload = loadEvent => {
    if (file.type === 'image/gif') {
      renderMyProfilePhoto(loadEvent.target.result, true);
      return;
    }
    const image = new Image();
    image.onload = () => {
      const sourceSize = Math.min(image.width, image.height);
      const sourceX = Math.max(0, (image.width - sourceSize) / 2);
      const sourceY = Math.max(0, (image.height - sourceSize) / 2);
      const canvas = document.createElement('canvas');
      canvas.width = 320;
      canvas.height = 320;
      canvas.getContext('2d').drawImage(image, sourceX, sourceY, sourceSize, sourceSize, 0, 0, 320, 320);
      renderMyProfilePhoto(canvas.toDataURL('image/jpeg', .78), true);
    };
    image.onerror = () => showToast('No se pudo procesar la imagen.', 'error');
    image.src = loadEvent.target.result;
  };
  reader.readAsDataURL(file);
}

async function handleMyProfileSubmit(event) {
  event.preventDefault();
  const form = event.currentTarget;
  const currentPassword = document.getElementById('myProfileCurrentPassword');
  const newPassword = document.getElementById('myProfileNewPassword');
  const confirmPassword = document.getElementById('myProfileConfirmPassword');
  [currentPassword, newPassword, confirmPassword].forEach(field => field?.setCustomValidity(''));

  const wantsPasswordChange = Boolean(currentPassword?.value || newPassword?.value || confirmPassword?.value);
  if (wantsPasswordChange) {
    const securityPanel = document.getElementById('myProfileSecurityPanel');
    if (securityPanel) securityPanel.open = true;
    if (!currentPassword.value) currentPassword.setCustomValidity('Escribe tu contraseña actual.');
    if (!newPassword.value || newPassword.value.length < 4) newPassword.setCustomValidity('Usa al menos 4 caracteres.');
    if (newPassword.value !== confirmPassword.value) confirmPassword.setCustomValidity('Las contraseñas no coinciden.');
  }
  if (!form.checkValidity()) return;

  const button = document.getElementById('myProfileSubmitButton');
  const originalText = button?.innerHTML;
  if (button) {
    button.disabled = true;
    button.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Guardando';
  }
  try {
    const photoInput = document.getElementById('myProfilePhotoData');
    const payload = {};
    if (photoInput?.dataset.photoDirty === 'true') payload.photo = photoInput.value || null;
    if (wantsPasswordChange) {
      payload.current_password = currentPassword.value;
      payload.new_password = newPassword.value;
    }
    if (!Object.keys(payload).length) {
      showToast('Selecciona una foto nueva o abre Seguridad para cambiar tu contraseña.', 'info');
      return;
    }
    const response = await fetch('/api/my-profile', {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.detail || 'No se pudieron guardar los cambios.');

    const cacheKey = Date.now();
    const imageMarkup = data.photo ? `<img src="/perfil/foto?v=${cacheKey}" alt="Foto de perfil">` : '';
    const initials = (data.name || 'Coffee Code').split(/\s+/).filter(Boolean).slice(0, 2).map(part => part[0]).join('').toUpperCase();
    const sidebarAvatar = document.getElementById('navbarProfileAvatar');
    const topbarAvatar = document.getElementById('topbarProfileAvatar');
    if (sidebarAvatar) sidebarAvatar.innerHTML = imageMarkup || initials;
    if (topbarAvatar) topbarAvatar.innerHTML = imageMarkup || initials;
    if (photoInput) photoInput.dataset.photoDirty = 'false';
    const fileInput = document.getElementById('myProfilePhotoFile');
    if (fileInput) fileInput.value = '';
    currentPassword.value = '';
    newPassword.value = '';
    confirmPassword.value = '';
    showToast('Perfil actualizado correctamente.', 'success');
    closeMyProfileModal();
  } catch (error) {
    showToast(error.message, 'error');
  } finally {
    if (button) {
      button.disabled = false;
      button.innerHTML = originalText;
    }
  }
}

// Modal de Categorías
function openCategoryModal() {
  const overlay = document.getElementById("categoryModalOverlay");
  if (overlay) overlay.classList.add("active");
}
function closeCategoryModal() {
  const overlay = document.getElementById("categoryModalOverlay");
  if (overlay) overlay.classList.remove("active");
}

// Modal de Reportes
function openReportPreviewer(reportTitle) {
  const overlay = document.getElementById("reportPreviewModalOverlay");
  const titleText = document.getElementById("modalReportTitleText");
  const sheet = document.getElementById("reportPreviewSheet");
  
  if (titleText) titleText.innerText = `Previsualización: ${reportTitle}`;
  if (sheet) {
    sheet.innerHTML = `
      <div style="text-align: center; padding: 40px 20px;">
        <h3 style="color: var(--color-primary); margin-bottom: 10px;">${reportTitle}</h3>
        <p style="color: var(--color-muted); font-size: 0.9rem;">Coffee-Code Sistema de Auditoría Digital</p>
        <hr style="border: 0; border-top: 1px dashed var(--color-border); margin: 20px 0;">
        <p style="font-size: 0.85rem; line-height: 1.8;">Este documento es generado automáticamente con los registros oficiales de la base de datos de PostgreSQL en Docker y cuenta con firmas criptográficas de validez académica.</p>
        <span class="badge badge-active" style="margin-top: 15px;">VISTA PREVIA COMPILADA</span>
      </div>
    `;
  }
  if (overlay) overlay.classList.add("active");
}
function closeReportPreviewer() {
  const overlay = document.getElementById("reportPreviewModalOverlay");
  if (overlay) overlay.classList.remove("active");
}



// ==========================================
// TOAST & ACCIONES MOCK
// ==========================================
function showToast(message, type) {
  const toast = document.getElementById("toastNotification");
  const toastMsg = document.getElementById("toastMessage");
  const toastIcon = document.getElementById("toastIcon");
  if (!toast || !toastMsg) return;

  // Set type (success/error) for CSS color theming
  const toastType = (type === 'error') ? 'error' : 'success';
  toast.setAttribute("data-type", toastType);

  // Swap icon based on type
  if (toastIcon) {
    if (toastType === 'error') {
      toastIcon.innerHTML = '<path fill-rule="evenodd" d="M10 18a8 8 0 100-16 8 8 0 000 16zM8.707 7.293a1 1 0 00-1.414 1.414L8.586 10l-1.293 1.293a1 1 0 101.414 1.414L10 11.414l1.293 1.293a1 1 0 001.414-1.414L11.414 10l1.293-1.293a1 1 0 00-1.414-1.414L10 8.586 8.707 7.293z" clip-rule="evenodd" />';
    } else {
      toastIcon.innerHTML = '<path fill-rule="evenodd" d="M10 18a8 8 0 100-16 8 8 0 000 16zm3.707-9.293a1 1 0 00-1.414-1.414L9 10.586 7.707 9.293a1 1 0 00-1.414 1.414l2 2a1 1 0 001.414 0l4-4z" clip-rule="evenodd" />';
    }
  }

  toastMsg.innerText = message;
  toast.classList.remove("active");
  // Force reflow to restart animation
  void toast.offsetWidth;
  toast.classList.add("active");
  setTimeout(() => {
    toast.classList.remove("active");
  }, 4000);
}

function triggerReportDownload(reportName, format, tableId) {
  const table = document.getElementById(tableId);
  if (!table && tableId) {
    showToast(`Error: No se encontraron los datos para el reporte.`, 'error');
    return;
  }

  showToast(`Generando ${reportName} en formato ${format}...`, 'success');
  const dateStr = new Date().toISOString().split('T')[0];
  const filename = `${reportName}_${dateStr}`;

  if (format === 'Excel') {
    try {
      if (typeof XLSX === 'undefined') throw new Error("Librería SheetJS no cargada.");
      const wb = XLSX.utils.table_to_book(table, { sheet: "Reporte" });
      XLSX.writeFile(wb, `${filename}.xlsx`);
      setTimeout(() => showToast(`✓ Archivo Excel generado con éxito`, 'success'), 1500);
    } catch (err) {
      console.error(err);
      showToast('Error al generar el archivo Excel', 'error');
    }
  } else if (format === 'PDF') {
    try {
      if (!window.jspdf) throw new Error("Librería jsPDF no cargada.");
      
      const { jsPDF } = window.jspdf;
      const doc = new jsPDF('landscape');
      
      const title = reportName.replace(/_/g, ' ');
      doc.setFontSize(18);
      doc.setTextColor(56, 37, 25); // #382519
      doc.text(title, 14, 22);
      
      doc.autoTable({
        html: `#${tableId}`,
        startY: 30,
        theme: 'grid',
        headStyles: { 
          fillColor: [144, 105, 74], // Color principal café (#90694a)
          textColor: 255,
          fontStyle: 'bold'
        },
        styles: {
          fontSize: 10,
          cellPadding: 4,
          textColor: [51, 51, 51]
        }
      });
      
      doc.save(`${filename}.pdf`);
      showToast(`✓ Archivo PDF generado con éxito`, 'success');
    } catch (err) {
      console.error(err);
      showToast('Error al generar el archivo PDF', 'error');
    }
  }
}

// ==========================================
// MODAL DE CONFIRMACIÓN GLOBAL
// ==========================================
function showConfirmModal(title, message, actionUrl) {
  const overlay = document.getElementById('globalConfirmModalOverlay');
  if (overlay) {
    document.getElementById('confirmModalTitle').innerText = title;
    document.getElementById('confirmModalMessage').innerText = message;
    
    const actionBtn = document.getElementById('confirmModalActionBtn');
    actionBtn.href = actionUrl;
    
    overlay.classList.add('active');
  } else {
    // Fallback if modal HTML is not present
    if (confirm(message)) {
      window.location.href = actionUrl;
    }
  }
}

function closeConfirmModal() {
  const overlay = document.getElementById('globalConfirmModalOverlay');
  if (overlay) overlay.classList.remove('active');
}

// ==========================================
// VISOR COMPARTIDO DE REPORTES PDF Y EXCEL
// ==========================================
function reportDownloadName(title, type) {
  const safeName = String(title || 'reporte')
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
    .replace(/[^a-zA-Z0-9]+/g, '_')
    .replace(/^_+|_+$/g, '')
    .toLowerCase();
  return `${safeName || 'reporte'}.${type === 'excel' ? 'xlsx' : 'pdf'}`;
}

async function downloadReportFile(url, type, title) {
  try {
    const response = await fetch(url, { credentials: 'same-origin' });
    if (!response.ok) throw new Error('No fue posible descargar el reporte');
    const blob = await response.blob();
    const objectUrl = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = objectUrl;
    link.download = reportDownloadName(title, type);
    document.body.appendChild(link);
    link.click();
    link.remove();
    URL.revokeObjectURL(objectUrl);
  } catch (error) {
    console.error(error);
    showToast(error.message || 'No fue posible descargar el reporte', 'error');
  }
}

function closeReportViewer() {
  const modal = document.getElementById('reportViewerModal');
  const body = document.getElementById('reportViewerBody');
  if (modal) modal.hidden = true;
  if (body) body.replaceChildren();
}

async function openReportViewer(url, type, title) {
  const modal = document.getElementById('reportViewerModal');
  const body = document.getElementById('reportViewerBody');
  const titleElement = document.getElementById('reportViewerTitle');
  const downloadButton = document.getElementById('reportViewerDownload');
  if (!modal || !body || !titleElement || !downloadButton) {
    window.open(url, '_blank', 'noopener');
    return;
  }

  titleElement.textContent = title;
  body.innerHTML = '<div class="report-viewer-loading"><i class="fas fa-spinner fa-spin"></i><strong>Preparando vista previa…</strong></div>';
  modal.hidden = false;
  downloadButton.onclick = () => downloadReportFile(url, type, title);

  if (type === 'pdf') {
    const iframe = document.createElement('iframe');
    iframe.src = url;
    iframe.title = title;
    iframe.className = 'report-pdf-frame';
    body.replaceChildren(iframe);
    return;
  }

  try {
    if (typeof XLSX === 'undefined') throw new Error('El visor de Excel no está disponible');
    const response = await fetch(url, { credentials: 'same-origin' });
    if (!response.ok) throw new Error('No fue posible abrir el reporte de Excel');
    const contentType = response.headers.get('content-type') || '';
    if (contentType.includes('text/html')) {
      throw new Error('Tu sesión expiró; vuelve a iniciar sesión');
    }
    const workbook = XLSX.read(await response.arrayBuffer(), { type: 'array' });
    if (!workbook.SheetNames.length) throw new Error('El libro no contiene hojas visibles');

    body.innerHTML = `
      <div class="excel-preview-shell">
        <div class="excel-preview-hero">
          <div class="excel-preview-icon"><i class="fas fa-file-excel"></i></div>
          <div><span>Vista previa del libro</span><h4></h4><p>Las gráficas nativas y editables se conservan en el archivo descargado.</p></div>
          <span class="excel-preview-badge"></span>
        </div>
        <div class="excel-sheet-tabs"></div>
        <div class="excel-sheet-canvas"></div>
      </div>`;

    body.querySelector('.excel-preview-hero h4').textContent = title;
    const badge = body.querySelector('.excel-preview-badge');
    badge.textContent = `${workbook.SheetNames.length} hoja${workbook.SheetNames.length === 1 ? '' : 's'}`;
    const tabs = body.querySelector('.excel-sheet-tabs');
    const canvas = body.querySelector('.excel-sheet-canvas');

    const renderSheet = (sheetName, activeIndex) => {
      canvas.innerHTML = XLSX.utils.sheet_to_html(
        workbook.Sheets[sheetName],
        { id: 'inventoryExcelPreviewTable' },
      );
      const table = canvas.querySelector('table');
      if (table) table.className = 'excel-table';
      tabs.querySelectorAll('button').forEach((button, index) => {
        button.classList.toggle('active', index === activeIndex);
      });
    };

    workbook.SheetNames.forEach((sheetName, index) => {
      const button = document.createElement('button');
      button.type = 'button';
      button.innerHTML = '<i class="fas fa-table-cells"></i>';
      const label = document.createElement('span');
      label.textContent = sheetName.replaceAll('_', ' ');
      button.appendChild(label);
      button.addEventListener('click', () => renderSheet(sheetName, index));
      tabs.appendChild(button);
    });
    renderSheet(workbook.SheetNames[0], 0);
  } catch (error) {
    console.error(error);
    body.innerHTML = '<div class="report-viewer-error"><i class="fas fa-triangle-exclamation"></i><strong></strong><small>También puedes descargar el archivo original.</small></div>';
    body.querySelector('strong').textContent = error.message || 'Error al cargar el archivo Excel';
  }
}

