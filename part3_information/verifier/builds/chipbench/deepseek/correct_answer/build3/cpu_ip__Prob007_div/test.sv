`timescale 1ns/1ps
module tb;
  reg clk = 0;
  always #5 clk = ~clk;

  reg rst;
  reg signed_div_i;
  reg [31:0] opdata1_i;
  reg [31:0] opdata2_i;
  reg start_i;
  reg annul_i;
  wire [63:0] result_o_ref;
  wire [63:0] result_o_dut;
  wire ready_o_ref;
  wire ready_o_dut;

  integer errors = 0;
  integer samples = 0;
  integer i, j, k, guard, ep;
  reg checking = 0;
  reg [63:0] rnd;

  wire [64:0] ref_vec = {result_o_ref, ready_o_ref};
  wire [64:0] dut_vec = {result_o_dut, ready_o_dut};

  RefModule r (.clk(clk), .rst(rst), .signed_div_i(signed_div_i), .opdata1_i(opdata1_i), .opdata2_i(opdata2_i), .start_i(start_i), .annul_i(annul_i), .result_o(result_o_ref), .ready_o(ready_o_ref));
  TopModule d (.clk(clk), .rst(rst), .signed_div_i(signed_div_i), .opdata1_i(opdata1_i), .opdata2_i(opdata2_i), .start_i(start_i), .annul_i(annul_i), .result_o(result_o_dut), .ready_o(ready_o_dut));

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
    signed_div_i = 0; opdata1_i = 0; opdata2_i = 0; start_i = 0; annul_i = 0;
    rst = 1; repeat (3) @(posedge clk); @(negedge clk); rst = 0; checking = 1;
    @(negedge clk);
    for (i = 0; i < 36; i = i + 1) begin
      signed_div_i = ($urandom & 1);
      opdata1_i = $urandom;
      if ((i % 6) == 0) opdata2_i = 0; else opdata2_i = $urandom;
      start_i = 1; annul_i = 0;
      @(posedge clk);
      guard = 0;
      while (ready_o_ref !== 1'b1 && guard < 80) begin
        @(posedge clk); #1; guard = guard + 1;
      end
      @(negedge clk);
      start_i = 0;
      repeat (3) @(posedge clk);
      if ((i % 9) == 4) begin
        @(negedge clk);
        start_i = 1; annul_i = 0; opdata1_i = $urandom; opdata2_i = $urandom;
        repeat (5) @(posedge clk);
        @(negedge clk); annul_i = 1;
        @(posedge clk);
        @(negedge clk); annul_i = 0; start_i = 0;
        repeat (4) @(posedge clk);
      end
      @(negedge clk);
    end
    signed_div_i = 0; opdata1_i = 32'h12345678; opdata2_i = 32'h9; start_i = 1;
    repeat (3) @(posedge clk);
    @(negedge clk); start_i = 0;
    repeat (6) @(posedge clk);
    @(negedge clk); start_i = 1; opdata1_i = 32'hffffffff; opdata2_i = 32'h2;
    repeat (3) @(posedge clk);
    @(negedge clk); start_i = 0;
    repeat (40) @(posedge clk);
    checking = 0; $finish;
  end


  initial begin
    #5000000 $display("TIMEOUT"); $finish;
  end

  final begin
    $display("Mismatches: %0d in %0d samples", errors, samples);
  end
endmodule
