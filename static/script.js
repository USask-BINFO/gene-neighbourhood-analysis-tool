// ---------------------------------------------------------------------------------------
// Output functions
// ---------------------------------------------------------------------------------------
function toggleDirectory(directory) {
    var subdirectory = directory.nextElementSibling;
    if (subdirectory.style.display === "none") {
        // If the subdirectory is hidden, hide the right-caret and show the down-caret
        directory.querySelector('.right-caret').style.display = "none";
        directory.querySelector('.down-caret').style.display = "block";
        subdirectory.style.display = "block";
    } else {
        // If the subdirectory is shown, show the right-caret and hide the down-caret
        directory.querySelector('.right-caret').style.display = "block";
        directory.querySelector('.down-caret').style.display = "none";
        subdirectory.style.display = "none";
    }
}

let recentlyViewedFiles = [];
let favourites = [];

function loadFile(filePath) {
    const fileContainerDiv = document.getElementById('file-content');
    let iframe = fileContainerDiv.querySelector('iframe');

    // Create iframe if it doesn't exist yet
    if (iframe === null) {
        // Create iframe
        iframe = document.createElement('iframe');
        fileContainerDiv.appendChild(iframe);
    } else {
        // Remove and recreate iframe
        iframe.parentNode.removeChild(iframe);
        iframe = document.createElement('iframe');
        fileContainerDiv.appendChild(iframe);
    }

    var iframeDocument = iframe.contentDocument || iframe.contentWindow.document;

    // Display a loading icon
    iframeDocument.open();
    // Make sure image is centered in the iframe
    iframeDocument.write('<img src="../static/images/loading.svg" alt="Loading..." id="loading-icon" style="position: absolute; top: 50%; left: 50%; transform: translate(-50%, -50%); width: 100px; height: 100px;"/>');
    iframeDocument.close();

    document.getElementById('file-header').style.display = 'flex';
    document.getElementById('file-header').querySelector('h2').innerHTML = "Loading " + filePath.split('/').pop();

    var worker = new Worker('/static/fileLoaderWorker.js');

    worker.postMessage({filePath: filePath});

    worker.onmessage = function(e) {
        // Check for errors
        if (e.data.error) {
            alert(e.data.error);
            return;
        }

        var fileContent = e.data.fileContent;

        // Load the content into the iframe
        if (iframe === null) {
            // Create iframe
            iframe = document.createElement('iframe');
            fileContainerDiv.appendChild(iframe);
        } else {
            // Remove and recreate iframe
            iframe.parentNode.removeChild(iframe);
            iframe = document.createElement('iframe');
            fileContainerDiv.appendChild(iframe);
        }

        // Turn on the file header
        document.getElementById('file-header').style.display = 'flex';
        document.getElementById('file-header').querySelector('h2').innerHTML = filePath.split('/').pop();

        // Load the content into the iframe
        var iframeDocument = iframe.contentDocument || iframe.contentWindow.document;
        iframeDocument.open();
        iframeDocument.write(fileContent);
        iframeDocument.close();
    }

    // Add file path to hidden <p> element
    document.getElementById('loaded-path').innerHTML = filePath;

    // Update the recency list
    if (!recentlyViewedFiles.includes(filePath)) {
        recentlyViewedFiles.unshift(filePath);
        // if (recentlyViewedFiles.length > 10) {
        //     recentlyViewedFiles.pop();
        // }
    } else {
        recentlyViewedFiles = recentlyViewedFiles.filter(file => file !== filePath);
        recentlyViewedFiles.unshift(filePath);
        // if (recentlyViewedFiles.length > 10) {
        //     recentlyViewedFiles.pop();
        // }
    }

    updateRecency();

    // Check if the favourite star should be filled or not
    const favouriteButton = document.getElementById('favourite-button')
    if (favourites.includes(filePath)) {
        favouriteButton.innerHTML = '\
        <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" fill="currentColor" class="bi bi-star-fill" viewBox="0 0 16 16">\
            <path d="M3.612 15.443c-.386.198-.824-.149-.746-.592l.83-4.73L.173 6.765c-.329-.314-.158-.888.283-.95l4.898-.696L7.538.792c.197-.39.73-.39.927 0l2.184 4.327 4.898.696c.441.062.612.636.282.95l-3.522 3.356.83 4.73c.078.443-.36.79-.746.592L8 13.187l-4.389 2.256z"/>\
        </svg>';
    } else {
        favouriteButton.innerHTML = '\
        <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" fill="currentColor" class="bi bi-star" viewBox="0 0 16 16">\
            <path d="M2.866 14.85c-.078.444.36.791.746.593l4.39-2.256 4.389 2.256c.386.198.824-.149.746-.592l-.83-4.73 3.522-3.356c.33-.314.16-.888-.282-.95l-4.898-.696L8.465.792a.513.513 0 0 0-.927 0L5.354 5.12l-4.898.696c-.441.062-.612.636-.283.95l3.523 3.356-.83 4.73zm4.905-2.767-3.686 1.894.694-3.957a.56.56 0 0 0-.163-.505L1.71 6.745l4.052-.576a.53.53 0 0 0 .393-.288L8 2.223l1.847 3.658a.53.53 0 0 0 .393.288l4.052.575-2.906 2.77a.56.56 0 0 0-.163.506l.694 3.957-3.686-1.894a.5.5 0 0 0-.461 0z"/>\
        </svg>';
    }
}

