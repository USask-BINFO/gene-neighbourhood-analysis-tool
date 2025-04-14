onmessage = function(e) {
    var filePath = e.data.filePath;

    // Check file size
    var fileSize = e.data.fileSize;

    // Perform the file loading using XMLHttpRequest
    var xhr = new XMLHttpRequest();
    xhr.open('GET', '/read_file?path=' + encodeURIComponent(filePath), true);


    xhr.onreadystatechange = function() {
        if (xhr.readyState === 4 && xhr.status === 200) {
            var fileContent = xhr.responseText;
            
            // Send the file content back to the main thread
            postMessage({ fileContent: fileContent });
        }
    };
    
    xhr.send();
}