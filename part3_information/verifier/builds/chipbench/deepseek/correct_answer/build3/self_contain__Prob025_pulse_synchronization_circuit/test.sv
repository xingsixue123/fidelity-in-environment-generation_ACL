`timescale 1ns/1ps
module tb;
  reg clk_fast = 0;
  always #5 clk_fast = ~clk_fast;
  reg clk_slow = 0;
  always #50 clk_slow = ~clk_slow;

  reg rst_n;
  reg data_in;
  wire data_out_ref;
  wire data_out_dut;

  integer errors = 0;
  integer samples = 0;
  integer i, j, k, guard, ep;
  reg checking = 0;
  reg [63:0] rnd;

  wire [0:0] ref_vec = {data_out_ref};
  wire [0:0] dut_vec = {data_out_dut};

  RefModule r (.clk_fast(clk_fast), .clk_slow(clk_slow), .rst_n(rst_n), .data_in(data_in), .data_out(data_out_ref));
  TopModule d (.clk_fast(clk_fast), .clk_slow(clk_slow), .rst_n(rst_n), .data_in(data_in), .data_out(data_out_dut));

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

  always @(posedge clk_slow) begin #1; check; end

  initial begin
    data_in = 0; rst_n = 0; #22; rst_n = 1; checking = 1;
    @(negedge clk_fast);
    for (i = 0; i < 120; i = i + 1) begin
      data_in = 1;
      @(negedge clk_fast);
      data_in = 0;
      repeat (25 + ($urandom % 20)) @(negedge clk_fast);
      if ((i % 40) == 39) begin
        rst_n = 0; #1; check; #2; rst_n = 1;
      end
    end
    checking = 0; $finish;
  end


  initial begin
    #5000000 $display("TIMEOUT"); $finish;
  end

  final begin
    $display("Mismatches: %0d in %0d samples", errors, samples);
  end
endmodule