function updateRecency() {
    // Set all files to black (default)
    var fileItems = document.querySelectorAll('.file-line');

    fileItems.forEach(function(item) {
        item.style.color = 'black';
    })
    // Set files in recency list to purple like a visited hyperlink
    for (var i = 0; i < recentlyViewedFiles.length; i++) {
        var fileItem = document.querySelectorAll('.file-line[file-path="' + recentlyViewedFiles[i] + '"]');
        if (fileItem) {
            fileItem.forEach(file => {
                if (i == 0) { file.style.color = 'green'; }        // Set current file (first file in recency list) to green to differentiate it from the other files
                else { file.style.color = 'purple'; }
            })
        }
    }
}

function favouriteFile(){
    const favouriteButton = document.getElementById('favourite-button')
    const filePath = document.getElementById('loaded-path').innerHTML;

    if (favourites.includes(filePath)) {
        // Remove from favourites and empty the star
        favourites = favourites.filter(file => file !== filePath);
        favouriteButton.innerHTML = '\
        <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" fill="currentColor" class="bi bi-star" viewBox="0 0 16 16">\
            <path d="M2.866 14.85c-.078.444.36.791.746.593l4.39-2.256 4.389 2.256c.386.198.824-.149.746-.592l-.83-4.73 3.522-3.356c.33-.314.16-.888-.282-.95l-4.898-.696L8.465.792a.513.513 0 0 0-.927 0L5.354 5.12l-4.898.696c-.441.062-.612.636-.283.95l3.523 3.356-.83 4.73zm4.905-2.767-3.686 1.894.694-3.957a.56.56 0 0 0-.163-.505L1.71 6.745l4.052-.576a.53.53 0 0 0 .393-.288L8 2.223l1.847 3.658a.53.53 0 0 0 .393.288l4.052.575-2.906 2.77a.56.56 0 0 0-.163.506l.694 3.957-3.686-1.894a.5.5 0 0 0-.461 0z"/>\
        </svg>';
    } else {
        // Add to favourites and fill the star
        favourites.push(filePath);
        favouriteButton.innerHTML = '\
        <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" fill="currentColor" class="bi bi-star-fill" viewBox="0 0 16 16">\
            <path d="M3.612 15.443c-.386.198-.824-.149-.746-.592l.83-4.73L.173 6.765c-.329-.314-.158-.888.283-.95l4.898-.696L7.538.792c.197-.39.73-.39.927 0l2.184 4.327 4.898.696c.441.062.612.636.282.95l-3.522 3.356.83 4.73c.078.443-.36.79-.746.592L8 13.187l-4.389 2.256z"/>\
        </svg>';
    }

    updateFavourites();
    saveFavourites(document.getElementById('jobID').innerHTML);

    updateRecency(); // Consistent colouring

}

