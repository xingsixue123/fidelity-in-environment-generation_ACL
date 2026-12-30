`timescale 1ns/1ps
module tb;
  reg clk_fast = 0;
  reg clk_slow = 0;
  initial begin forever #5 clk_fast = ~clk_fast; end
  initial begin forever #50 clk_slow = ~clk_slow; end

  reg rst_n, data_in;
  wire data_out_ref, data_out_dut;

  integer errors = 0;
  integer samples = 0;
  reg check_en = 0;

  task check;
    begin
      if (check_en) begin
        samples = samples + 1;
        if (data_out_ref !== data_out_dut) begin
          errors = errors + 1;
          if (errors <= 10) $display("MISMATCH t=%0t ref=%b dut=%b", $time, data_out_ref, data_out_dut);
        end
      end
    end
  endtask

  RefModule ref_module (
      .clk_fast(clk_fast), .clk_slow(clk_slow), .rst_n(rst_n),
      .data_in(data_in), .data_out(data_out_ref));

  TopModule dut (
      .clk_fast(clk_fast), .clk_slow(clk_slow), .rst_n(rst_n),
      .data_in(data_in), .data_out(data_out_dut));

  always @(posedge clk_fast or posedge clk_slow or negedge rst_n) begin
    #1; check;
  end

  initial begin : stim
    integer i;
    rst_n = 0; data_in = 0;
    #1; check_en = 1;
    repeat (4) @(posedge clk_slow);
    @(negedge clk_fast); rst_n = 1;
    repeat (3) @(posedge clk_slow);

    for (i = 0; i < 12; i = i + 1) begin
      // one fast-cycle pulse, then a long quiet interval
      @(negedge clk_fast); data_in = 1;
      @(negedge clk_fast); data_in = 0;
      repeat (300) @(negedge clk_fast);
    end

    // Some wider pulses to exercise level sampling.
    @(negedge clk_fast); data_in = 1;
    repeat (3) @(negedge clk_fast); data_in = 0;
    repeat (500) @(negedge clk_fast);

    // Reset in the middle.
    @(negedge clk_fast); rst_n = 0; data_in = 0;
    repeat (5) @(posedge clk_slow);
    @(negedge clk_fast); rst_n = 1;
    repeat (500) @(negedge clk_fast);

    for (i = 0; i < 6; i = i + 1) begin
      @(negedge clk_fast); data_in = 1;
      @(negedge clk_fast); data_in = 0;
      repeat (300) @(negedge clk_fast);
    end
    $finish;
  end

  initial begin
    #5000000;
    $display("TIMEOUT");
    $finish;
  end

  final begin
    $display("Mismatches: %0d in %0d samples", errors, samples);
  end
endmodule
