`timescale 1ns/1ps
module tb;
  reg clk = 0;
  always #5 clk = ~clk;

  reg rst_n;
  reg data;
  wire match_ref;
  wire match_dut;
  wire not_match_ref;
  wire not_match_dut;

  integer errors = 0;
  integer samples = 0;
  integer i, j, k, guard, ep;
  reg checking = 0;
  reg [63:0] rnd;

  wire [1:0] ref_vec = {match_ref, not_match_ref};
  wire [1:0] dut_vec = {match_dut, not_match_dut};

  RefModule r (.clk(clk), .rst_n(rst_n), .data(data), .match(match_ref), .not_match(not_match_ref));
  TopModule d (.clk(clk), .rst_n(rst_n), .data(data), .match(match_dut), .not_match(not_match_dut));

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
    data = 0;
    rst_n = 0;
    #22;
    rst_n = 1;
    checking = 1;
    @(posedge clk);
    data <= 0; @(posedge clk); data <= 1; @(posedge clk); data <= 1; @(posedge clk);
    data <= 1; @(posedge clk); data <= 0; @(posedge clk); data <= 0; @(posedge clk);
    data <= 0; @(posedge clk); data <= 1; @(posedge clk); data <= 1; @(posedge clk);
    data <= 1; @(posedge clk); data <= 0; @(posedge clk); data <= 1; @(posedge clk);

    for (i = 0; i < 700; i = i + 1) begin
      @(posedge clk);
      data <= $urandom;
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
