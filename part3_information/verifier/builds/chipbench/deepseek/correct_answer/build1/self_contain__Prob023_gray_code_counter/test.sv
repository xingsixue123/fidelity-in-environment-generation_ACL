`timescale 1ns/1ps
module tb;
  reg clk = 0;
  always #5 clk = ~clk;
  reg rst_n;
  wire [3:0] gray_out_ref;
  wire [3:0] gray_out_dut;
    integer i;
  integer errors = 0;
  integer samples = 0;
  time first_error = 0;
  task check;
    begin
      if (gray_out_ref !== gray_out_dut) begin
        errors = errors + 1;
        if (errors == 1) first_error = $time;
      end
      samples = samples + 1;
    end
  endtask
  RefModule gold (.clk(clk), .rst_n(rst_n), .gray_out(gray_out_ref));
  TopModule dut (.clk(clk), .rst_n(rst_n), .gray_out(gray_out_dut));
  initial begin
    rst_n = 1'b0;
    #1 check;
    @(negedge clk); rst_n=1;
    @(negedge clk); #1 check;
    repeat(120) begin @(negedge clk); #1 check; end
    @(negedge clk); rst_n=0; #1 check;
    @(negedge clk); #1 check;
    @(negedge clk); rst_n=1; #1 check;
    repeat(40) begin @(negedge clk); #1 check; end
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
