' Runs a program with no window at all (powershell -WindowStyle Hidden still flashes a console briefly).
' Used by Linguify's scheduled tasks:  wscript.exe run_hidden.vbs <program> [arguments...]
' Waits for the program to finish and returns its exit code, so Task Scheduler sees failures.
Dim args, cmd, i, a
Set args = WScript.Arguments
If args.Count = 0 Then WScript.Quit 1
cmd = ""
For i = 0 To args.Count - 1
    a = args(i)
    If InStr(a, " ") > 0 Then a = """" & a & """"
    cmd = cmd & a & " "
Next
WScript.Quit CreateObject("WScript.Shell").Run(Trim(cmd), 0, True)
