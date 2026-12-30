`timescale 1ns/1ps
module tb;
  reg [3:0] A_in=0;
  reg [3:0] B_in=0;
  reg C_1=0;
  wire [3:0] S_ref;
  wire [3:0] S_dut;
  wire CO_ref;
  wire CO_dut;
  integer errors=0, samples=0;
  integer i,j,k;
  reg [31:0] seed=32'h58ab1e37;
  function automatic [31:0] rng;
    begin seed=seed^(seed<<13); seed=seed^(seed>>17); seed=seed^(seed<<5); rng=seed; end
  endfunction
  // Only X bits in the reference are wildcards; Z must match exactly.
  function automatic same(input [255:0] a,b, input integer n);
    integer bitno;
    begin same=1; for(bitno=0;bitno<n;bitno=bitno+1)
      if(a[bitno] !== 1'bx && a[bitno] !== b[bitno]) same=0;
    end
  endfunction

  RefModule ref_inst(.A_in(A_in), .B_in(B_in), .C_1(C_1), .S(S_ref), .CO(CO_ref));
  TopModule dut_inst(.A_in(A_in), .B_in(B_in), .C_1(C_1), .S(S_dut), .CO(CO_dut));


  task check;
    begin
      samples=samples+1;
      if (!same(S_ref, S_dut, 4) ||
          !same(CO_ref, CO_dut, 1)) begin
        errors=errors+1;
        if(errors<=8) $display("Mismatch at %0t", $time);
      end
      
    end
  endtask


  initial begin

for(i=0;i<512;i=i+1) begin {A_in,B_in,C_1}=i; #2; check; end
    #12; $finish;
  end
  final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
