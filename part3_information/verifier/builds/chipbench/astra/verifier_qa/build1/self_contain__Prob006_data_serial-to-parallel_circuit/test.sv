`timescale 1ns/1ps
module tb;
  reg clk=0;
  reg rst_n=0;
  reg valid_a=0;
  reg data_a=0;
  wire ready_a_ref;
  wire ready_a_dut;
  wire valid_b_ref;
  wire valid_b_dut;
  wire [5:0] data_b_ref;
  wire [5:0] data_b_dut;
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

  RefModule ref_inst(.clk(clk), .rst_n(rst_n), .valid_a(valid_a), .data_a(data_a), .ready_a(ready_a_ref), .valid_b(valid_b_ref), .data_b(data_b_ref));
  TopModule dut_inst(.clk(clk), .rst_n(rst_n), .valid_a(valid_a), .data_a(data_a), .ready_a(ready_a_dut), .valid_b(valid_b_dut), .data_b(data_b_dut));

  always #5 clk = ~clk;
  task check;
    begin
      samples=samples+1;
      if (!same(ready_a_ref, ready_a_dut, 1) ||
          !same(valid_b_ref, valid_b_dut, 1) ||
          !same(data_b_ref, data_b_dut, 6)) begin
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

valid_a=1; data_a=1;
repeat(50) tick;
for(i=0;i<64;i=i+1) for(j=0;j<6;j=j+1) begin tick; data_a=(i>>j)&1; end
repeat(2000) begin tick; valid_a=(rng()%4)!=0; data_a=rng(); end
tick; #1; rst_n=0; #6; rst_n=1;
valid_a=1; repeat(30) tick;
    #12; $finish;
  end
  final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
