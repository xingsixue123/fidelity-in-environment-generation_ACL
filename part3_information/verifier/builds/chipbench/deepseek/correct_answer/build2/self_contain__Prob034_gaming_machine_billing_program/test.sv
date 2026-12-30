`timescale 1ns/1ps
module tb;
  reg clk = 0;
  initial begin forever #5 clk = ~clk; end

  reg rst_n;
  reg [9:0] money;
  reg set;
  reg boost;
  wire [9:0] remain_ref, remain_dut;
  wire yellow_ref, yellow_dut;
  wire red_ref, red_dut;

  integer errors = 0;
  integer samples = 0;
  reg check_en = 0;

  task check;
    begin
      if (check_en) begin
        samples = samples + 1;
        if ({remain_ref, yellow_ref, red_ref} !== {remain_dut, yellow_dut, red_dut}) begin
          errors = errors + 1;
          if (errors <= 10) $display("MISMATCH t=%0t ref=%h dut=%h", $time, {remain_ref, yellow_ref, red_ref}, {remain_dut, yellow_dut, red_dut});
        end
      end
    end
  endtask

  RefModule ref_module (
      .clk(clk),
      .rst_n(rst_n),
      .money(money),
      .set(set),
      .boost(boost),
      .remain(remain_ref),
      .yellow(yellow_ref),
      .red(red_ref)
  );
  TopModule dut (
      .clk(clk),
      .rst_n(rst_n),
      .money(money),
      .set(set),
      .boost(boost),
      .remain(remain_dut),
      .yellow(yellow_dut),
      .red(red_dut)
  );

  always @(posedge clk or negedge clk) begin
    #1; check;
  end

  initial begin
    rst_n = 0;
    money = 0;
    set = 0;
    boost = 0;
    rst_n = 0;
    #1; check_en = 1;
    repeat (3) @(posedge clk);
    @(negedge clk);
    rst_n = 1;
    begin : stim_blk
      integer i;
      // directed charging and spending
      @(negedge clk); set <= 1; money <= 10; boost <= 0;
      @(negedge clk); set <= 0; money <= 0;
      repeat (30) @(negedge clk);
      @(negedge clk); set <= 1; money <= 20; boost <= 1;
      @(negedge clk); set <= 0; money <= 0;
      repeat (30) @(negedge clk);
      // odd balance in boost mode parks at 1, where the red lamp must be lit
      @(negedge clk); set <= 1; money <= 10'd21; boost <= 1;
      @(negedge clk); set <= 0; money <= 0;
      repeat (30) @(negedge clk);
      // normal-mode balance of 1 must not light the red lamp
      @(negedge clk); set <= 1; money <= 10'd3; boost <= 0;
      @(negedge clk); set <= 0; money <= 0;
      repeat (10) @(negedge clk);
      for (i = 0; i < 1500; i = i + 1) begin
        @(negedge clk);
        set <= (($urandom % 5) == 0);
        money <= $urandom;
        boost <= $urandom;
        rst_n <= (($urandom % 800) != 0);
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
