`timescale 1ns/1ps
module slave_mod(input clk, input rst_n, input [7:0] a, input [7:0] b, output reg [7:0] c_out);
  always @(posedge clk or negedge rst_n) begin
    if (!rst_n) c_out <= 8'd0;
    else c_out <= (a < b) ? a : b;
  end
endmodule

module tb;
  reg clk = 0;
  always #5 clk = ~clk;
  reg rst_n;
  reg [7:0] a, b, c;
  wire [7:0] ref_d, dut_d;
  integer errors = 0, samples = 0;
  reg check_en = 0;
  integer i;

  RefModule r(.clk(clk), .rst_n(rst_n), .a(a), .b(b), .c(c), .d(ref_d));
  TopModule d(.clk(clk), .rst_n(rst_n), .a(a), .b(b), .c(c), .d(dut_d));

  task automatic chk;
    begin
      if (check_en) begin
        samples = samples + 1;
        if (ref_d !== dut_d) begin
          if (errors < 10) $display("MISMATCH at %0t: a=%0d b=%0d c=%0d ref=%0d dut=%0d", $time, a, b, c, ref_d, dut_d);
          errors = errors + 1;
        end
      end
    end
  endtask
  always @(posedge clk) begin #1; chk; end

  initial begin
    rst_n = 0; a = 0; b = 0; c = 0;
    repeat (2) @(posedge clk);
    @(posedge clk); rst_n <= 1;
    @(posedge clk); check_en = 1;
    for (i = 0; i < 500; i = i + 1) begin
      @(posedge clk);
      a <= $urandom; b <= $urandom; c <= $urandom;
      if (i == 0) begin a <= 8'h10; b <= 8'h20; c <= 8'h30; end
      if (i == 1) begin a <= 8'hff; b <= 8'h00; c <= 8'h80; end
      if (i == 2) begin a <= 8'h55; b <= 8'h55; c <= 8'h55; end
    end
    repeat (5) @(posedge clk);
    $finish;
  end
  final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
