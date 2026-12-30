`timescale 1ns/1ps
module tb;
  reg clk = 0;
  always #5 clk = ~clk;
  reg rst_n, data;
  wire ref_match, ref_not_match, dut_match, dut_not_match;
  integer errors = 0, samples = 0;
  reg check_en = 0;
  integer i, j;
  reg [5:0] pat;

  RefModule r(.clk(clk), .rst_n(rst_n), .data(data), .match(ref_match), .not_match(ref_not_match));
  TopModule d(.clk(clk), .rst_n(rst_n), .data(data), .match(dut_match), .not_match(dut_not_match));

  task automatic chk;
    begin
      if (check_en) begin
        samples = samples + 1;
        if (ref_match !== dut_match || ref_not_match !== dut_not_match) begin
          if (errors < 10) $display("MISMATCH at %0t: data=%b ref=%b/%b dut=%b/%b",
                                    $time, data, ref_match, ref_not_match, dut_match, dut_not_match);
          errors = errors + 1;
        end
      end
    end
  endtask
  always @(posedge clk) begin #1; chk; end

  initial begin
    rst_n = 0; data = 0;
    repeat (2) @(posedge clk);
    @(posedge clk); rst_n <= 1; check_en = 1;
    for (j = 0; j < 8; j = j + 1) begin
      if (j == 0) pat = 6'b011100;
      else if (j == 1) pat = 6'b011101;
      else if (j == 2) pat = 6'b111100;
      else pat = $urandom;
      for (i = 5; i >= 0; i = i - 1) begin @(posedge clk); data <= pat[i]; end
    end
    for (i = 0; i < 600; i = i + 1) begin @(posedge clk); data <= $urandom; end
    repeat (5) @(posedge clk);
    $finish;
  end
  final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
