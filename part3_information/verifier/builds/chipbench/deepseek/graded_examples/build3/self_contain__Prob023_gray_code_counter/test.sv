`timescale 1ns/1ps
module tb;
  reg clk = 0;
  always #5 clk = ~clk;
  reg rst_n;
  wire [3:0] ref_gray, dut_gray;
  integer errors = 0, samples = 0;
  reg check_en = 0;
  integer i;

  RefModule r(.clk(clk), .rst_n(rst_n), .gray_out(ref_gray));
  TopModule d(.clk(clk), .rst_n(rst_n), .gray_out(dut_gray));

  task automatic chk;
    begin
      if (check_en) begin
        samples = samples + 1;
        if (ref_gray !== dut_gray) begin
          if (errors < 10) $display("MISMATCH at %0t: ref=%b dut=%b", $time, ref_gray, dut_gray);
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
    for (i = 0; i < 100; i = i + 1) @(posedge clk);
    $finish;
  end
  final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
