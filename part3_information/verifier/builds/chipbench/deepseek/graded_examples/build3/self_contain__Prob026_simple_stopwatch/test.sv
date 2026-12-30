`timescale 1ns/1ps
module tb;
  reg clk = 0;
  always #5 clk = ~clk;
  reg rst_n;
  wire [5:0] ref_second, ref_minute, dut_second, dut_minute;
  integer errors = 0, samples = 0;
  reg check_en = 0;
  integer i;

  RefModule r(.clk(clk), .rst_n(rst_n), .second(ref_second), .minute(ref_minute));
  TopModule d(.clk(clk), .rst_n(rst_n), .second(dut_second), .minute(dut_minute));

  task automatic chk;
    begin
      if (check_en) begin
        samples = samples + 1;
        if (ref_second !== dut_second || ref_minute !== dut_minute) begin
          if (errors < 10) $display("MISMATCH at %0t: ref=%0d:%0d dut=%0d:%0d",
                                    $time, ref_minute, ref_second, dut_minute, dut_second);
          errors = errors + 1;
        end
      end
    end
  endtask
  always @(posedge clk) begin #1; chk; end

  initial begin
    rst_n = 0;
    repeat (2) @(posedge clk);
    @(posedge clk); rst_n <= 1;
    @(posedge clk); check_en = 1;
    for (i = 0; i < 4000; i = i + 1) @(posedge clk);
    $finish;
  end
  final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
