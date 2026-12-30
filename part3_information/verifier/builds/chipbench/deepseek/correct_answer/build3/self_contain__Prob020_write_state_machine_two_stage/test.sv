`timescale 1ns/1ps
module tb;
  reg clk = 0;
  always #5 clk = ~clk;

  reg rst;
  reg data;
  wire flag_ref;
  wire flag_dut;

  integer errors = 0;
  integer samples = 0;
  integer i, j, k, guard, ep;
  reg checking = 0;
  reg [63:0] rnd;

  wire [0:0] ref_vec = {flag_ref};
  wire [0:0] dut_vec = {flag_dut};

  RefModule r (.clk(clk), .rst(rst), .data(data), .flag(flag_ref));
  TopModule d (.clk(clk), .rst(rst), .data(data), .flag(flag_dut));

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
    data = 0;
    rst = 0;
    #22;
    rst = 1;
    checking = 1;
    @(posedge clk);
    for (i = 0; i < 500; i = i + 1) begin
      if (i > 0 && (i % 250) == 0) begin
        @(negedge clk); rst = 0; #1; check; #2; rst = 1;
      end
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
