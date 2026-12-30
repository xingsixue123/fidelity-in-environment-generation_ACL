`timescale 1ns/1ps
module tb;
  reg clk = 0;
  initial begin forever #5 clk = ~clk; end

  reg rst_n;
  wire [5:0] second_ref, second_dut;
  wire [5:0] minute_ref, minute_dut;

  integer errors = 0;
  integer samples = 0;
  reg check_en = 0;

  task check;
    begin
      if (check_en) begin
        samples = samples + 1;
        if ({second_ref, minute_ref} !== {second_dut, minute_dut}) begin
          errors = errors + 1;
          if (errors <= 10) $display("MISMATCH t=%0t ref=%h dut=%h", $time, {second_ref, minute_ref}, {second_dut, minute_dut});
        end
      end
    end
  endtask

  RefModule ref_module (
      .clk(clk),
      .rst_n(rst_n),
      .second(second_ref),
      .minute(minute_ref)
  );
  TopModule dut (
      .clk(clk),
      .rst_n(rst_n),
      .second(second_dut),
      .minute(minute_dut)
  );

  always @(posedge clk or negedge clk) begin
    #1; check;
  end

  initial begin
    rst_n = 0;
    rst_n = 0;
    #1; check_en = 1;
    repeat (3) @(posedge clk);
    @(negedge clk);
    rst_n = 1;
    begin : stim_blk
      integer i;
      // enough time to advance at least one minute and test the pause
      repeat (4000) @(negedge clk);
      rst_n <= 0;
      repeat (3) @(negedge clk);
      rst_n <= 1;
      for (i = 0; i < 200; i = i + 1) begin
        @(negedge clk);
        if ((i % 53) == 0) begin rst_n <= 0; @(negedge clk); rst_n <= 1; end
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
