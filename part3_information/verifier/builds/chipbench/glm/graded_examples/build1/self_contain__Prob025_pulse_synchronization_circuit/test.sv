`timescale 1ns/1ns
module tb;
  reg clk_fast = 0;
  reg clk_slow = 0;
  reg rst_n;
  reg data_in;
  wire data_out_ref;
  wire data_out_dut;
  integer clocks = 0;
  integer errors = 0;
  integer i;
  wire tb_match = (data_out_ref === (data_out_ref ^ data_out_dut ^ data_out_ref));
  always #2 clk_fast = ~clk_fast;
  always #20 clk_slow = ~clk_slow;
  always @(negedge clk_fast or negedge clk_slow) begin
    clocks = clocks + 1;
    if (!tb_match) errors = errors + 1;
  end
  RefModule ref_i (.clk_fast(clk_fast), .clk_slow(clk_slow), .rst_n(rst_n), .data_in(data_in), .data_out(data_out_ref));
  TopModule top_i (.clk_fast(clk_fast), .clk_slow(clk_slow), .rst_n(rst_n), .data_in(data_in), .data_out(data_out_dut));
  task step(input integer unused);
    begin
      @(posedge clk_fast or posedge clk_slow);
      #1;
      clocks = clocks + 1;
      if (!tb_match) errors = errors + 1;
    end
  endtask
  task randomize_inputs;
    begin
      data_in = ($urandom % 10) == 0;
    end
  endtask
  initial begin
    rst_n = 0;
    data_in = 0;
    repeat (30) step(0);
    rst_n = 1;
    for (i = 0; i < 1000; i = i + 1) begin
      randomize_inputs();
      step(0);
    end
    #1 $finish;
  end
  initial begin
    #100000;
    $display("TIMEOUT");
    $finish;
  end
  final begin
    $display("Mismatches: %0d in %0d samples", errors, clocks);
  end
endmodule
