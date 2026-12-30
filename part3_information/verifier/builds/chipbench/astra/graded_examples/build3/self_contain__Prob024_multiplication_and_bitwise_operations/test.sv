`timescale 1ns/1ps
module tb;
reg [7:0] A;
wire [15:0] B_ref, B_dut;
RefModule reference(
    .A(A),
    .B(B_ref)
);
TopModule candidate(
    .A(A),
    .B(B_dut)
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
    if ((B_dut !== B_ref)) begin
      errors=errors+1;
      if (errors<=6) $display("Mismatch at t=%0t, sample=%0d", $time, samples);
    end
    end
  end
endtask

integer i,j,k;
initial begin
  #1;
  A=0;
 #1;

for(i=0;i<256;i=i+1) begin A=i; #2; check(); end
  #2; check(); $finish;
end
initial begin #20000000; $display("TIMEOUT"); $finish; end
final begin $display("Mismatches: %0d in %0d samples", errors, samples); end
endmodule
