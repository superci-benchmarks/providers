#!/bin/bash
# the machine and the versions
case "$(uname -s)" in
  Linux) lscpu | grep -E '^(Model name|CPU\(s\))' ;;
  Darwin) sysctl -n machdep.cpu.brand_string hw.ncpu ;;
  *) powershell.exe -NoProfile -Command '(Get-CimInstance Win32_Processor | Select-Object -First 1).Name; [Environment]::ProcessorCount' ;;
esac
echo "$ImageOS $ImageVersion"; git --version
