`timescale 1ns/1ps
module tb;
  reg [7:0] in_A=0;
  reg [7:0] in_B=0;
  reg [1:0] in_operation=0;
  wire [7:0] out_c_ref;
  wire [7:0] out_c_dut;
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

  RefModule ref_inst(.in_A(in_A), .in_B(in_B), .in_operation(in_operation), .out_c(out_c_ref));
  TopModule dut_inst(.in_A(in_A), .in_B(in_B), .in_operation(in_operation), .out_c(out_c_dut));


  task check;
    begin
      samples=samples+1;
      if (!same(out_c_ref, out_c_dut, 8)) begin
        errors=errors+1;
        if(errors<=8) $display("Mismatch at %0t", $time);
      end
      
    end
  endtask


  initial begin


for(i=0;i<4;i=i+1) for(j=0;j<256;j=j+1) for(k=0;k<256;k=k+1) begin
 in_operation=i; in_A=j; in_B=k; #2; check;
end

    #12; $finish;
  end
  final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
