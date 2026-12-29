$(document).ready(function () {
  $('#file').on('change',function (){
    // get the file name
    const filename = document.getElementById("file").files[0].name;
    // replace the "Choose file..." label
    $(this).next('.uploadFile__label').html(filename);
  })

  $('#upload').on('click', function () {
    var data = new FormData();
    // TODO: add support to upload multiple files
    $.each($('#file')[0].files, function (i, file) {
      data.append('file-' + i, file);
    });
    var pages = $('#pages').val() ? $('#pages').val() : 1;
    data.append('pages', pages);
    $.ajax({
      url: appRoot + 'files',
      type: 'POST',
      cache: false,
      contentType: false,
      data: data,
      processData: false,
      success: function (data) {
        window.location.replace(appRoot + 'workspaces/' + data['file_id']);
      }
    });
  });
});
