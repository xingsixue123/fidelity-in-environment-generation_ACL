`timescale 1ns/1ps
module tb;
  reg clk = 0;
  always #5 clk = ~clk;
  reg rst_n, a;
  wire ref_match, dut_match;
  integer errors = 0, samples = 0;
  reg check_en = 0;
  integer i;
  reg [7:0] pat;

  RefModule r(.clk(clk), .rst_n(rst_n), .a(a), .match(ref_match));
  TopModule d(.clk(clk), .rst_n(rst_n), .a(a), .match(dut_match));

  task automatic chk;
    begin
      if (check_en) begin
        samples = samples + 1;
        if (ref_match !== dut_match) begin
          if (errors < 10) $display("MISMATCH at %0t: a=%b ref=%b dut=%b", $time, a, ref_match, dut_match);
          errors = errors + 1;
        end
      end
    end
  endtask
  always @(posedge clk) begin #1; chk; end

  initial begin
    rst_n = 0; a = 0;
    repeat (2) @(posedge clk);
    @(posedge clk); rst_n <= 1;
    @(posedge clk); check_en = 1;
    pat = 8'b0111_0001;
    for (i = 7; i >= 0; i = i - 1) begin
      @(posedge clk); a <= pat[i];
    end
    repeat (4) @(posedge clk);
    for (i = 0; i < 8; i = i + 1) begin @(posedge clk); a <= 1'b0; end
    for (i = 0; i < 600; i = i + 1) begin @(posedge clk); a <= $urandom; end
    repeat (5) @(posedge clk);
    $finish;
  end
  final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
