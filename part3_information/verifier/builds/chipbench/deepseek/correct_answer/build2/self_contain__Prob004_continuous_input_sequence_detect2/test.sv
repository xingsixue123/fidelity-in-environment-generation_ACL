`timescale 1ns/1ps
module tb;
  reg clk = 0;
  initial begin forever #5 clk = ~clk; end

  reg rst_n;
  reg data;
  reg data_valid;
  wire match_ref, match_dut;

  integer errors = 0;
  integer samples = 0;
  reg check_en = 0;

  task check;
    begin
      if (check_en) begin
        samples = samples + 1;
        if ({match_ref} !== {match_dut}) begin
          errors = errors + 1;
          if (errors <= 10) $display("MISMATCH t=%0t ref=%h dut=%h", $time, {match_ref}, {match_dut});
        end
      end
    end
  endtask

  RefModule ref_module (
      .clk(clk),
      .rst_n(rst_n),
      .data(data),
      .data_valid(data_valid),
      .match(match_ref)
  );
  TopModule dut (
      .clk(clk),
      .rst_n(rst_n),
      .data(data),
      .data_valid(data_valid),
      .match(match_dut)
  );

  always @(posedge clk or negedge clk) begin
    #1; check;
  end

  initial begin
    rst_n = 0;
    data = 0;
    data_valid = 0;
    rst_n = 0;
    #1; check_en = 1;
    repeat (3) @(posedge clk);
    @(negedge clk);
    rst_n = 1;
    begin : stim_blk
      integer i;
      // directed 0,1,1,0 with valid
      data <= 0; data_valid <= 1; @(negedge clk);
      data <= 1; data_valid <= 1; @(negedge clk);
      data <= 1; data_valid <= 1; @(negedge clk);
      data <= 0; data_valid <= 1; @(negedge clk);
      data <= 1; data_valid <= 0; @(negedge clk);
      data <= 0; data_valid <= 1; @(negedge clk);
      data <= 1; data_valid <= 1; @(negedge clk);
      data <= 1; data_valid <= 1; @(negedge clk);
      data <= 0; data_valid <= 1; @(negedge clk);
      repeat (10) @(negedge clk);
      for (i = 0; i < 1200; i = i + 1) begin
        @(negedge clk);
        data <= $urandom;
        data_valid <= (($urandom % 4) != 0);
        rst_n <= (($urandom % 500) != 0);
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
