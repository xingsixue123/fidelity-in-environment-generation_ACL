`timescale 1ns/1ps
module tb;
  reg clk_fast=0;
  reg clk_slow=0;
  reg rst_n=0;
  reg data_in=0;
  wire data_out_ref;
  wire data_out_dut;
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

  RefModule ref_inst(.clk_fast(clk_fast), .clk_slow(clk_slow), .rst_n(rst_n), .data_in(data_in), .data_out(data_out_ref));
  TopModule dut_inst(.clk_fast(clk_fast), .clk_slow(clk_slow), .rst_n(rst_n), .data_in(data_in), .data_out(data_out_dut));

  always #5 clk_fast = ~clk_fast;
  always #50 clk_slow = ~clk_slow;
  task check;
    begin
      samples=samples+1;
      if (!same(data_out_ref, data_out_dut, 1)) begin
        errors=errors+1;
        if(errors<=8) $display("Mismatch at %0t", $time);
      end
      
    end
  endtask
  always @(posedge clk_fast or negedge clk_fast or posedge clk_slow or negedge clk_slow) begin #1; check; end
  always @(negedge rst_n) begin #1; check; end

  task tick; begin @(negedge clk_fast); #2; end endtask

  initial begin

    rst_n=1; #2; rst_n=0; #21; rst_n=1;

repeat(40) tick;
for(i=0;i<80;i=i+1) begin
 data_in=1; tick; data_in=0;
 k=45+rng()%35; repeat(k) tick;
end
tick; #1; rst_n=0; #6; rst_n=1;
repeat(80) tick;
    #12; $finish;
  end
  final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