function updateFavourites() {
    const favouritesContainer = document.getElementById('favourites-container');

    // Update the favourite list in directory browser
    const favouriteListDiv = document.getElementById('favourite-list');

    favouriteListDiv.innerHTML = ''; // Reset list
    favourites.forEach(filePath => {
        // Get span for file
        const fileSpan = document.querySelector(`.file-line[file-path="${filePath}"]`);
        const copiedSpan = fileSpan.cloneNode(true);
        
        favouriteListDiv.appendChild(copiedSpan);
    })

    if (favourites.length > 0) {
        favouritesContainer.style.display = 'block';
    } else {
        favouritesContainer.style.display = 'none';
    }
}

function saveFavourites(jobpath) {
    const url = '/save_favourites?jobpath=' + encodeURIComponent(jobpath);

    var xhr = new XMLHttpRequest();
    xhr.open('POST', url);
    xhr.setRequestHeader('Content-Type', 'application/json');
    xhr.send(JSON.stringify(favourites));
}

function fetchFavourites(jobpath) {
    const url = '/get_favourites?jobpath=' + encodeURIComponent(jobpath);

    var xhr = new XMLHttpRequest();
    xhr.open('GET', url, true);

    xhr.onreadystatechange = function() {
        if (xhr.readyState === 4 && xhr.status === 200) {
                favourites = JSON.parse(xhr.responseText);
                updateFavourites();
            } else {
                console.log('Error fetching favourites' + xhr.status);
        }
    }

    xhr.send();
}

function closeFile() {
    // Hide the header
    document.getElementById('file-header').style.display = 'none';
    document.getElementById('file-header').querySelector('h2').innerHTML = '';

    // Remove the iframe
    var iframe = document.getElementById('file-content').querySelector('iframe');
    iframe.parentNode.removeChild(iframe);
}

function downloadFile() {
    // Get path from the hidden <p> element
    var filePath = document.getElementById('loaded-path').innerHTML;

    // Download the file
    var xhr = new XMLHttpRequest();
    xhr.open('GET', '/download_file?path=' + encodeURIComponent(filePath), true);
    xhr.responseType = 'blob';
    xhr.onload = function() {
        var blob = xhr.response;
        var fileName = filePath.split('/').pop();
        var link = document.createElement('a');
        link.href = window.URL.createObjectURL(blob);
        link.download = fileName;
        link.click();
    }
    xhr.send();
}

function downloadDirectory() {
    showModal();
    var jobID = document.getElementById('jobID').innerHTML;
    var xhr = new XMLHttpRequest();
    xhr.open('GET', '/download_directory?jobID=' + encodeURIComponent(jobID), true);
    xhr.responseType = 'blob';

    xhr.onload = function() {
        if (xhr.status === 200) { 
            var blob = xhr.response;
            var link = document.createElement('a');
            link.href = URL.createObjectURL(blob);
            link.download = jobID + '.zip';
            link.click();
        }
    }
    xhr.send();
}

function showModal() {
    var modal = document.getElementById('modal');
    modal.style.display = 'flex';
}

function closeModal() {
    var modal = document.getElementById('modal');
    modal.style.display = 'none';
}

function showPreview(event, filePath) {
    var previewBox = document.getElementById('previewBox');
    previewBox.style.display = 'block';
    previewBox.innerHTML = ''; // Clear previous content

    const filename = filePath.substring(filePath.lastIndexOf('/') + 1);
    const base = filename.endsWith('.html') ? filename.slice(0, -5) : filename;

    var xhr = new XMLHttpRequest();
    xhr.open('GET', '/read_file?path=' + encodeURIComponent(filePath + "/../." + base + ".svg"), true);
    xhr.onreadystatechange = function() {
        if (xhr.readyState === 4 && xhr.status === 200) {
            var fileContent = xhr.responseText;

            var tempWrapper = document.createElement('div');
            tempWrapper.innerHTML = fileContent;

            var svgElement = tempWrapper.querySelector('svg');
            if (svgElement) {
                // Remove fixed height/width if present
                svgElement.removeAttribute('height');
                svgElement.removeAttribute('width');

                previewBox.innerHTML = '';
                previewBox.appendChild(svgElement); // Append the SVG to DOM first so it gets rendered

                requestAnimationFrame(() => {
                    if (!svgElement.hasAttribute('viewBox')) {
                        const bbox = svgElement.getBBox();
                        svgElement.setAttribute('viewBox', `${bbox.x} ${bbox.y} ${bbox.width} ${bbox.height}`);
                    }
                })

                // Scale it to container size
                svgElement.setAttribute('width', '100%');
                svgElement.setAttribute('height', '100%');
                svgElement.setAttribute('preserveAspectRatio', 'xMidYMid meet');
                svgElement.style.display = 'block'; // Ensure it is displayed as a block element
            }

            // Position the preview box near the mouse cursor
            var offsetX = 10; // Adjust X offset from cursor
            var offsetY = 20; // Adjust Y offset from cursor
            previewBox.style.left = (event.pageX + offsetX) + 'px';
            previewBox.style.top = (event.pageY + offsetY) + 'px';
        }
    };
    xhr.send();
}

