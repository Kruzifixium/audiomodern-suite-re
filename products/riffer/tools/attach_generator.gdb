set pagination off
set confirm off
set verbose off
set $hits = 0
break *0x560cd1c1dae0
commands
  silent
  set $hits = $hits + 1
  printf "GEN_HIT=%d pc=0x%lx rdi=0x%lx rsi=0x%lx rdx=0x%lx rcx=0x%lx r8=0x%lx r9=0x%lx\\n", $hits,$pc,$rdi,$rsi,$rdx,$rcx,$r8,$r9
  x/24gx $rdx
  x/24wx $rdx
  bt 8
  if $hits >= 2
    detach
    quit
  end
  continue
end
continue
