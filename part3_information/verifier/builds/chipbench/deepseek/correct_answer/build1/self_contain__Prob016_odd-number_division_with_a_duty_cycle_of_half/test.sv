`timescale 1ns/1ps
module tb;
  reg clk_in = 0;
  always #5 clk_in = ~clk_in;
  reg rst = 0;
  wire clk_out7_ref, clk_out7_dut;
  integer errors = 0;
  integer samples = 0;
  time first_error = 0;
  task check;
    begin
      if (clk_out7_ref !== clk_out7_dut) begin
        errors = errors + 1;
        if (errors == 1) first_error = $time;
      end
      samples = samples + 1;
    end
  endtask
  RefModule gold (.clk_in(clk_in), .rst(rst), .clk_out7(clk_out7_ref));
  TopModule dut (.clk_in(clk_in), .rst(rst), .clk_out7(clk_out7_dut));
  always @(posedge clk_in or negedge clk_in) begin
    #1 check;
  end
  initial begin
    #1 check;
    #13 rst = 1;
    repeat(300) @(posedge clk_in);
    @(negedge clk_in); rst = 0;
    repeat(3) @(posedge clk_in);
    @(negedge clk_in); rst = 1;
    repeat(30) @(posedge clk_in);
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
