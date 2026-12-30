`timescale 1ns/1ps
module tb;
  reg clk=0;
  reg rst_n=0;
  reg pass_request=0;
  wire [7:0] clock_ref;
  wire [7:0] clock_dut;
  wire red_ref;
  wire red_dut;
  wire yellow_ref;
  wire yellow_dut;
  wire green_ref;
  wire green_dut;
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

  RefModule ref_inst(.clk(clk), .rst_n(rst_n), .pass_request(pass_request), .clock(clock_ref), .red(red_ref), .yellow(yellow_ref), .green(green_ref));
  TopModule dut_inst(.clk(clk), .rst_n(rst_n), .pass_request(pass_request), .clock(clock_dut), .red(red_dut), .yellow(yellow_dut), .green(green_dut));

  always #5 clk = ~clk;
  task check;
    begin
      samples=samples+1;
      if (!same(clock_ref, clock_dut, 8) ||
          !same(red_ref, red_dut, 1) ||
          !same(yellow_ref, yellow_dut, 1) ||
          !same(green_ref, green_dut, 1)) begin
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

repeat(240) tick;
// Exercise early, persistent, and late green requests.
pass_request=1; repeat(180) tick; pass_request=0; repeat(90) tick;
repeat(2200) begin tick; pass_request=(rng()%9)==0; end
tick; #1; rst_n=0; #6; rst_n=1;
pass_request=0; repeat(100) tick;
    #12; $finish;
  end
  final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
