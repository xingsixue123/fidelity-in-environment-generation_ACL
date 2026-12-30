`timescale 1ns/1ps
module tb;
  reg clk = 0;
  always #5 clk = ~clk;

  reg rst_n;
  reg [7:0] data_in;
  reg valid_a;
  reg ready_b;
  wire ready_a_ref;
  wire ready_a_dut;
  wire valid_b_ref;
  wire valid_b_dut;
  wire [9:0] data_out_ref;
  wire [9:0] data_out_dut;

  integer errors = 0;
  integer samples = 0;
  integer i, j, k, guard, ep;
  reg checking = 0;
  reg [63:0] rnd;

  wire [11:0] ref_vec = {ready_a_ref, valid_b_ref, data_out_ref};
  wire [11:0] dut_vec = {ready_a_dut, valid_b_dut, data_out_dut};

  RefModule r (.clk(clk), .rst_n(rst_n), .data_in(data_in), .valid_a(valid_a), .ready_b(ready_b), .ready_a(ready_a_ref), .valid_b(valid_b_ref), .data_out(data_out_ref));
  TopModule d (.clk(clk), .rst_n(rst_n), .data_in(data_in), .valid_a(valid_a), .ready_b(ready_b), .ready_a(ready_a_dut), .valid_b(valid_b_dut), .data_out(data_out_dut));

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
    data_in = 0;
    valid_a = 0;
    ready_b = 0;
    rst_n = 0;
    #22;
    rst_n = 1;
    checking = 1;
    @(posedge clk);
    for (i = 0; i < 800; i = i + 1) begin
      @(posedge clk);
      data_in <= $urandom;
      valid_a <= ($urandom & 1);
      ready_b <= (($urandom % 4) != 0);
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
