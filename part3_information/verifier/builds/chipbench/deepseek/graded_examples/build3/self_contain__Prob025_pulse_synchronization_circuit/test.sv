`timescale 1ns/1ps
module tb;
  reg clk_fast = 0;
  reg clk_slow = 0;
  always #5 clk_fast = ~clk_fast;
  always #50 clk_slow = ~clk_slow;
  reg rst_n, data_in;
  wire ref_out, dut_out;
  integer errors = 0, samples = 0;
  reg check_en = 0;
  integer i;

  RefModule r(.clk_fast(clk_fast), .clk_slow(clk_slow), .rst_n(rst_n), .data_in(data_in), .data_out(ref_out));
  TopModule d(.clk_fast(clk_fast), .clk_slow(clk_slow), .rst_n(rst_n), .data_in(data_in), .data_out(dut_out));

  task automatic chk;
    begin
      if (check_en) begin
        samples = samples + 1;
        if (ref_out !== dut_out) begin
          if (errors < 10) $display("MISMATCH at %0t: din=%b ref=%b dut=%b", $time, data_in, ref_out, dut_out);
          errors = errors + 1;
        end
      end
    end
  endtask
  always @(posedge clk_slow) begin #1; chk; end
  always @(negedge clk_slow) begin #1; chk; end

  initial begin
    rst_n = 0; data_in = 0;
    repeat (2) @(posedge clk_slow);
    @(posedge clk_slow); rst_n <= 1;
    repeat (2) @(posedge clk_slow);
    check_en = 1;
    for (i = 0; i < 8; i = i + 1) begin
      repeat (20 + i) @(posedge clk_fast);
      data_in <= 1;
      @(posedge clk_fast); data_in <= 0;
      repeat (80) @(posedge clk_fast);
    end
    repeat (20) @(posedge clk_fast);
    $finish;
  end
  final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
