`timescale 1ns/1ps
module tb;
  reg clk = 0;
  always #5 clk = ~clk;
  reg rst_n;
  reg [3:0] mul_a;
  reg [3:0] mul_b;
  wire [7:0] mul_out_ref;
  wire [7:0] mul_out_dut;
    integer i;
  integer errors = 0;
  integer samples = 0;
  time first_error = 0;
  task check;
    begin
      if (mul_out_ref !== mul_out_dut) begin
        errors = errors + 1;
        if (errors == 1) first_error = $time;
      end
      samples = samples + 1;
    end
  endtask
  RefModule gold (.clk(clk), .rst_n(rst_n), .mul_a(mul_a), .mul_b(mul_b), .mul_out(mul_out_ref));
  TopModule dut (.clk(clk), .rst_n(rst_n), .mul_a(mul_a), .mul_b(mul_b), .mul_out(mul_out_dut));
  initial begin
    rst_n = 1'b0;
    mul_a = 4'd0;
    mul_b = 4'd0;
    mul_a=0; mul_b=0; #1 check;
    @(negedge clk); rst_n=1;
    @(negedge clk); #1 check;
    for (i=0;i<400;i=i+1) begin
      @(negedge clk);
      mul_a=$urandom; mul_b=$urandom;
      #1 check;
    end
    @(negedge clk); rst_n=0; #1 check;
    @(negedge clk); #1 check;
    @(negedge clk); rst_n=1; #1 check;
    repeat(30) begin @(negedge clk); mul_a=$urandom; mul_b=$urandom; #1 check; end
    $finish;
  end
  final begin
    if (errors != 0) $display("Hint: first mismatch at %0t", first_error);
    $display("Mismatches: %0d in %0d samples", errors, samples);
  end
  initial begin
    #100000;
    $display("TIMEOUT");
    $finish;
  end
endmodule
