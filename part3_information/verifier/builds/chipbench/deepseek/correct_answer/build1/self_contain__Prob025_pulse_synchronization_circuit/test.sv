`timescale 1ns/1ps
module tb;
  reg clk_fast = 0;
  reg clk_slow = 0;
  always #5 clk_fast = ~clk_fast;
  always #50 clk_slow = ~clk_slow;
  reg rst_n = 0;
  reg data_in = 0;
  wire data_out_ref, data_out_dut;
  integer errors = 0;
  integer samples = 0;
  time first_error = 0;
  task check;
    begin
      if (data_out_ref !== data_out_dut) begin
        errors = errors + 1;
        if (errors == 1) first_error = $time;
      end
      samples = samples + 1;
    end
  endtask
  RefModule gold (.clk_fast(clk_fast), .clk_slow(clk_slow), .rst_n(rst_n),
                 .data_in(data_in), .data_out(data_out_ref));
  TopModule dut (.clk_fast(clk_fast), .clk_slow(clk_slow), .rst_n(rst_n),
                 .data_in(data_in), .data_out(data_out_dut));
  always @(posedge clk_fast or negedge clk_fast or posedge clk_slow or negedge clk_slow) begin
    #1 check;
  end
  initial begin
    integer i;
    data_in = 0; rst_n = 0;
    #1 check;
    #13 rst_n = 1;
    for (i=0; i<50; i=i+1) begin
      repeat(18) @(negedge clk_fast);
      data_in = 1;
      @(negedge clk_fast);
      data_in = 0;
    end
    repeat(30) @(negedge clk_fast);
    rst_n = 0;
    #1 check;
    repeat(5) @(negedge clk_fast);
    rst_n = 1;
    repeat(20) @(negedge clk_fast);
    $finish;
  end
  final begin
    if (errors != 0) $display("Hint: first mismatch at %0t", first_error);
    $display("Mismatches: %0d in %0d samples", errors, samples);
  end
  initial begin
    #200000;
    $display("TIMEOUT");
    $finish;
  end
endmodule
