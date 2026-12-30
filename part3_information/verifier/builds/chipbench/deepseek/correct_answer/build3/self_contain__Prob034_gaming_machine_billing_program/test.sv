`timescale 1ns/1ps
module tb;
  reg clk = 0;
  always #5 clk = ~clk;

  reg rst_n;
  reg [9:0] money;
  reg set;
  reg boost;
  wire [9:0] remain_ref;
  wire [9:0] remain_dut;
  wire yellow_ref;
  wire yellow_dut;
  wire red_ref;
  wire red_dut;

  integer errors = 0;
  integer samples = 0;
  integer i, j, k, guard, ep;
  reg checking = 0;
  reg [63:0] rnd;

  wire [11:0] ref_vec = {remain_ref, yellow_ref, red_ref};
  wire [11:0] dut_vec = {remain_dut, yellow_dut, red_dut};

  RefModule r (.clk(clk), .rst_n(rst_n), .money(money), .set(set), .boost(boost), .remain(remain_ref), .yellow(yellow_ref), .red(red_ref));
  TopModule d (.clk(clk), .rst_n(rst_n), .money(money), .set(set), .boost(boost), .remain(remain_dut), .yellow(yellow_dut), .red(red_dut));

  task check;
    begin
      if (checking) begin
        samples = samples + 1;
        if (ref_vec !== dut_vec) begin
          errors = errors + 1;
          if (errors <= 8) $display("MISMATCH t=%0t ref=%h dut=%h", $time, ref_vec, dut_vec);
        end
      end
    end
  endtask

  always @(posedge clk) begin #1; check; end

  initial begin
    clk = 0;
    rst_n = 0;
    money = 0;
    set = 0;
    boost = 0;
    rst_n = 0;
    #22;
    rst_n = 1;
    checking = 1;
    @(posedge clk);
    @(negedge clk); set <= 1; money <= 10'd5; boost <= 0;
    @(posedge clk);
    @(negedge clk); set <= 0;
    repeat (8) @(posedge clk);
    @(negedge clk); set <= 1; money <= 10'd10; boost <= 1;
    @(posedge clk);
    @(negedge clk); set <= 0;
    repeat (12) @(posedge clk);
    @(negedge clk); set <= 0; money <= 0; boost <= 0;

    for (i = 0; i < 800; i = i + 1) begin
      if (i > 0 && (i % 300) == 0) begin
        @(negedge clk); rst_n = 0; #1; check; #2; rst_n = 1;
      end
      @(posedge clk);
      money <= $urandom;
      set <= (($urandom % 6) == 0);
      boost <= ($urandom & 1);
    end
    @(posedge clk); #2; checking = 0; $finish;
  end

  initial begin
    #5000000 $display("TIMEOUT"); $finish;
  end

  final begin
    $display("Mismatches: %0d in %0d samples", errors, samples);
  end
endmodule
