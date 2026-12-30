`timescale 1ns/1ps
module tb;
reg [7:0] in_A;
reg [7:0] in_B;
reg [1:0] in_operation;
wire [7:0] out_c_ref, out_c_dut;
RefModule reference(
    .in_A(in_A),
    .in_B(in_B),
    .in_operation(in_operation),
    .out_c(out_c_ref)
);
TopModule candidate(
    .in_A(in_A),
    .in_B(in_B),
    .in_operation(in_operation),
    .out_c(out_c_dut)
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
    if ((out_c_dut !== out_c_ref)) begin
      errors=errors+1;
      if (errors<=6) $display("Mismatch at t=%0t, sample=%0d", $time, samples);
    end
    end
  end
endtask

integer i,j,k;
initial begin
  #1;
  in_A=0; in_B=0; in_operation=0;
 #1;

for(i=0;i<262144;i=i+1) begin {in_operation,in_A,in_B}=i; #2; check(); end
  #2; check(); $finish;
end
initial begin #20000000; $display("TIMEOUT"); $finish; end
final begin $display("Mismatches: %0d in %0d samples", errors, samples); end
endmodule
