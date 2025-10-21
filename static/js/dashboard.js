// Dashboard JavaScript functionality
document.addEventListener('DOMContentLoaded', function() {
    // Initialize dashboard
    initializeSearch();
    initializePriceCalculations();
    initializeTableSorting();
    
    // Auto-refresh every 5 minutes
    setInterval(refreshData, 300000);
});

function initializeSearch() {
    const searchInput = document.getElementById('searchInput');
    if (searchInput) {
        searchInput.addEventListener('input', function() {
            filterTable(this.value.toLowerCase());
        });
    }
}

function filterTable(searchTerm) {
    const table = document.getElementById('comparisonTable');
    const rows = table.getElementsByTagName('tbody')[0].getElementsByTagName('tr');
    
    for (let i = 0; i < rows.length; i++) {
        const itemTitle = rows[i].getElementsByTagName('td')[0];
        if (itemTitle) {
            const textValue = itemTitle.textContent || itemTitle.innerText;
            if (textValue.toLowerCase().indexOf(searchTerm) > -1) {
                rows[i].style.display = '';
            } else {
                rows[i].style.display = 'none';
            }
        }
    }
}

function showAll() {
    const rows = document.querySelectorAll('#comparisonTable tbody tr');
    rows.forEach(row => {
        row.style.display = '';
    });
    updateActiveFilter('Все');
}

function showInStock() {
    const rows = document.querySelectorAll('#comparisonTable tbody tr');
    rows.forEach(row => {
        const hasPrices = row.querySelectorAll('.price-cell:not(.text-muted)').length > 0;
        row.style.display = hasPrices ? '' : 'none';
    });
    updateActiveFilter('В наличии');
}

function showBestPrices() {
    const rows = document.querySelectorAll('#comparisonTable tbody tr');
    rows.forEach(row => {
        const hasBestPrice = row.querySelector('.price-best');
        row.style.display = hasBestPrice ? '' : 'none';
    });
    updateActiveFilter('Лучшие цены');
}

function updateActiveFilter(filterName) {
    // Update button states
    document.querySelectorAll('.btn-filter').forEach(btn => {
        btn.classList.remove('active');
    });
    
    // You could add more sophisticated active state management here
    console.log(`Активный фильтр: ${filterName}`);
}

function initializePriceCalculations() {
    calculateAveragePrice();
    highlightBestPrices();
}

function calculateAveragePrice() {
    const priceCells = document.querySelectorAll('.price-cell:not(.text-muted)');
    let total = 0;
    let count = 0;
    
    priceCells.forEach(cell => {
        const priceText = cell.textContent.replace(/[^\d.]/g, '');
        const price = parseFloat(priceText);
        if (!isNaN(price) && price > 0) {
            total += price;
            count++;
        }
    });
    
    const avgPrice = count > 0 ? (total / count).toLocaleString('uk-UA') + ' ₴' : '---';
    const avgPriceElement = document.getElementById('avgPrice');
    if (avgPriceElement) {
        avgPriceElement.textContent = avgPrice;
    }
}

function highlightBestPrices() {
    const rows = document.querySelectorAll('#comparisonTable tbody tr');
    
    rows.forEach(row => {
        const priceCells = row.querySelectorAll('.price-cell:not(.text-muted)');
        let minPrice = Infinity;
        let maxPrice = -Infinity;
        let minCell = null;
        let maxCell = null;
        
        // Find min and max prices in this row
        priceCells.forEach(cell => {
            const priceText = cell.textContent.replace(/[^\d.]/g, '');
            const price = parseFloat(priceText);
            
            if (!isNaN(price) && price > 0) {
                if (price < minPrice) {
                    minPrice = price;
                    minCell = cell;
                }
                if (price > maxPrice) {
                    maxPrice = price;
                    maxCell = cell;
                }
            }
        });
        
        // Apply styling
        if (minCell && priceCells.length > 1) {
            minCell.classList.add('price-best');
        }
        if (maxCell && priceCells.length > 1) {
            maxCell.classList.add('price-high');
        }
    });
}

function initializeTableSorting() {
    const headers = document.querySelectorAll('#comparisonTable th');
    headers.forEach((header, index) => {
        if (index === 0) return; // Skip first column (item names)
        
        header.style.cursor = 'pointer';
        header.addEventListener('click', () => sortTableByColumn(index));
    });
}

function sortTableByColumn(columnIndex) {
    const table = document.getElementById('comparisonTable');
    const tbody = table.getElementsByTagName('tbody')[0];
    const rows = Array.from(tbody.getElementsByTagName('tr'));
    
    const sortedRows = rows.sort((a, b) => {
        const cellA = a.getElementsByTagName('td')[columnIndex];
        const cellB = b.getElementsByTagName('td')[columnIndex];
        
        if (!cellA || !cellB) return 0;
        
        const priceA = parseFloat(cellA.textContent.replace(/[^\d.]/g, '')) || 0;
        const priceB = parseFloat(cellB.textContent.replace(/[^\d.]/g, '')) || 0;
        
        return priceA - priceB;
    });
    
    // Clear tbody and append sorted rows
    tbody.innerHTML = '';
    sortedRows.forEach(row => tbody.appendChild(row));
    
    // Re-highlight best prices after sorting
    setTimeout(highlightBestPrices, 100);
}

function refreshData() {
    // Show loading indicator
    showLoadingIndicator();
    
    // Refresh page data
    window.location.reload();
}

function showLoadingIndicator() {
    const indicator = document.createElement('div');
    indicator.className = 'loading-overlay';
    indicator.innerHTML = `
        <div class="text-center">
            <div class="spinner-border text-primary" role="status">
                <span class="visually-hidden">Загрузка...</span>
            </div>
            <p class="mt-2">Обновление данных...</p>
        </div>
    `;
    
    document.body.appendChild(indicator);
    
    // Remove after 3 seconds
    setTimeout(() => {
        document.body.removeChild(indicator);
    }, 3000);
}

// Export prices to CSV
function exportToCSV() {
    const table = document.getElementById('comparisonTable');
    const rows = table.querySelectorAll('tr');
    let csv = [];
    
    for (let i = 0; i < rows.length; i++) {
        const row = rows[i];
        const cols = row.querySelectorAll('td, th');
        let csvRow = [];
        
        for (let j = 0; j < cols.length; j++) {
            csvRow.push('"' + cols[j].textContent.replace(/"/g, '""') + '"');
        }
        
        csv.push(csvRow.join(','));
    }
    
    const csvContent = csv.join('\n');
    const blob = new Blob([csvContent], { type: 'text/csv;charset=utf-8;' });
    const link = document.createElement('a');
    
    if (link.download !== undefined) {
        const url = URL.createObjectURL(blob);
        link.setAttribute('href', url);
        link.setAttribute('download', 'price_comparison.csv');
        link.style.visibility = 'hidden';
        document.body.appendChild(link);
        link.click();
        document.body.removeChild(link);
    }
}

// Add CSS for loading overlay
const style = document.createElement('style');
style.textContent = `
    .loading-overlay {
        position: fixed;
        top: 0;
        left: 0;
        width: 100%;
        height: 100%;
        background: rgba(0, 0, 0, 0.7);
        display: flex;
        justify-content: center;
        align-items: center;
        z-index: 9999;
        color: white;
    }
`;
document.head.appendChild(style);
