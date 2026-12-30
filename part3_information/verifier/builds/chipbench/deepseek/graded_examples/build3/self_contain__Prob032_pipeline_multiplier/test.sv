`timescale 1ns/1ps
module tb;
  reg clk = 0;
  always #5 clk = ~clk;
  reg rst_n;
  reg [3:0] mul_a, mul_b;
  wire [7:0] ref_out, dut_out;
  integer errors = 0, samples = 0;
  reg check_en = 0;
  integer i;

  RefModule r(.clk(clk), .rst_n(rst_n), .mul_a(mul_a), .mul_b(mul_b), .mul_out(ref_out));
  TopModule d(.clk(clk), .rst_n(rst_n), .mul_a(mul_a), .mul_b(mul_b), .mul_out(dut_out));

  task automatic chk;
    begin
      if (check_en) begin
        samples = samples + 1;
        if (ref_out !== dut_out) begin
          if (errors < 10) $display("MISMATCH at %0t: a=%d b=%d ref=%d dut=%d", $time, mul_a, mul_b, ref_out, dut_out);
          errors = errors + 1;
        end
      end
    end
  endtask
  always @(posedge clk) begin #1; chk; end

  initial begin
    rst_n = 0; mul_a = 0; mul_b = 0;
    repeat (2) @(posedge clk);
    @(posedge clk); rst_n <= 1;
    @(posedge clk); check_en = 1;
    for (i = 0; i < 300; i = i + 1) begin
      @(posedge clk); mul_a <= $urandom; mul_b <= $urandom;
    end
    for (i = 0; i < 16; i = i + 1) begin
      @(posedge clk); mul_a <= i[3:0]; mul_b <= 4'd15 - i[3:0];
    end
    repeat (5) @(posedge clk);
    $finish;
  end
  final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
