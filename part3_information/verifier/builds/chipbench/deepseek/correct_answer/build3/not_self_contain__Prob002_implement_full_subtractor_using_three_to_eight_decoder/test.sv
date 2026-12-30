`timescale 1ns/1ps
module tb;
  reg clk = 0;
  always #5 clk = ~clk;

  reg A;
  reg B;
  reg Ci;
  wire D_ref;
  wire D_dut;
  wire Co_ref;
  wire Co_dut;

  integer errors = 0;
  integer samples = 0;
  integer i, j, k, guard, ep;
  reg checking = 0;
  reg [63:0] rnd;

  wire [1:0] ref_vec = {D_ref, Co_ref};
  wire [1:0] dut_vec = {D_dut, Co_dut};

  RefModule r (.A(A), .B(B), .Ci(Ci), .D(D_ref), .Co(Co_ref));
  TopModule d (.A(A), .B(B), .Ci(Ci), .D(D_dut), .Co(Co_dut));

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
    A = 0;
    B = 0;
    Ci = 0;
    #1 checking = 1;
    @(negedge clk);
    for (i = 0; i < 8; i = i + 1) begin
      A = i[2]; B = i[1]; Ci = i[0]; @(negedge clk);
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
