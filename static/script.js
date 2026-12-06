document.addEventListener('DOMContentLoaded', () => {
  const form = document.getElementById('item-form');
  const listingsContainer = document.getElementById('listings-container');
  const alertArea = document.getElementById('alert-area');

  let currentType = 'Found';

  // -----------------------
  // ALERTS
  // -----------------------
  function showAlert(text, type = 'info') {
    alertArea.innerHTML = `<div class="alert ${type}">${text}</div>`;
    setTimeout(() => alertArea.innerHTML = '', 4000);
  }

  function formatDate(ts) {
    const d = new Date(ts * 1000);
    return d.toLocaleString();
  }

  // -----------------------
  // RENDER ITEM CARD
  // -----------------------
  function renderItemCard(item) {
    return `
      <div class="item-card">

        ${item.image_path ? `
          <img 
            src="/${item.image_path}" 
            class="item-image"
            alt="Item image"
          >
        ` : ''}

        <div class="card-header">
          <span class="card-title">${item.title}</span>
          <span class="muted">${item.category}</span>
        </div>

        <div class="card-body">
          <p>${item.description}</p>
          <p class="muted"><strong>Location:</strong> ${item.location}</p>
          <p class="muted">Posted: ${formatDate(item.item_date)}</p>
        </div>

        <div class="card-footer">
          <a class="contact-link" href="mailto:${item.contact}">
            Contact Poster
          </a>
          <span class="muted">${item.item_type}</span>
        </div>

      </div>
    `;
  }

  // -----------------------
  // FETCH ITEMS
  // -----------------------
  async function fetchItems(type) {
    listingsContainer.innerHTML = '<p class="muted">Loading...</p>';

    try {
      const res = await fetch(`/api/items/${type}`);
      const data = await res.json();

      if (!data.success) {
        showAlert('Failed to load items', 'error');
        return;
      }

      if (data.items.length === 0) {
        listingsContainer.innerHTML =
          `<p class="muted" style="text-align:center">No ${type} items yet.</p>`;
        return;
      }

      listingsContainer.innerHTML = '';
      data.items.forEach(item => {
        listingsContainer.innerHTML += renderItemCard(item);
      });

    } catch (err) {
      console.error(err);
      showAlert('Network error', 'error');
    }
  }

  // -----------------------
  // FORM SUBMIT
  // -----------------------
  form.addEventListener('submit', async (e) => {
    e.preventDefault();

    const formData = new FormData(form);

    try {
      const res = await fetch('/api/post_item', {
        method: 'POST',
        body: formData
      });

      const data = await res.json();

      if (!data.success) {
        showAlert(data.message || 'Error', 'error');
        return;
      }

      showAlert('Item posted successfully!', 'success');
      form.reset();
      fetchItems(currentType);

    } catch (err) {
      console.error(err);
      showAlert('Network error', 'error');
    }
  });

  // -----------------------
  // TABS
  // -----------------------
  document.getElementById('found-btn').addEventListener('click', () => {
    currentType = 'Found';
    document.getElementById('found-btn').classList.add('active');
    document.getElementById('lost-btn').classList.remove('active');
    fetchItems('Found');
  });

  document.getElementById('lost-btn').addEventListener('click', () => {
    currentType = 'Lost';
    document.getElementById('lost-btn').classList.add('active');
    document.getElementById('found-btn').classList.remove('active');
    fetchItems('Lost');
  });

  // -----------------------
  // INITIAL LOAD
  // -----------------------
  document.getElementById('found-btn').classList.add('active');
  fetchItems('Found');
});