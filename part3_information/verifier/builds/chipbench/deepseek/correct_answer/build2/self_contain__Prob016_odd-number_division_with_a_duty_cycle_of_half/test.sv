`timescale 1ns/1ps
module tb;
  reg clk_in = 0;
  initial begin forever #5 clk_in = ~clk_in; end

  reg rst;
  wire clk_out7_ref, clk_out7_dut;

  integer errors = 0;
  integer samples = 0;
  reg check_en = 0;

  task check;
    begin
      if (check_en) begin
        samples = samples + 1;
        if ({clk_out7_ref} !== {clk_out7_dut}) begin
          errors = errors + 1;
          if (errors <= 10) $display("MISMATCH t=%0t ref=%h dut=%h", $time, {clk_out7_ref}, {clk_out7_dut});
        end
      end
    end
  endtask

  RefModule ref_module (
      .clk_in(clk_in),
      .rst(rst),
      .clk_out7(clk_out7_ref)
  );
  TopModule dut (
      .clk_in(clk_in),
      .rst(rst),
      .clk_out7(clk_out7_dut)
  );

  always @(posedge clk_in or negedge clk_in) begin
    #1; check;
  end

  initial begin
    rst = 0;
    rst = 0;
    #1; check_en = 1;
    repeat (3) @(posedge clk_in);
    @(negedge clk_in);
    rst = 1;
    begin : stim_blk
      integer i;
      repeat (100) @(negedge clk_in);
      rst <= 0;
      repeat (3) @(negedge clk_in);
      rst <= 1;
      repeat (100) @(negedge clk_in);
      for (i = 0; i < 200; i = i + 1) begin
        @(negedge clk_in);
        if ((i % 61) == 0) begin rst <= 0; @(negedge clk_in); rst <= 1; end
      end
      repeat (20) @(negedge clk_in);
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
