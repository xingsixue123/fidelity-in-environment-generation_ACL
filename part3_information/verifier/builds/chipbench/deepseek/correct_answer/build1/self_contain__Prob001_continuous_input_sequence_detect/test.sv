`timescale 1ns/1ps
module tb;
  reg clk = 0;
  always #5 clk = ~clk;
  reg rst_n;
  reg a;
  wire match_ref;
  wire match_dut;
    integer i;
  integer errors = 0;
  integer samples = 0;
  time first_error = 0;
  task check;
    begin
      if (match_ref !== match_dut) begin
        errors = errors + 1;
        if (errors == 1) first_error = $time;
      end
      samples = samples + 1;
    end
  endtask
  RefModule gold (.clk(clk), .rst_n(rst_n), .a(a), .match(match_ref));
  TopModule dut (.clk(clk), .rst_n(rst_n), .a(a), .match(match_dut));
  initial begin
    rst_n = 1'b0;
    a = 1'b0;
    a=0; #1 check;
    @(negedge clk); rst_n=1;
    @(negedge clk); #1 check;
    for (i=0;i<400;i=i+1) begin
      @(negedge clk);
      if (i==100) a=0; else if (i==101) a=1; else if (i==102) a=1; else if (i==103) a=1; else if (i==104) a=0; else if (i==105) a=0; else if (i==106) a=0; else if (i==107) a=1; else a=$urandom;
      #1 check;
    end
    @(negedge clk); rst_n=0; #1 check;
    @(negedge clk); #1 check;
    @(negedge clk); rst_n=1; #1 check;
    repeat(20) begin @(negedge clk); a=$urandom; #1 check; end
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
