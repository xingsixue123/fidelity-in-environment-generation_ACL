`timescale 1ns/1ps
module tb;
  reg clk = 0;
  always #5 clk = ~clk;
  reg rst, d1, d2, sel;
  wire ref_out1, ref_out2, ref_out3, dut_out1, dut_out2, dut_out3;
  integer errors = 0, samples = 0;
  reg check_en = 0;
  integer i;

  RefModule r(.clk(clk), .rst(rst), .d1(d1), .d2(d2), .sel(sel),
              .out1(ref_out1), .out2(ref_out2), .out3(ref_out3));
  TopModule d(.clk(clk), .rst(rst), .d1(d1), .d2(d2), .sel(sel),
              .out1(dut_out1), .out2(dut_out2), .out3(dut_out3));

  task automatic chk;
    begin
      if (check_en) begin
        samples = samples + 1;
        if ({ref_out1, ref_out2, ref_out3} !== {dut_out1, dut_out2, dut_out3}) begin
          if (errors < 10) $display("MISMATCH at %0t: d1=%b d2=%b sel=%b ref=%b%b%b dut=%b%b%b",
            $time, d1, d2, sel, ref_out1, ref_out2, ref_out3, dut_out1, dut_out2, dut_out3);
          errors = errors + 1;
        end
      end
    end
  endtask
  always @(posedge clk) begin #1; chk; end

  initial begin
    rst = 0; d1 = 0; d2 = 0; sel = 0;
    repeat (2) @(posedge clk);
    @(posedge clk); rst <= 1;
    @(posedge clk); check_en = 1;
    // Fill for beverage 1 and buy
    for (i = 0; i < 4; i = i + 1) begin @(posedge clk); d1 <= 1; d2 <= 0; sel <= 0; end
    @(posedge clk); d1 <= 0; d2 <= 0; sel <= 0;
    repeat (3) @(posedge clk);
    // Fill for beverage 2 and buy
    for (i = 0; i < 3; i = i + 1) begin @(posedge clk); d1 <= 0; d2 <= 1; sel <= 1; end
    @(posedge clk); d1 <= 0; d2 <= 0; sel <= 1;
    repeat (3) @(posedge clk);
    // Both coins, d1 priority
    repeat (5) @(posedge clk); d1 <= 1; d2 <= 1; sel <= 0;
    @(posedge clk); d1 <= 0; d2 <= 0;
    repeat (3) @(posedge clk);
    for (i = 0; i < 800; i = i + 1) begin
      @(posedge clk);
      d1 <= $urandom; d2 <= $urandom; sel <= $urandom;
    end
    @(posedge clk); d1 <= 0; d2 <= 0; sel <= 0;
    repeat (5) @(posedge clk);
    $finish;
  end
  final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
