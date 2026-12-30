`timescale 1ns/1ps
module tb;
  reg clk = 0;
  initial begin forever #5 clk = ~clk; end

  reg rst;
  reg d1;
  reg d2;
  reg sel;
  wire out1_ref, out1_dut;
  wire out2_ref, out2_dut;
  wire out3_ref, out3_dut;

  integer errors = 0;
  integer samples = 0;
  reg check_en = 0;

  task check;
    begin
      if (check_en) begin
        samples = samples + 1;
        if ({out1_ref, out2_ref, out3_ref} !== {out1_dut, out2_dut, out3_dut}) begin
          errors = errors + 1;
          if (errors <= 10) $display("MISMATCH t=%0t ref=%h dut=%h", $time, {out1_ref, out2_ref, out3_ref}, {out1_dut, out2_dut, out3_dut});
        end
      end
    end
  endtask

  RefModule ref_module (
      .clk(clk),
      .rst(rst),
      .d1(d1),
      .d2(d2),
      .sel(sel),
      .out1(out1_ref),
      .out2(out2_ref),
      .out3(out3_ref)
  );
  TopModule dut (
      .clk(clk),
      .rst(rst),
      .d1(d1),
      .d2(d2),
      .sel(sel),
      .out1(out1_dut),
      .out2(out2_dut),
      .out3(out3_dut)
  );

  always @(posedge clk or negedge clk) begin
    #1; check;
  end

  initial begin
    rst = 0;
    d1 = 0;
    d2 = 0;
    sel = 0;
    rst = 0;
    #1; check_en = 1;
    repeat (3) @(posedge clk);
    @(negedge clk);
    rst = 1;
    begin : stim_blk
      integer i;
      // beverage 1: 1.5 yuan = three 0.5 units
      @(negedge clk); d1 <= 1; d2 <= 0; sel <= 0;
      repeat (3) @(negedge clk);
      @(negedge clk); d1 <= 0; d2 <= 0; sel <= 0;
      repeat (5) @(negedge clk);
      // beverage 2: 2.5 yuan = five 0.5 units
      @(negedge clk); d1 <= 1; d2 <= 0; sel <= 1;
      repeat (6) @(negedge clk);
      @(negedge clk); d1 <= 0; d2 <= 0; sel <= 1;
      repeat (5) @(negedge clk);
      // 1-yuan coins, overpay beverage 1 for change
      @(negedge clk); d1 <= 0; d2 <= 1; sel <= 0;
      repeat (3) @(negedge clk);
      @(negedge clk); d1 <= 0; d2 <= 0; sel <= 0;
      repeat (5) @(negedge clk);
      // both coins: d1 has priority
      @(negedge clk); d1 <= 1; d2 <= 1; sel <= 0;
      repeat (5) @(negedge clk);
      @(negedge clk); d1 <= 0; d2 <= 0; sel <= 0;
      // change selection mid-stream
      repeat (5) @(negedge clk);
      @(negedge clk); d1 <= 0; d2 <= 1; sel <= 1;
      repeat (2) @(negedge clk);
      @(negedge clk); sel <= 0;
      repeat (4) @(negedge clk);
      @(negedge clk); d1 <= 0; d2 <= 0;
      for (i = 0; i < 1000; i = i + 1) begin
        @(negedge clk);
        d1 <= $urandom;
        d2 <= $urandom;
        sel <= $urandom;
        rst <= (($urandom % 500) != 0);
      end
      repeat (20) @(negedge clk);
    end
    $finish;
  end

  initial begin
    #1000000;
    $display("TIMEOUT");
    $finish;
  end

  final begin
    $display("Mismatches: %0d in %0d samples", errors, samples);
  end
endmodule
