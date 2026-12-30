`timescale 1ns/1ps
module tb;
  reg clk=0;
  reg rst_n=0;
  reg [3:0] mul_a=0;
  reg [3:0] mul_b=0;
  wire [7:0] mul_out_ref;
  wire [7:0] mul_out_dut;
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

  RefModule ref_inst(.clk(clk), .rst_n(rst_n), .mul_a(mul_a), .mul_b(mul_b), .mul_out(mul_out_ref));
  TopModule dut_inst(.clk(clk), .rst_n(rst_n), .mul_a(mul_a), .mul_b(mul_b), .mul_out(mul_out_dut));

  always #5 clk = ~clk;
  task check;
    begin
      samples=samples+1;
      if (!same(mul_out_ref, mul_out_dut, 8)) begin
        errors=errors+1;
        if(errors<=8) $display("Mismatch at %0t", $time);
      end
      
    end
  endtask
  always @(posedge clk or negedge clk) begin #1; check; end
  always @(negedge rst_n) begin #1; check; end

  task tick; begin @(negedge clk); #2; end endtask

  initial begin

    rst_n=1; #2; rst_n=0; #21; rst_n=1;

for(i=0;i<256;i=i+1) begin tick; {mul_a,mul_b}=i; end
repeat(1000) begin tick; mul_a=rng(); mul_b=rng(); end
tick; mul_a=0; mul_b=0; repeat(3) tick;
tick; #1; rst_n=0; #6; rst_n=1;
repeat(3) tick; mul_a=15; mul_b=15; repeat(5) tick;
    #12; $finish;
  end
  final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
