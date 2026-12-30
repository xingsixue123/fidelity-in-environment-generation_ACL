`timescale 1ns/1ps
module tb;
  reg clk = 0;
  always #5 clk = ~clk;
  reg rst_n, set, boost;
  reg [9:0] money;
  wire [9:0] ref_remain, dut_remain;
  wire ref_yellow, ref_red, dut_yellow, dut_red;
  integer errors = 0, samples = 0;
  reg check_en = 0;
  integer i;

  RefModule r(.clk(clk), .rst_n(rst_n), .money(money), .set(set), .boost(boost),
              .remain(ref_remain), .yellow(ref_yellow), .red(ref_red));
  TopModule d(.clk(clk), .rst_n(rst_n), .money(money), .set(set), .boost(boost),
              .remain(dut_remain), .yellow(dut_yellow), .red(dut_red));

  task automatic chk;
    begin
      if (check_en) begin
        samples = samples + 1;
        if (ref_remain !== dut_remain || ref_yellow !== dut_yellow || ref_red !== dut_red) begin
          if (errors < 10) $display("MISMATCH at %0t: money=%0d set=%b boost=%b ref=%0d/%b/%b dut=%0d/%b/%b",
            $time, money, set, boost, ref_remain, ref_yellow, ref_red, dut_remain, dut_yellow, dut_red);
          errors = errors + 1;
        end
      end
    end
  endtask
  always @(posedge clk) begin #1; chk; end

  initial begin
    rst_n = 0; money = 0; set = 0; boost = 0;
    repeat (2) @(posedge clk);
    @(posedge clk); rst_n <= 1;
    @(posedge clk); check_en = 1;
    for (i = 0; i < 500; i = i + 1) begin
      @(posedge clk);
      set <= ($urandom % 4 == 0);
      boost <= $urandom;
      money <= ($urandom % 4 == 0) ? 10'd0 : $urandom;
    end
    for (i = 0; i < 20; i = i + 1) begin @(posedge clk); set <= 0; boost <= 1; money <= 0; end
    for (i = 0; i < 20; i = i + 1) begin @(posedge clk); set <= 0; boost <= 0; money <= 0; end
    @(posedge clk); set <= 1; money <= 10'd100;
    repeat (30) @(posedge clk);
    $finish;
  end
  final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
