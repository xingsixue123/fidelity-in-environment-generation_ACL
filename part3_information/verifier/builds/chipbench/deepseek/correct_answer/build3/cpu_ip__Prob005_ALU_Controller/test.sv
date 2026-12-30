`timescale 1ns/1ps
module tb;
  reg clk = 0;
  always #5 clk = ~clk;

  reg [1:0] ALUOp;
  reg [6:0] Funct7;
  reg [2:0] Funct3;
  wire [3:0] Operation_ref;
  wire [3:0] Operation_dut;

  integer errors = 0;
  integer samples = 0;
  integer i, j, k, guard, ep;
  reg checking = 0;
  reg [63:0] rnd;

  wire [3:0] ref_vec = {Operation_ref};
  wire [3:0] dut_vec = {Operation_dut};

  RefModule r (.ALUOp(ALUOp), .Funct7(Funct7), .Funct3(Funct3), .Operation(Operation_ref));
  TopModule d (.ALUOp(ALUOp), .Funct7(Funct7), .Funct3(Funct3), .Operation(Operation_dut));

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
    ALUOp = 0;
    Funct7 = 0;
    Funct3 = 0;
    #1 checking = 1;
    @(negedge clk);
    for (i = 0; i < 4; i = i + 1)
      for (j = 0; j < 128; j = j + 1)
        for (k = 0; k < 8; k = k + 1) begin
          ALUOp = i; Funct7 = j; Funct3 = k; @(negedge clk);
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
