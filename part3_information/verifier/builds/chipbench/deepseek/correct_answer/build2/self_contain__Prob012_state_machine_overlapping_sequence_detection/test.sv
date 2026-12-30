`timescale 1ns/1ps
module tb;
  reg clk = 0;
  initial begin forever #5 clk = ~clk; end

  reg rst;
  reg data;
  wire flag_ref, flag_dut;

  integer errors = 0;
  integer samples = 0;
  reg check_en = 0;

  task check;
    begin
      if (check_en) begin
        samples = samples + 1;
        if ({flag_ref} !== {flag_dut}) begin
          errors = errors + 1;
          if (errors <= 10) $display("MISMATCH t=%0t ref=%h dut=%h", $time, {flag_ref}, {flag_dut});
        end
      end
    end
  endtask

  RefModule ref_module (
      .clk(clk),
      .rst(rst),
      .data(data),
      .flag(flag_ref)
  );
  TopModule dut (
      .clk(clk),
      .rst(rst),
      .data(data),
      .flag(flag_dut)
  );

  always @(posedge clk or negedge clk) begin
    #1; check;
  end

  initial begin
    rst = 0;
    data = 0;
    rst = 0;
    #1; check_en = 1;
    repeat (3) @(posedge clk);
    @(negedge clk);
    rst = 1;
    begin : stim_blk
      integer i;
      // 10110111 = two overlapping detections
      data <= 1; @(negedge clk);
      data <= 0; @(negedge clk);
      data <= 1; @(negedge clk);
      data <= 1; @(negedge clk);
      data <= 0; @(negedge clk);
      data <= 1; @(negedge clk);
      data <= 1; @(negedge clk);
      data <= 1; @(negedge clk);
      repeat (6) @(negedge clk);
      // 101011 exercises the fallback after 1010
      data <= 1; @(negedge clk);
      data <= 0; @(negedge clk);
      data <= 1; @(negedge clk);
      data <= 0; @(negedge clk);
      data <= 1; @(negedge clk);
      data <= 1; @(negedge clk);
      repeat (6) @(negedge clk);
      // 1011 1011 with overlap
      data <= 1; @(negedge clk);
      data <= 0; @(negedge clk);
      data <= 1; @(negedge clk);
      data <= 1; @(negedge clk);
      data <= 0; @(negedge clk);
      data <= 1; @(negedge clk);
      data <= 1; @(negedge clk);
      repeat (10) @(negedge clk);
      for (i = 0; i < 1500; i = i + 1) begin
        @(negedge clk);
        data <= $urandom;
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
