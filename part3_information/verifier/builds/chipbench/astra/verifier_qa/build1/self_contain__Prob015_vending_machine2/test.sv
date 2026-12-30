`timescale 1ns/1ps
module tb;
  reg clk=0;
  reg rst=0;
  reg d1=0;
  reg d2=0;
  reg sel=0;
  wire out1_ref;
  wire out1_dut;
  wire out2_ref;
  wire out2_dut;
  wire out3_ref;
  wire out3_dut;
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

  RefModule ref_inst(.clk(clk), .rst(rst), .d1(d1), .d2(d2), .sel(sel), .out1(out1_ref), .out2(out2_ref), .out3(out3_ref));
  TopModule dut_inst(.clk(clk), .rst(rst), .d1(d1), .d2(d2), .sel(sel), .out1(out1_dut), .out2(out2_dut), .out3(out3_dut));

  always #5 clk = ~clk;
  task check;
    begin
      samples=samples+1;
      if (!same(out1_ref, out1_dut, 1) ||
          !same(out2_ref, out2_dut, 1) ||
          !same(out3_ref, out3_dut, 1)) begin
        errors=errors+1;
        if(errors<=8) $display("Mismatch at %0t", $time);
      end
      
    end
  endtask
  always @(posedge clk or negedge clk) begin #1; check; end
  always @(negedge rst) begin #1; check; end

  task tick; begin @(negedge clk); #2; end endtask

  initial begin

    rst=1; #2; rst=0; #21; rst=1;

d1=1; repeat(24) tick; d1=0; d2=1; repeat(24) tick;
sel=1; repeat(24) tick; d1=1; repeat(24) tick;
repeat(2000) begin tick; {d1,d2,sel}=rng(); end
tick; #1; rst=0; #6; rst=1;
repeat(20) tick;
    #12; $finish;
  end
  final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
