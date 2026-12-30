`timescale 1ns/1ps
module tb;
  reg clk = 0;
  initial begin forever #5 clk = ~clk; end

  reg rst_n;
  reg data;
  wire match_ref, match_dut;
  wire not_match_ref, not_match_dut;

  integer errors = 0;
  integer samples = 0;
  reg check_en = 0;

  task check;
    begin
      if (check_en) begin
        samples = samples + 1;
        if ({match_ref, not_match_ref} !== {match_dut, not_match_dut}) begin
          errors = errors + 1;
          if (errors <= 10) $display("MISMATCH t=%0t ref=%h dut=%h", $time, {match_ref, not_match_ref}, {match_dut, not_match_dut});
        end
      end
    end
  endtask

  RefModule ref_module (
      .clk(clk),
      .rst_n(rst_n),
      .data(data),
      .match(match_ref),
      .not_match(not_match_ref)
  );
  TopModule dut (
      .clk(clk),
      .rst_n(rst_n),
      .data(data),
      .match(match_dut),
      .not_match(not_match_dut)
  );

  always @(posedge clk or negedge clk) begin
    #1; check;
  end

  initial begin
    rst_n = 0;
    data = 0;
    rst_n = 0;
    #1; check_en = 1;
    repeat (3) @(posedge clk);
    @(negedge clk);
    rst_n = 1;
    begin : stim_blk
      integer g, b, i;
      reg [5:0] cur, nxt;
      // The first posedge after reset release starts a new 6-bit group.
      // Drive its first bit at this (reset-release) negedge.
      cur = 6'b011100;
      data = cur[5];
      for (g = 0; g < 24; g = g + 1) begin
        for (b = 1; b < 6; b = b + 1) begin
          @(negedge clk);
          data <= cur[5-b];
        end
        case (g % 4)
          0: nxt = 6'b011100;
          1: nxt = 6'b011101;
          2: nxt = 6'b101010;
          default: nxt = 6'b111000;
        endcase
        cur = nxt;
        @(negedge clk);
        data <= cur[5];
      end
      for (i = 0; i < 600; i = i + 1) begin
        @(negedge clk);
        data <= $urandom;
        rst_n <= (($urandom % 350) != 0);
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
