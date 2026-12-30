`timescale 1ns/1ps
module tb;
reg A;
reg B;
reg Ci;
wire D_ref, D_dut;
wire Co_ref, Co_dut;
RefModule reference(
    .A(A),
    .B(B),
    .Ci(Ci),
    .D(D_ref),
    .Co(Co_ref)
);
TopModule candidate(
    .A(A),
    .B(B),
    .Ci(Ci),
    .D(D_dut),
    .Co(Co_dut)
);
integer errors=0, samples=0;
reg checking=1;
reg [31:0] rng=32'hc0ffee37;
function automatic [31:0] rnd;
  begin
    rng=rng^(rng<<13); rng=rng^(rng>>17); rng=rng^(rng<<5); rnd=rng;
  end
endfunction
task check;
  begin
    if(checking) begin
    samples=samples+1;
    if ((D_dut !== D_ref) ||
        (Co_dut !== Co_ref)) begin
      errors=errors+1;
      if (errors<=6) $display("Mismatch at t=%0t, sample=%0d", $time, samples);
    end
    end
  end
endtask

integer i,j,k;
initial begin
  #1;
  A=0; B=0; Ci=0;
 #1;

for(i=0;i<64;i=i+1) begin {A,B,Ci}=(i<8)?i:rnd(); #2; check(); end
  #2; check(); $finish;
end
initial begin #20000000; $display("TIMEOUT"); $finish; end
final begin $display("Mismatches: %0d in %0d samples", errors, samples); end
endmodule
