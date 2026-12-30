`timescale 1ns/1ps
module tb;
  reg clk = 0;
  always #5 clk = ~clk;

  reg [3:0] A_in;
  reg [3:0] B_in;
  reg C_1;
  wire [3:0] S_ref;
  wire [3:0] S_dut;
  wire CO_ref;
  wire CO_dut;

  integer errors = 0;
  integer samples = 0;
  integer i, j, k, guard, ep;
  reg checking = 0;
  reg [63:0] rnd;

  wire [4:0] ref_vec = {S_ref, CO_ref};
  wire [4:0] dut_vec = {S_dut, CO_dut};

  RefModule r (.A_in(A_in), .B_in(B_in), .C_1(C_1), .S(S_ref), .CO(CO_ref));
  TopModule d (.A_in(A_in), .B_in(B_in), .C_1(C_1), .S(S_dut), .CO(CO_dut));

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
    A_in = 0;
    B_in = 0;
    C_1 = 0;
    #1 checking = 1;
    @(negedge clk);
    for (i = 0; i < 512; i = i + 1) begin
      A_in = i[3:0]; B_in = i[7:4]; C_1 = i[8]; @(negedge clk);
    end

    @(negedge clk); #1 checking = 0; $finish;
  end

  initial begin
    #5000000 $display("TIMEOUT"); $finish;
  end

  final begin
    $display("Mismatches: %0d in %0d samples", errors, samples);
  end
endmodule
