`timescale 1ns/1ps
module tb;
  reg clk=0;
  reg rst_n=0;
  reg [7:0] a=0;
  reg [7:0] b=0;
  reg [7:0] c=0;
  wire [7:0] d_ref;
  wire [7:0] d_dut;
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

  RefModule ref_inst(.clk(clk), .rst_n(rst_n), .a(a), .b(b), .c(c), .d(d_ref));
  TopModule dut_inst(.clk(clk), .rst_n(rst_n), .a(a), .b(b), .c(c), .d(d_dut));

  always #5 clk = ~clk;
  task check;
    begin
      samples=samples+1;
      if (!same(d_ref, d_dut, 8)) begin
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

for(i=0;i<256;i=i+1) begin
 tick; a=i; b=255; c=255;
 tick; a=255; b=i; c=255;
 tick; a=255; b=255; c=i;
 tick; a=i; b=i; c=i;
end
repeat(1600) begin tick; a=rng(); b=rng(); c=rng(); end
tick; #1; rst_n=0; #6; rst_n=1;
repeat(10) tick;
    #12; $finish;
  end
  final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
