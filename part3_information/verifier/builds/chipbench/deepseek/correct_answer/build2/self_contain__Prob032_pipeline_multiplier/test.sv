`timescale 1ns/1ps
module tb;
  reg clk = 0;
  initial begin forever #5 clk = ~clk; end

  reg rst_n;
  reg [3:0] mul_a;
  reg [3:0] mul_b;
  wire [7:0] mul_out_ref, mul_out_dut;

  integer errors = 0;
  integer samples = 0;
  reg check_en = 0;

  task check;
    begin
      if (check_en) begin
        samples = samples + 1;
        if ({mul_out_ref} !== {mul_out_dut}) begin
          errors = errors + 1;
          if (errors <= 10) $display("MISMATCH t=%0t ref=%h dut=%h", $time, {mul_out_ref}, {mul_out_dut});
        end
      end
    end
  endtask

  RefModule ref_module (
      .clk(clk),
      .rst_n(rst_n),
      .mul_a(mul_a),
      .mul_b(mul_b),
      .mul_out(mul_out_ref)
  );
  TopModule dut (
      .clk(clk),
      .rst_n(rst_n),
      .mul_a(mul_a),
      .mul_b(mul_b),
      .mul_out(mul_out_dut)
  );

  always @(posedge clk or negedge clk) begin
    #1; check;
  end

  initial begin
    rst_n = 0;
    mul_a = 0;
    mul_b = 0;
    rst_n = 0;
    #1; check_en = 1;
    repeat (3) @(posedge clk);
    @(negedge clk);
    rst_n = 1;
    begin : stim_blk
      integer i;
      for (i = 0; i < 1000; i = i + 1) begin
        @(negedge clk);
        mul_a <= $urandom;
        mul_b <= $urandom;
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
