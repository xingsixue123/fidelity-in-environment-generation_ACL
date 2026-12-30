`timescale 1ns/1ps
module tb;
  reg A=0;
  reg B=0;
  reg Ci=0;
  wire D_ref;
  wire D_dut;
  wire Co_ref;
  wire Co_dut;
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

  RefModule ref_inst(.A(A), .B(B), .Ci(Ci), .D(D_ref), .Co(Co_ref));
  TopModule dut_inst(.A(A), .B(B), .Ci(Ci), .D(D_dut), .Co(Co_dut));


  task check;
    begin
      samples=samples+1;
      if (!same(D_ref, D_dut, 1) ||
          !same(Co_ref, Co_dut, 1)) begin
        errors=errors+1;
        if(errors<=8) $display("Mismatch at %0t", $time);
      end
      
    end
  endtask


  initial begin

for(i=0;i<8;i=i+1) begin {A,B,Ci}=i; #2; check; end
repeat(100) begin {A,B,Ci}=rng(); #2; check; end
    #12; $finish;
  end
  final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
