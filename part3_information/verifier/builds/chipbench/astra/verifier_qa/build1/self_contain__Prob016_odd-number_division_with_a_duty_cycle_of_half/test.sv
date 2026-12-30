`timescale 1ns/1ps
module tb;
  reg clk_in=0;
  reg rst=0;
  wire clk_out7_ref;
  wire clk_out7_dut;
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

  RefModule ref_inst(.clk_in(clk_in), .rst(rst), .clk_out7(clk_out7_ref));
  TopModule dut_inst(.clk_in(clk_in), .rst(rst), .clk_out7(clk_out7_dut));

  always #5 clk_in = ~clk_in;
  task check;
    begin
      samples=samples+1;
      if (!same(clk_out7_ref, clk_out7_dut, 1)) begin
        errors=errors+1;
        if(errors<=8) $display("Mismatch at %0t", $time);
      end
      
    end
  endtask
  always @(posedge clk_in or negedge clk_in) begin #1; check; end
  always @(negedge rst) begin #1; check; end

  task tick; begin @(negedge clk_in); #2; end endtask

  initial begin

    rst=1; #2; rst=0; #21; rst=1;
repeat(400) tick;
tick; #1; rst=0; #6; rst=1;
repeat(120) tick;
    #12; $finish;
  end
  final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
