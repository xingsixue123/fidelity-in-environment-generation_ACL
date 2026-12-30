`timescale 1ns/1ps
module tb;

  reg [31:0] SrcA;
  reg [31:0] SrcB;
  reg [3:0] Operation;
  wire [31:0] ALUResult_ref, ALUResult_dut;

  integer errors = 0;
  integer samples = 0;

  task check;
    begin
      samples = samples + 1;
      if ({ALUResult_ref} !== {ALUResult_dut}) begin
        errors = errors + 1;
        if (errors <= 10) $display("MISMATCH t=%0t ref=%h dut=%h", $time, {ALUResult_ref}, {ALUResult_dut});
      end
    end
  endtask

  RefModule ref_module (
      .SrcA(SrcA),
      .SrcB(SrcB),
      .Operation(Operation),
      .ALUResult(ALUResult_ref)
  );
  TopModule dut (
      .SrcA(SrcA),
      .SrcB(SrcB),
      .Operation(Operation),
      .ALUResult(ALUResult_dut)
  );

  initial begin
    SrcA = 0;
    SrcB = 0;
    Operation = 0;
    begin : stim_blk
      integer i, j;
      for (i = 0; i < 16; i = i + 1) begin
        if (i != 11) begin
        Operation = i[3:0];
        for (j = 0; j < 20; j = j + 1) begin
          case (j)
            0: begin SrcA = 32'd0; SrcB = 32'd0; end
            1: begin SrcA = 32'hffffffff; SrcB = 32'd1; end
            2: begin SrcA = 32'h80000000; SrcB = 32'h7fffffff; end
            3: begin SrcA = 32'h7fffffff; SrcB = 32'h80000000; end
            4: begin SrcA = 32'hdeadbeef; SrcB = 32'h0000001f; end
            5: begin SrcA = 32'h00000001; SrcB = 32'h00000020; end
            6: begin SrcA = 32'h12345678; SrcB = 32'h00000005; end
            7: begin SrcA = 32'h0f0f0f0f; SrcB = 32'hf0f0f0f0; end
            default: begin SrcA = $urandom; SrcB = $urandom; end
          endcase
          #1; check;
        end
        end
      end
      repeat (300) begin
        SrcA = $urandom;
        SrcB = $urandom;
        Operation = ($urandom % 15);
        if (Operation >= 4'd11) Operation = Operation + 4'd1;
        #1; check;
      end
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
