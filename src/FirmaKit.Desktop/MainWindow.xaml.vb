Imports Microsoft.Web.WebView2.Core
Imports Microsoft.Win32
Imports System.IO
Imports System.Net.Http
Imports System.Net.Http.Json
Imports System.Text.Json

Public Class MainWindow
    Private ReadOnly _http As New HttpClient()
    Private _backendBaseUrl As String = "http://127.0.0.1:8106"
    Private _spidSessionId As String = String.Empty

    Public Sub New()
        InitializeComponent()
        _http.Timeout = TimeSpan.FromSeconds(60)

        AddHandler BtnBrowsePdf.Click, AddressOf OnBrowsePdf
        AddHandler BtnSpidLogin.Click, AddressOf OnSpidLogin
        AddHandler BtnStartSign.Click, AddressOf OnStartSign
        AddHandler Loaded, AddressOf OnLoaded
    End Sub

    Private Async Sub OnLoaded(sender As Object, e As RoutedEventArgs)
        Await Browser.EnsureCoreWebView2Async()
        AddHandler Browser.CoreWebView2.NavigationCompleted, AddressOf OnBrowserNavigationCompleted
    End Sub

    Private Sub OnBrowsePdf(sender As Object, e As RoutedEventArgs)
        Dim dlg As New OpenFileDialog() With {
            .Filter = "PDF files (*.pdf)|*.pdf",
            .Multiselect = False
        }

        If dlg.ShowDialog() Then
            TxtPdfPath.Text = dlg.FileName
        End If
    End Sub

    Private Async Sub OnSpidLogin(sender As Object, e As RoutedEventArgs)
        Try
            TxtOperationStatus.Text = "Richiesta URL SPID..."
            Dim response = Await _http.GetFromJsonAsync(Of SpidLoginResponse)($"{_backendBaseUrl}/auth/spid/login-url")
            If response Is Nothing OrElse String.IsNullOrWhiteSpace(response.login_url) Then
                TxtOperationStatus.Text = "Errore: URL SPID non disponibile"
                Return
            End If

            Browser.CoreWebView2.Navigate(response.login_url)
            TxtOperationStatus.Text = "Login SPID avviato"
        Catch ex As Exception
            TxtOperationStatus.Text = $"Errore SPID: {ex.Message}"
        End Try
    End Sub

    Private Async Sub OnStartSign(sender As Object, e As RoutedEventArgs)
        If String.IsNullOrWhiteSpace(TxtPdfPath.Text) OrElse Not File.Exists(TxtPdfPath.Text) Then
            TxtOperationStatus.Text = "Seleziona un PDF valido"
            Return
        End If

        If String.IsNullOrWhiteSpace(_spidSessionId) Then
            TxtOperationStatus.Text = "Effettua prima autenticazione SPID"
            Return
        End If

        Try
            Dim signatureType = If(RdoFea.IsChecked.GetValueOrDefault(False), "FEA", "QES")
            TxtOperationStatus.Text = $"Avvio firma {signatureType}..."

            Using content As New MultipartFormDataContent()
                content.Add(New StringContent(_spidSessionId), "spid_session_id")
                content.Add(New StringContent(signatureType), "signature_type")

                Dim fileBytes = Await File.ReadAllBytesAsync(TxtPdfPath.Text)
                Dim fileContent = New ByteArrayContent(fileBytes)
                fileContent.Headers.ContentType = New Headers.MediaTypeHeaderValue("application/pdf")
                content.Add(fileContent, "pdf_file", Path.GetFileName(TxtPdfPath.Text))

                Dim response = Await _http.PostAsync($"{_backendBaseUrl}/signature/start", content)
                Dim body = Await response.Content.ReadAsStringAsync()

                If Not response.IsSuccessStatusCode Then
                    TxtOperationStatus.Text = $"Errore backend: {body}"
                    Return
                End If

                Dim result = JsonSerializer.Deserialize(Of StartSignResponse)(body)
                If result Is Nothing Then
                    TxtOperationStatus.Text = "Risposta non valida dal backend"
                    Return
                End If

                If signatureType = "QES" AndAlso Not String.IsNullOrWhiteSpace(result.redirect_url) Then
                    Browser.CoreWebView2.Navigate(result.redirect_url)
                    TxtOperationStatus.Text = "Redirect QTSP aperto"
                Else
                    TxtOperationStatus.Text = $"FEA avviata. Transaction ID: {result.transaction_id}"
                End If
            End Using
        Catch ex As Exception
            TxtOperationStatus.Text = $"Errore firma: {ex.Message}"
        End Try
    End Sub

    Private Async Sub OnBrowserNavigationCompleted(sender As Object, e As CoreWebView2NavigationCompletedEventArgs)
        If Not e.IsSuccess Then
            Return
        End If

        Dim url = Browser.Source.ToString()
        If url.Contains("spid/callback", StringComparison.OrdinalIgnoreCase) Then
            Try
                Dim callbackUri As New Uri(url)
                Dim query = callbackUri.Query.TrimStart("?"c)
                Dim parts = query.Split("&"c, StringSplitOptions.RemoveEmptyEntries)

                Dim code As String = String.Empty
                Dim state As String = String.Empty

                For Each part In parts
                    Dim kv = part.Split("="c, 2)
                    If kv.Length <> 2 Then
                        Continue For
                    End If

                    Dim key = Uri.UnescapeDataString(kv(0))
                    Dim value = Uri.UnescapeDataString(kv(1))
                    If key.Equals("code", StringComparison.OrdinalIgnoreCase) Then
                        code = value
                    ElseIf key.Equals("state", StringComparison.OrdinalIgnoreCase) Then
                        state = value
                    End If
                Next

                If String.IsNullOrWhiteSpace(code) OrElse String.IsNullOrWhiteSpace(state) Then
                    TxtSpidResult.Text = "Callback SPID senza code/state"
                    Return
                End If

                Dim callbackResponse = Await _http.GetFromJsonAsync(Of SpidCallbackResponse)(
                    $"{_backendBaseUrl}/auth/spid/callback?code={Uri.EscapeDataString(code)}&state={Uri.EscapeDataString(state)}"
                )

                Dim json = callbackResponse
                If json IsNot Nothing Then
                    _spidSessionId = json.spid_session_id
                    TxtSpidResult.Text = $"Autenticato: {json.user_display_name} - Sessione {_spidSessionId}"
                End If
            Catch
                TxtSpidResult.Text = "Autenticazione completata (leggi dati dal backend)"
            End Try
        End If
    End Sub

    Private Class SpidLoginResponse
        Public Property login_url As String = String.Empty
    End Class

    Private Class SpidCallbackResponse
        Public Property spid_session_id As String = String.Empty
        Public Property user_display_name As String = String.Empty
    End Class

    Private Class StartSignResponse
        Public Property transaction_id As String = String.Empty
        Public Property signature_type As String = String.Empty
        Public Property redirect_url As String = String.Empty
    End Class
End Class
