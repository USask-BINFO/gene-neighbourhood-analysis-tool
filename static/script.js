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

var recentlyViewedFiles = []

function loadFile(filePath) {
    var xhr = new XMLHttpRequest();
    xhr.open('GET', '/read_file?path=' + encodeURIComponent(filePath), true);
    xhr.onreadystatechange = function() {
        if (xhr.readyState === 4 && xhr.status === 200) {
            var fileContent = xhr.responseText;
            // Load the content into the iframe
            var iframe = document.getElementById('file-content').querySelector('iframe');
            fileContainerDiv = document.getElementById('file-content');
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
            var iframe = document.getElementById('file-content').querySelector('iframe');
            var iframeDocument = iframe.contentDocument || iframe.contentWindow.document;
            iframeDocument.open();
            iframeDocument.write(fileContent);
            iframeDocument.close();
        }
    };
    xhr.send();

    // Add file path to hidden <p> element
    document.getElementById('loaded-path').innerHTML = filePath;

    // Update the recency list
    if (!recentlyViewedFiles.includes(filePath)) {
        recentlyViewedFiles.unshift(filePath);
        if (recentlyViewedFiles.length > 10) {
            recentlyViewedFiles.pop();
        }
    }

    updateRecency();
}

function updateRecency() {
    // Set all files to black (default)
    var fileItems = document.querySelectorAll('.file-line');

    fileItems.forEach(function(item) {
        item.style.color = 'black';
    })

    // Set files in recency list to purple like a visited hyperlink
    for (var i = 0; i < recentlyViewedFiles.length; i++) {
        var fileName = recentlyViewedFiles[i].split('/')[recentlyViewedFiles[i].split('/').length - 1]
        var fileItem = document.querySelector('.file-line[file-id="' + fileName + '"]');
        if (fileItem) {
            if (i == 0) { fileItem.style.color = 'green'; }        // Set current file (first file in recency list) to green to differentiate it from the other files
            else { fileItem.style.color = 'purple'; }
        }
    }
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

// ---------------------------------------------------------------------------------------
// General functions
// ---------------------------------------------------------------------------------------
// Function to set header text based on window width
function widthHeaderText() {
    var windowWidth = window.innerWidth;
    var pageTitle = document.getElementById('page-title');
    if (windowWidth < 665) {
        pageTitle.innerHTML = 'GNAT';
    } else {
        pageTitle.innerHTML = 'Gene Neighbourhood Analysis Tool';
    }
    const header = document.querySelector('header');
    const headerHeight = getComputedStyle(header).height;
    document.documentElement.style.setProperty('--header-height', headerHeight);
}

// Add event listeners
// Run on page load
window.addEventListener('DOMContentLoaded', function() {
    // Set header text based on window width
    widthHeaderText();
});

// Run on window resize
window.addEventListener('resize', function() {
    // Set header text based on window width
    widthHeaderText();
});

// Check if dark mode or light mode, and set the theme accordingly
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
    trashIcon.style.display = 'block';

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