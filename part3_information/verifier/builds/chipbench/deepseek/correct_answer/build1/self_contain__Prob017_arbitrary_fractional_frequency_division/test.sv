`timescale 1ns/1ps
module tb;
  reg clk_in = 0;
  always #5 clk_in = ~clk_in;
  reg rst;
  wire clk_out_ref;
  wire clk_out_dut;
    integer i;
  integer errors = 0;
  integer samples = 0;
  time first_error = 0;
  task check;
    begin
      if (clk_out_ref !== clk_out_dut) begin
        errors = errors + 1;
        if (errors == 1) first_error = $time;
      end
      samples = samples + 1;
    end
  endtask
  RefModule gold (.clk_in(clk_in), .rst(rst), .clk_out(clk_out_ref));
  TopModule dut (.clk_in(clk_in), .rst(rst), .clk_out(clk_out_dut));
  initial begin
    rst = 1'b0;
    #1 check;
    @(negedge clk_in); rst=1;
    @(negedge clk_in); #1 check;
    repeat(300) begin @(negedge clk_in); #1 check; end
    @(negedge clk_in); rst=0; #1 check;
    repeat(5) begin @(negedge clk_in); #1 check; end
    @(negedge clk_in); rst=1; #1 check;
    repeat(100) begin @(negedge clk_in); #1 check; end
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
