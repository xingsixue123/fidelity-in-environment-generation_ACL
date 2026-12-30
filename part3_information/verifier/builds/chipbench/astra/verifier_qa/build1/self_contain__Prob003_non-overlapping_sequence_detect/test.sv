`timescale 1ns/1ps
module tb;
  reg clk=0;
  reg rst_n=0;
  reg data=0;
  wire match_ref;
  wire match_dut;
  wire not_match_ref;
  wire not_match_dut;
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

  RefModule ref_inst(.clk(clk), .rst_n(rst_n), .data(data), .match(match_ref), .not_match(not_match_ref));
  TopModule dut_inst(.clk(clk), .rst_n(rst_n), .data(data), .match(match_dut), .not_match(not_match_dut));

  always #5 clk = ~clk;
  task check;
    begin
      samples=samples+1;
      if (!same(match_ref, match_dut, 1) ||
          !same(not_match_ref, not_match_dut, 1)) begin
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

// Begin groups immediately at the first post-reset edge.
for(i=0;i<64;i=i+1) for(j=5;j>=0;j=j-1) begin data=(i>>j)&1; tick; end
repeat(600) begin data=rng(); tick; end
tick; #1; rst_n=0; #6; rst_n=1;
repeat(60) begin data=0; tick; end
    #12; $finish;
  end
  final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
