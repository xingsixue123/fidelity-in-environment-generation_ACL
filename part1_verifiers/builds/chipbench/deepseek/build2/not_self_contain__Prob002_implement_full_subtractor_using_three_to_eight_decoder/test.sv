`timescale 1ns/1ps
module tb;
  reg A,B,Ci; wire D_r,Co_r,D_d,Co_d;
  integer errors=0,samples=0,i,k;
  RefModule r(.A(A),.B(B),.Ci(Ci),.D(D_r),.Co(Co_r));
  TopModule d(.A(A),.B(B),.Ci(Ci),.D(D_d),.Co(Co_d));
  task automatic apply; input aa,bb,cc; begin A=aa;B=bb;Ci=cc; #1; samples=samples+1;
    if({D_r,Co_r}!=={D_d,Co_d}) begin errors=errors+1; if(errors<8) $display("Mismatch A=%b B=%b Ci=%b ref=%b%b dut=%b%b",aa,bb,cc,D_r,Co_r,D_d,Co_d); end
  end endtask
  initial begin
    A=0;B=0;Ci=0;
    for(i=0;i<8;i=i+1) apply(i[2],i[1],i[0]);
    for(k=0;k<1000;k=k+1) apply($urandom,$urandom,$urandom);
    $finish;
  end
  final begin
    $display("Mismatches: %0d in %0d samples", errors, samples);
  end
endmodule
