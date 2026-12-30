`timescale 1ns/1ps
module tb;
reg [3:0] A_in;
reg [3:0] B_in;
reg C_1;
wire [3:0] S_ref, S_dut;
wire CO_ref, CO_dut;
RefModule reference(
    .A_in(A_in),
    .B_in(B_in),
    .C_1(C_1),
    .S(S_ref),
    .CO(CO_ref)
);
TopModule candidate(
    .A_in(A_in),
    .B_in(B_in),
    .C_1(C_1),
    .S(S_dut),
    .CO(CO_dut)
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
    if ((S_dut !== S_ref) ||
        (CO_dut !== CO_ref)) begin
      errors=errors+1;
      if (errors<=6) $display("Mismatch at t=%0t, sample=%0d", $time, samples);
    end
    end
  end
endtask

integer i,j,k;
initial begin
  #1;
  A_in=0; B_in=0; C_1=0;
 #1;

for(i=0;i<512;i=i+1) begin {A_in,B_in,C_1}=i; #2; check(); end
  #2; check(); $finish;
end
initial begin #20000000; $display("TIMEOUT"); $finish; end
final begin $display("Mismatches: %0d in %0d samples", errors, samples); end
endmodule
