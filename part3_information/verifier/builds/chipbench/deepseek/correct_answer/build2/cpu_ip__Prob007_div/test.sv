`timescale 1ns/1ps
module tb;
  reg clk = 0;
  initial begin forever #5 clk = ~clk; end

  reg rst;
  reg signed_div_i;
  reg [31:0] opdata1_i;
  reg [31:0] opdata2_i;
  reg start_i;
  reg annul_i;
  wire [63:0] result_o_ref, result_o_dut;
  wire ready_o_ref, ready_o_dut;

  integer errors = 0;
  integer samples = 0;
  reg check_en = 0;

  task check;
    begin
      if (check_en) begin
        samples = samples + 1;
        if ({result_o_ref, ready_o_ref} !== {result_o_dut, ready_o_dut}) begin
          errors = errors + 1;
          if (errors <= 10) $display("MISMATCH t=%0t ref=%h dut=%h", $time, {result_o_ref, ready_o_ref}, {result_o_dut, ready_o_dut});
        end
      end
    end
  endtask

  RefModule ref_module (
      .clk(clk),
      .rst(rst),
      .signed_div_i(signed_div_i),
      .opdata1_i(opdata1_i),
      .opdata2_i(opdata2_i),
      .start_i(start_i),
      .annul_i(annul_i),
      .result_o(result_o_ref),
      .ready_o(ready_o_ref)
  );
  TopModule dut (
      .clk(clk),
      .rst(rst),
      .signed_div_i(signed_div_i),
      .opdata1_i(opdata1_i),
      .opdata2_i(opdata2_i),
      .start_i(start_i),
      .annul_i(annul_i),
      .result_o(result_o_dut),
      .ready_o(ready_o_dut)
  );

  always @(posedge clk or negedge clk) begin
    #1; check;
  end

  initial begin
    rst = 0;
    signed_div_i = 0;
    opdata1_i = 0;
    opdata2_i = 0;
    start_i = 0;
    annul_i = 0;
    rst = 1;
    #1; check_en = 1;
    repeat (3) @(posedge clk);
    @(negedge clk);
    rst = 0;
    begin : stim_blk
      integer t, k;
      reg [31:0] a, b;
      for (t = 0; t < 10; t = t + 1) begin
        @(negedge clk);
        signed_div_i <= t[0];
        a = $urandom;
        b = $urandom;
        if (t == 0) begin a = 32'd0; b = 32'd0; end
        if (t == 1) begin a = 32'hffffffff; b = 32'd3; end
        if (t == 2) begin a = 32'd255; b = 32'd16; end
        if (t == 3) begin a = 32'h80000000; b = 32'hffffffff; end
        if (t == 4) begin a = 32'd123456789; b = 32'd1; end
        if (t == 5) begin a = 32'd1; b = 32'd1; end
        if (t == 6) begin a = 32'hfffffffd; b = 32'd2; end
        if (t == 7) begin a = 32'd0; b = 32'hdeadbeef; end
        if (t == 8) begin a = 32'hffffffff; b = 32'hffffffff; end
        if (t == 9) begin a = 32'd100; b = 32'd7; end
        opdata1_i <= a;
        opdata2_i <= b;
        start_i <= 1;
        annul_i <= 0;
        repeat (42) @(negedge clk);
        start_i <= 0;
        repeat (4) @(negedge clk);
      end
      // annul mid-calculation
      @(negedge clk);
      signed_div_i <= 0; opdata1_i <= 32'hffffff00; opdata2_i <= 32'd13;
      start_i <= 1; annul_i <= 0;
      repeat (8) @(negedge clk);
      annul_i <= 1; start_i <= 0;
      repeat (3) @(negedge clk);
      annul_i <= 0;
      repeat (5) @(negedge clk);
      // start deasserted before result is ready (result must be discarded)
      @(negedge clk);
      signed_div_i <= 1; opdata1_i <= 32'hfffffff9; opdata2_i <= 32'd5;
      start_i <= 1; annul_i <= 0;
      repeat (5) @(negedge clk);
      start_i <= 0;
      repeat (45) @(negedge clk);
      @(negedge clk);
      start_i <= 1;
      repeat (42) @(negedge clk);
      start_i <= 0;
      repeat (5) @(negedge clk);
      // active-high reset in the middle of operation must return to idle
      @(negedge clk); rst <= 1; start_i <= 0; annul_i <= 0;
      repeat (4) @(negedge clk);
      @(negedge clk); rst <= 0;
      repeat (6) @(negedge clk);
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
