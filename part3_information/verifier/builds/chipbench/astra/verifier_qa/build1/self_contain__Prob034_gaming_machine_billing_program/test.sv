`timescale 1ns/1ps
module tb;
  reg clk=0;
  reg rst_n=0;
  reg [9:0] money=0;
  reg set=0;
  reg boost=0;
  wire [9:0] remain_ref;
  wire [9:0] remain_dut;
  wire yellow_ref;
  wire yellow_dut;
  wire red_ref;
  wire red_dut;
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

  RefModule ref_inst(.clk(clk), .rst_n(rst_n), .money(money), .set(set), .boost(boost), .remain(remain_ref), .yellow(yellow_ref), .red(red_ref));
  TopModule dut_inst(.clk(clk), .rst_n(rst_n), .money(money), .set(set), .boost(boost), .remain(remain_dut), .yellow(yellow_dut), .red(red_dut));

  always #5 clk = ~clk;
  task check;
    begin
      samples=samples+1;
      if (!same(remain_ref, remain_dut, 10) ||
          !same(yellow_ref, yellow_dut, 1) ||
          !same(red_ref, red_dut, 1)) begin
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

repeat(3) tick;
for(i=0;i<14;i=i+1) begin set=1; money=i; tick; set=0; boost=i%2; repeat(20) tick; end
set=1; money=1023; repeat(6) tick; set=0;
repeat(2500) begin tick; set=(rng()%4)==0; boost=rng(); money=rng(); end
tick; #1; rst_n=0; #6; rst_n=1;
set=0; repeat(10) tick;
    #12; $finish;
  end
  final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
