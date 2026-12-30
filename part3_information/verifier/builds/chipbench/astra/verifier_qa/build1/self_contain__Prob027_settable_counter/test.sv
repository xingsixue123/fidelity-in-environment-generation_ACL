`timescale 1ns/1ps
module tb;
  reg clk=0;
  reg rst_n=0;
  reg set=0;
  reg [3:0] set_num=0;
  wire zero_ref;
  wire zero_dut;
  wire [3:0] number_ref;
  wire [3:0] number_dut;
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

  RefModule ref_inst(.clk(clk), .rst_n(rst_n), .set(set), .set_num(set_num), .zero(zero_ref), .number(number_ref));
  TopModule dut_inst(.clk(clk), .rst_n(rst_n), .set(set), .set_num(set_num), .zero(zero_dut), .number(number_dut));

  always #5 clk = ~clk;
  task check;
    begin
      samples=samples+1;
      if (!same(zero_ref, zero_dut, 1) ||
          !same(number_ref, number_dut, 4)) begin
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

repeat(40) tick;
for(i=0;i<16;i=i+1) begin tick; set=1; set_num=i; tick; set=0; repeat(18) tick; end
repeat(1000) begin tick; set=(rng()%3)==0; set_num=rng(); end
tick; #1; rst_n=0; #6; rst_n=1;
repeat(20) tick;
    #12; $finish;
  end
  final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
