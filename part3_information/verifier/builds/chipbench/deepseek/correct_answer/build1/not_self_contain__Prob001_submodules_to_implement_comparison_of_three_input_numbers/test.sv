`timescale 1ns/1ps
module tb;
  reg clk = 0;
  always #5 clk = ~clk;
  reg rst_n;
  reg [7:0] a;
  reg [7:0] b;
  reg [7:0] c;
  wire [7:0] d_ref;
  wire [7:0] d_dut;
    integer i;
  integer errors = 0;
  integer samples = 0;
  time first_error = 0;
  task check;
    begin
      if (d_ref !== d_dut) begin
        errors = errors + 1;
        if (errors == 1) first_error = $time;
      end
      samples = samples + 1;
    end
  endtask
  RefModule gold (.clk(clk), .rst_n(rst_n), .a(a), .b(b), .c(c), .d(d_ref));
  TopModule dut (.clk(clk), .rst_n(rst_n), .a(a), .b(b), .c(c), .d(d_dut));
  initial begin
    rst_n = 1'b0;
    a = 8'd0;
    b = 8'd0;
    c = 8'd0;
    a=8'd0; b=8'd0; c=8'd0;
    #1 check;
    @(negedge clk); rst_n=1;
    @(negedge clk); #1 check;
    for (i=0;i<250;i=i+1) begin
      @(negedge clk);
      a=$urandom; b=$urandom; c=$urandom;
      #1 check;
    end
    @(negedge clk); rst_n=0; a=8'hff; b=8'h00; c=8'h55; #1 check;
    @(negedge clk); #1 check;
    @(negedge clk); rst_n=1; #1 check;
    repeat(10) begin @(negedge clk); a=$urandom; b=$urandom; c=$urandom; #1 check; end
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
