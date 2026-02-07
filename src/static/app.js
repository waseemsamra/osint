document.getElementById('dork-form').addEventListener('submit', function(event) {
    event.preventDefault();

    const query = document.getElementById('dork-query').value;
    const resultsTable = document.getElementById('results-table').getElementsByTagName('tbody')[0];

    // Clear existing results
    resultsTable.innerHTML = '';

    fetch(`/api/dork?query=${encodeURIComponent(query)}`)
        .then(response => response.json())
        .then(data => {
            if (data.error) {
                alert(data.error);
                return;
            }

            data.forEach(result => {
                const newRow = resultsTable.insertRow();
                const urlCell = newRow.insertCell();
                const titleCell = newRow.insertCell();

                const a = document.createElement('a');
                a.href = result.url;
                a.textContent = result.url;
                a.target = '_blank';
                urlCell.appendChild(a);
                
                titleCell.textContent = result.title;
            });
        })
        .catch(error => {
            console.error('Error:', error);
            alert('An error occurred while fetching the results.');
        });
});