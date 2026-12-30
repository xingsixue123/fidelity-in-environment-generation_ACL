`timescale 1ns/1ps
module tb;
  reg clk = 0;
  always #5 clk = ~clk;

  reg rst;
  reg d1;
  reg d2;
  reg sel;
  wire out1_ref;
  wire out1_dut;
  wire out2_ref;
  wire out2_dut;
  wire out3_ref;
  wire out3_dut;

  integer errors = 0;
  integer samples = 0;
  integer i, j, k, guard, ep;
  reg checking = 0;
  reg [63:0] rnd;

  wire [2:0] ref_vec = {out1_ref, out2_ref, out3_ref};
  wire [2:0] dut_vec = {out1_dut, out2_dut, out3_dut};

  RefModule r (.clk(clk), .rst(rst), .d1(d1), .d2(d2), .sel(sel), .out1(out1_ref), .out2(out2_ref), .out3(out3_ref));
  TopModule d (.clk(clk), .rst(rst), .d1(d1), .d2(d2), .sel(sel), .out1(out1_dut), .out2(out2_dut), .out3(out3_dut));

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
    rst = 0;
    d1 = 0;
    d2 = 0;
    sel = 0;
    rst = 0;
    #22;
    rst = 1;
    checking = 1;
    @(posedge clk);
    repeat (3) begin d2 <= 1; d1 <= 0; sel <= 0; @(posedge clk); end
    d2 <= 0; repeat (3) @(posedge clk);
    repeat (5) begin d2 <= 1; d1 <= 0; sel <= 1; @(posedge clk); end
    d2 <= 0; repeat (3) @(posedge clk);
    repeat (6) begin d2 <= 1; d1 <= 0; sel <= 1; @(posedge clk); end
    d2 <= 0; repeat (3) @(posedge clk);
    repeat (3) begin d1 <= 1; d2 <= 0; sel <= 0; @(posedge clk); end
    d1 <= 0; repeat (3) @(posedge clk);

    for (i = 0; i < 800; i = i + 1) begin
      if (i > 0 && (i % 300) == 0) begin
        @(negedge clk); rst = 0; #1; check; #2; rst = 1;
      end
      @(posedge clk);
      d1 <= (($urandom % 3) == 0);
      d2 <= (($urandom % 3) == 0);
      sel <= ($urandom & 1);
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