function hidePreview() {
    var previewBox = document.getElementById('previewBox');
    previewBox.style.display = 'none';
}

// ---------------------------------------------------------------------------------------
// General functions
// ---------------------------------------------------------------------------------------
// Function to set header text based on window width
function widthHeaderText() {
    var windowWidth = window.innerWidth;
    var pageTitle = document.getElementById('page-title');
    if (windowWidth < 750) {
        pageTitle.innerHTML = 'GNAT';
    } else {
        pageTitle.innerHTML = 'Gene Neighbourhood Analysis Tool';
    }
    const header = document.querySelector('header');
    const headerHeight = getComputedStyle(header).height;
    document.documentElement.style.setProperty('--header-height', headerHeight);
}

function tabsText() {
    var windowWidth = window.innerWidth;
    var tabs = document.querySelectorAll('.tab');

    if (windowWidth < 1000) {
        tabs.forEach(function(tab) {
            tab.children[0].innerHTML = tab.getAttribute('data-tab-short');
        })
    } else {
        tabs.forEach(function(tab) {
            tab.children[0].innerHTML = tab.getAttribute('data-tab-long');
        })
    }
}

// Add event listeners
// Run on page load
window.addEventListener('DOMContentLoaded', function() {
    // Set header text based on window width
    widthHeaderText();
    tabsText();
});

// Run on window resize
window.addEventListener('resize', function() {
    // Set header text based on window width
    widthHeaderText();
    tabsText();
});

// Check if dark mode or light mode, and set the theme accordingly (not implemented yet)
if (window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches) {
    // Set dark mode theme
    // TODO: Implement theme toggler
    //document.getElementById('theme-toggle').checked = true;
    document.getElementById('favicon').href = '../static/images/favicon_dark.png';
} else {
    // Set light mode theme
    //document.getElementById('theme-toggle').checked = false;
    document.getElementById('favicon').href = '../static/images/favicon_light.png';
}

// ---------------------------------------------------------------------------------------
// Input functions
// ---------------------------------------------------------------------------------------

// Function to modify upload button text and display trash icon when file is uploaded
function uploadFile(e, inputFileButton, trashIcon) {
    trashIcon.style.display = 'inline';

    // Get the file name
    var fileName = '';
    fileName = e.target.value.split('\\').pop();
    
    // If the file name is too long, truncate it
    if (fileName.length > 20) {
        fileName = fileName.substring(0, 20) + '...';
    }

    // Set the label text
    inputFileButton.nextElementSibling.querySelector('strong').innerHTML = fileName;
}

// Function to reset upload button text and hide the trash icon when the trash icon is clicked
function trashClick(inputFileButton, trashIcon) {
    // Reset the label text
    inputFileButton.nextElementSibling.querySelector('strong').innerHTML = 'Choose file...';

    // Hide the trash icon
    trashIcon.style.display = 'none';

    // Reset the file input
    inputFileButton.value = '';
}

// Function to check if textarea and file upload are both non-empty, and toggle to submit button accordingly
function toggleSubmit(textArea, inputFileButton, submitButton, submitWarning) {
    if (textArea.value === '' || inputFileButton.value === '') {
        submitButton.disabled = false;
        submitButton.classList.remove('disabled-button')
        submitButton.classList.add('enabled-button')
        submitWarning.style.display = 'none';
    } else {
        submitButton.disabled = true;
        submitButton.classList.remove('enabled-button')
        submitButton.classList.add('disabled-button')
        submitWarning.style.display = 'block';
    }
}