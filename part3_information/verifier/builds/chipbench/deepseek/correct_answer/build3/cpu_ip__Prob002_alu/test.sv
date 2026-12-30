`timescale 1ns/1ps
module tb;
  reg clk = 0;
  always #5 clk = ~clk;

  reg [31:0] SrcA;
  reg [31:0] SrcB;
  reg [3:0] Operation;
  wire [31:0] ALUResult_ref;
  wire [31:0] ALUResult_dut;

  integer errors = 0;
  integer samples = 0;
  integer i, j, k, guard, ep;
  reg checking = 0;
  reg [63:0] rnd;

  wire [31:0] ref_vec = {ALUResult_ref};
  wire [31:0] dut_vec = {ALUResult_dut};

  RefModule r (.SrcA(SrcA), .SrcB(SrcB), .Operation(Operation), .ALUResult(ALUResult_ref));
  TopModule d (.SrcA(SrcA), .SrcB(SrcB), .Operation(Operation), .ALUResult(ALUResult_dut));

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
    SrcA = 0;
    SrcB = 0;
    Operation = 0;
    #1 checking = 1;
    @(negedge clk);
    for (i = 0; i < 16; i = i + 1) begin
      Operation = i;
      SrcA = 32'h80000000; SrcB = 32'h7fffffff; @(negedge clk);
      SrcA = 32'hffffffff; SrcB = 32'h00000001; @(negedge clk);
      SrcA = 32'h7fffffff; SrcB = 32'h80000000; @(negedge clk);
      SrcA = 32'h00000000; SrcB = 32'h00000020; @(negedge clk);
      SrcA = 32'hdeadbeef; SrcB = 32'h0000001f; @(negedge clk);
    end

    repeat (400) begin
      SrcA = $urandom;
      SrcB = $urandom;
      Operation = $urandom;
      @(negedge clk);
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
